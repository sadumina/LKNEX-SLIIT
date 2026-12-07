"""Local OCR, PDF extraction and page rendering."""

import csv
import io
import logging
import os
import re
import shutil
import subprocess
from collections import defaultdict
from pathlib import Path

from .formats import ExtractionError, ExtractionLimit, MAX_UNITS
from .models import SourceLocation
from .quality import invalid_character_ratio

MAX_PIXELS = 16_000_000
OCR_TIMEOUT = 8


def _visible_image(image):
    from PIL import Image

    if "A" in image.getbands() or "transparency" in image.info:
        rgba = image.convert("RGBA")
        return Image.alpha_composite(Image.new("RGBA", rgba.size, "white"), rgba).convert("RGB")
    return image.convert("RGB")


def _key(text):
    return " ".join(re.findall(r"\w+", text.casefold()))


def _ocr_lines(tsv):
    groups = defaultdict(list)
    for row in csv.DictReader(io.StringIO(tsv), delimiter="\t", quoting=csv.QUOTE_NONE):
        if row.get("level") != "5" or not (row.get("text") or "").strip():
            continue
        score = float(row["conf"])
        if 0 <= score <= 100:
            x, y, w, h = (int(row[key]) for key in ("left", "top", "width", "height"))
            groups[tuple(row[key] for key in ("block_num", "par_num", "line_num"))].append(
                (row["text"].strip(), score, x, y, x + w, y + h)
            )
    return list(groups.values())


def _run_ocr(executable, image):
    data = io.BytesIO()
    image.save(data, format="PNG")
    languages = os.environ.get("AEGIS_OCR_LANGUAGES", "eng")
    if len(languages) > 64 or not re.fullmatch(r"[a-zA-Z0-9_]+(?:\+[a-zA-Z0-9_]+)*", languages):
        raise ExtractionError("invalid_ocr_languages")
    result = subprocess.run(
        [executable, "stdin", "stdout", "-l", languages, "--psm", "3", "tsv"],
        input=data.getvalue(), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        timeout=OCR_TIMEOUT, check=True,
    )
    return _ocr_lines(result.stdout.decode("utf-8", errors="replace"))


def _score(lines):
    scores = [token[1] for line in lines for token in line]
    return sum(scores) / len(scores) if scores else 0


def ocr(output, unit, data, *, section=None, clip=None, known_text=""):
    output.check_time()
    executable = shutil.which("tesseract")
    if not executable:
        output.gap(unit, "local_ocr_unavailable")
        return
    try:
        from PIL import Image, ImageFilter, ImageOps

        with Image.open(io.BytesIO(data)) as original:
            if original.width * original.height > MAX_PIXELS:
                raise ExtractionError("image_pixel_limit")
            # Keep raster coordinates in the stored image orientation.
            gray = ImageOps.grayscale(_visible_image(original))
            size = gray.size
            lines = _run_ocr(executable, gray)
            method = "ocr"
            if not lines or _score(lines) < 80:
                try:
                    retry = ImageOps.autocontrast(gray.filter(ImageFilter.MedianFilter(3)))
                    alternative = _run_ocr(executable, retry)
                except (OSError, ValueError, subprocess.SubprocessError):
                    unit.warnings.append("ocr_preprocessing_retry_failed")
                    alternative = []
                if alternative and _score(alternative) > _score(lines):
                    lines, method = alternative, "ocr_preprocessed"
    except subprocess.TimeoutExpired:
        output.gap(unit, "ocr_timeout")
        return
    except (ImportError, OSError, ValueError, ExtractionError, subprocess.CalledProcessError):
        output.gap(unit, "ocr_failed")
        return
    if not lines:
        output.gap(unit, "ocr_no_readable_text")
        return

    native = f" {_key(known_text)} "
    for line in lines:
        text = " ".join(token[0] for token in line)
        key = _key(text)
        if key and f" {key} " in native:
            continue
        x0, y0 = min(token[2] for token in line), min(token[3] for token in line)
        x1, y1 = max(token[4] for token in line), max(token[5] for token in line)
        bbox = (x0, y0, x1, y1)
        space = "ocr_pixels"
        if clip is not None:
            bbox = (
                clip.x0 + x0 * clip.width / size[0], clip.y0 + y0 * clip.height / size[1],
                clip.x0 + x1 * clip.width / size[0], clip.y0 + y1 * clip.height / size[1],
            )
            space = "pdf_points"
        output.block(unit, text, section=section, method=method, confidence=_score([line]),
                     bbox=bbox, coordinate_space=space)


def parse_image(path, output):
    from PIL import Image

    Image.MAX_IMAGE_PIXELS = MAX_PIXELS
    with Image.open(path) as image:
        for index in range(image.n_frames):
            unit = output.unit(SourceLocation(index=index + 1, page=index + 1), "image")
            try:
                image.seek(index)
                unit.source_width, unit.source_height = image.size
                if image.width * image.height > MAX_PIXELS:
                    raise ExtractionError("image_pixel_limit")
                data = io.BytesIO()
                _visible_image(image).save(data, format="PNG")
                ocr(output, unit, data.getvalue())
            except (OSError, EOFError, ExtractionError):
                output.gap(unit, "image_frame_unreadable")


class PDFRecovery:
    def __init__(self, path):
        self.path = path
        self.reader = None
        self.stream = None
        self.failure = None

    def open(self):
        if self.failure is not None:
            raise ExtractionError(self.failure)
        if self.reader is None:
            try:
                from pypdf import PdfReader

                logging.getLogger("pypdf").disabled = True
                logging.getLogger("pypdf._reader").disabled = True
                self.stream = self.path.open("rb")
                reader = PdfReader(self.stream, strict=False)
                if reader.is_encrypted:
                    raise ExtractionError("password_protected_pdf")
                self.reader = reader
            except Exception as exc:
                self.close()
                self.failure = str(exc) if isinstance(exc, ExtractionError) else "alternative_pdf_parser_failed"
                raise ExtractionError(self.failure) from None
        return self.reader

    def close(self):
        if self.stream is not None:
            self.stream.close()
            self.stream = None

    def page(self, output, unit, index):
        try:
            text = self.open().pages[index].extract_text()
            if text and text.strip() and (invalid_character_ratio(text) or 0) < 0.05:
                output.block(unit, text, method="recovery_pypdf")
                output.gap(unit, "pdf_recovered_text_only")
                return True
        except ExtractionLimit:
            raise
        except Exception:
            # Parser-specific errors vary by PDF corruption and dependency version.
            pass
        return False


def _pixels(page, clip):
    import pymupdf

    if clip.is_infinite:
        raise ExtractionError("invalid_pdf_page_bounds")
    area = clip.width * clip.height
    if area <= 0:
        raise ExtractionError("invalid_pdf_page_bounds")
    zoom = min(2.5, (MAX_PIXELS * 0.85 / area) ** 0.5, 8192 / max(clip.width, clip.height))
    return page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), clip=clip, alpha=False).tobytes("png")


def _native_page(page, output, unit, recover):
    import pymupdf

    # Normalize the page so native and OCR boxes share the PDF page coordinate space.
    page.set_rotation(0)
    unit.source_width, unit.source_height = page.rect.width, page.rect.height
    raw = page.get_text("blocks", sort=True)
    text_blocks = [block for block in raw if block[6] == 0 and block[4].strip()]
    native_text = "\n".join(block[4] for block in text_blocks)
    image_regions = [pymupdf.Rect(item["bbox"]) & page.rect for item in page.get_image_info()]
    usable = native_text.strip() and (invalid_character_ratio(native_text) or 0) <= 0.05
    sufficiently_searchable = usable and (len(_key(native_text)) >= 20 or not image_regions)

    if not sufficiently_searchable:
        if not usable and recover():
            return
        count = len(output.result.blocks)
        if usable:
            output.block(unit, native_text, method="native_pdf")
        ocr(output, unit, _pixels(page, page.rect), clip=page.rect, known_text=native_text if usable else "")
        if len(output.result.blocks) == count and not unit.missing_content:
            output.gap(unit, "pdf_page_unreadable")
        return

    tables = []
    if hasattr(page, "find_tables"):
        try:
            tables = page.find_tables().tables
        except Exception:
            output.gap(unit, "pdf_table_detection_failed")
    entries = [
        (tuple(table.bbox), "\n".join("\t".join(cell or "" for cell in row) for row in table.extract()), "table")
        for table in tables
    ]
    for block in text_blocks:
        bounds = pymupdf.Rect(block[:4])
        if bounds.get_area() and any(
            (bounds & pymupdf.Rect(table.bbox)).get_area() / bounds.get_area() >= 0.95 for table in tables
        ):
            continue
        text = block[4].strip()
        kind = "heading" if re.match(r"^\d+(?:\.\d+|[.)])\s", text) and "\n" not in text else "paragraph"
        entries.append((tuple(bounds), text, kind))
    section = None
    for bbox, text, kind in sorted(entries, key=lambda entry: (entry[0][1], entry[0][0])):
        if kind == "heading":
            section = text
        output.block(unit, text, kind=kind, section=section, bbox=bbox, coordinate_space="pdf_points")
    for region in dict.fromkeys(tuple(rect) for rect in image_regions):
        clip = pymupdf.Rect(region)
        if clip.is_empty:
            continue
        if clip.get_area() < 0.025 * page.rect.get_area():
            output.gap(unit, "pdf_small_image_not_examined")
            continue
        ocr(output, unit, _pixels(page, clip), clip=clip, known_text=native_text)


def parse_pdf(path, output):
    recovery = PDFRecovery(path)
    try:
        try:
            import pymupdf

            pdf = pymupdf.open(path, filetype="pdf")
        except (ImportError, OSError, RuntimeError, ValueError):
            reader = recovery.open()
            output.result.warnings.append("pdf_alternative_parser_used")
            output.result.coverage_warnings.append("pdf_original_structure_unconfirmed")
            for index in range(len(reader.pages)):
                unit = output.unit(SourceLocation(index=index + 1, page=index + 1), "recovery_pypdf")
                if not recovery.page(output, unit, index):
                    output.gap(unit, "pdf_page_unreadable")
            return

        with pdf:
            if pdf.needs_pass or pdf.is_encrypted:
                raise ExtractionError("password_protected_pdf")
            if pdf.is_repaired:
                output.result.warnings.append("pdf_parser_repaired_document")
                output.result.coverage_warnings.append("pdf_original_page_count_unconfirmed")
            count = min(MAX_UNITS, pdf.page_count)
            for index in range(count):
                unit = output.unit(SourceLocation(index=index + 1, page=index + 1), "native_pdf")
                initial_block_count = len(output.result.blocks)
                try:
                    page = pdf[index]
                    _native_page(page, output, unit, lambda: recovery.page(output, unit, index))
                except ExtractionLimit:
                    raise
                except Exception:
                    if len(output.result.blocks) > initial_block_count or recovery.page(output, unit, index):
                        output.gap(unit, "pdf_page_structure_unavailable")
                    else:
                        output.gap(unit, "pdf_page_unreadable")
            if pdf.page_count > count:
                output.result.coverage_warnings.append(f"source_unit_limit:first_missing={count + 1}")
    finally:
        recovery.close()


def render_pdf_page(path: Path, page_number: int) -> bytes:
    import pymupdf

    with pymupdf.open(path, filetype="pdf") as pdf:
        if pdf.needs_pass or pdf.is_encrypted or not 1 <= page_number <= pdf.page_count:
            raise ExtractionError("page_preview_unavailable")
        page = pdf[page_number - 1]
        page.set_rotation(0)
        return _pixels(page, page.rect)


def render_image_frame(path: Path, page_number: int) -> bytes:
    from PIL import Image

    Image.MAX_IMAGE_PIXELS = MAX_PIXELS
    with Image.open(path) as image:
        image.seek(page_number - 1)
        if image.width * image.height > MAX_PIXELS:
            raise ExtractionError("image_pixel_limit")
        image.thumbnail((1800, 1800))
        output = io.BytesIO()
        _visible_image(image).save(output, format="PNG")
        return output.getvalue()
