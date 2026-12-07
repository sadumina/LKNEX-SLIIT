"""Bounded extraction worker. Invoked with a private snapshot of the vault file."""

import hashlib
import logging
import math
import sys
import time
import uuid
import warnings
from functools import partial
from pathlib import Path

from .formats import (
    ExtractionError,
    ExtractionLimit,
    MAX_UNITS,
    detect_format,
    open_package,
    parse_docx,
    parse_pptx,
    parse_text,
    parse_xlsx,
)
from .models import ExtractedBlock, ExtractionResult, SourceLocation, SourceUnit
from .quality import assess_extraction_quality, assess_text, invalid_character_ratio
from .scanned import ocr, parse_image, parse_pdf, render_image_frame, render_pdf_page

MAX_BLOCKS = 2500
MAX_BLOCK_CHARS = 8000
MAX_EXTRACTED_CHARS = 600_000
TEXT_FORMATS = {"txt", "md", "csv", "html", "rtf"}
IMAGE_FORMATS = {"png", "jpeg", "tiff", "bmp", "webp"}


class Output:
    def __init__(self, result):
        self.result = result
        self.char_count = 0
        self.deadline = time.monotonic() + 34
        self.unit_blocks: dict[int, list[ExtractedBlock]] = {}

    def check_time(self):
        if time.monotonic() >= self.deadline:
            raise ExtractionLimit("extraction_time_budget_exhausted")

    def unit(self, location: SourceLocation, method: str) -> SourceUnit:
        self.check_time()
        if len(self.result.units) >= MAX_UNITS:
            self.result.coverage_warnings.append(f"source_unit_limit:first_missing={location.index}")
            raise ExtractionLimit("output_limit")
        unit = SourceUnit(location=location, methods=[method])
        self.result.units.append(unit)
        self.unit_blocks[location.index] = []
        return unit

    def gap(self, unit, warning):
        if warning not in unit.warnings:
            unit.warnings.append(warning)
        unit.missing_content = True

    def block(self, unit, text, *, kind="paragraph", section=None, method=None,
              location=None, confidence=None, bbox=None, coordinate_space=None):
        self.check_time()
        text = text.strip()
        if not text:
            return
        method = method or unit.methods[0]
        if method not in unit.methods:
            unit.methods.append(method)
        if bbox and not all(math.isfinite(value) for value in bbox):
            bbox, coordinate_space = None, None
        for offset in range(0, len(text), MAX_BLOCK_CHARS):
            piece = text[offset:offset + MAX_BLOCK_CHARS]
            if (len(self.result.blocks) >= MAX_BLOCKS
                or self.char_count + len(piece) > MAX_EXTRACTED_CHARS):
                self.gap(unit, "extracted_output_limit")
                raise ExtractionLimit("output_limit")
            quality, notices = assess_text(piece, confidence)
            if len(text) > MAX_BLOCK_CHARS:
                notices.append("source_block_split")
                quality = "REVIEW_REQUIRED" if quality == "HIGH_QUALITY" else quality
            block = ExtractedBlock(
                block_id=uuid.uuid4().hex, document_id=self.result.document_id,
                version_id=self.result.version_id, location=location or unit.location,
                section=section[:500] if section else None, content_type=kind,
                extracted_text=piece, method=method, ocr_confidence=confidence,
                bbox=bbox, coordinate_space=coordinate_space, quality=quality, warnings=notices,
            )
            self.result.blocks.append(block)
            self.unit_blocks[unit.location.index].append(block)
            self.char_count += len(piece)

    def finish(self):
        for unit in self.result.units:
            blocks = self.unit_blocks[unit.location.index]
            if not blocks:
                self.gap(unit, "source_unit_has_no_readable_text")
                unit.quality = "FAILED"
            else:
                combined = "\n".join(block.extracted_text for block in blocks)
                unit.text_characters = len(combined)
                unit.invalid_character_ratio = invalid_character_ratio(combined)
                scores = [block.ocr_confidence for block in blocks if block.ocr_confidence is not None]
                unit.ocr_confidence = sum(scores) / len(scores) if scores else None
                if unit.missing_content:
                    unit.quality = "PARTIALLY_EXTRACTED"
                elif any(block.quality == "LOW_QUALITY" for block in blocks):
                    unit.quality = "LOW_QUALITY"
                elif unit.warnings or any(block.quality == "REVIEW_REQUIRED" for block in blocks):
                    unit.quality = "REVIEW_REQUIRED"
                else:
                    unit.quality = "HIGH_QUALITY"
            if unit.missing_content:
                self.result.coverage_warnings.extend(
                    f"source_unit:{unit.location.index}:{code}" for code in unit.warnings
                )
        self.result.quality = assess_extraction_quality(self.result)
        self.result.status = (
            "PENDING_EXTRACTION_REVIEW" if self.result.blocks else "EXTRACTION_FAILED"
        )


def extract(path: Path, filename: str, mime_type: str, document_id: str, version_id: str) -> ExtractionResult:
    result = ExtractionResult(document_id=document_id, version_id=version_id)
    with path.open("rb") as source:
        result.source_sha256 = hashlib.file_digest(source, "sha256").hexdigest()
    output = Output(result)
    try:
        result.format = detect_format(path, filename, mime_type)
        if result.format == "doc":
            result.quality = "UNSUPPORTED"
            result.warnings.append("legacy_doc_converter_unavailable")
        elif result.format == "pdf":
            parse_pdf(path, output)
        elif result.format in IMAGE_FORMATS:
            parse_image(path, output)
        elif result.format in TEXT_FORMATS:
            parse_text(path, result.format, output)
        elif result.format in {"docx", "xlsx", "pptx"}:
            with open_package(path) as package:
                if result.format == "docx":
                    parse_docx(package, output, partial(ocr, output))
                elif result.format == "xlsx":
                    parse_xlsx(package, output)
                else:
                    parse_pptx(package, output)
        else:
            result.quality = "UNSUPPORTED"
            result.warnings.append("unsupported_file_format")
    except ExtractionError as exc:
        result.warnings.append(str(exc))
        if str(exc) != "output_limit":
            result.coverage_warnings.append(str(exc))
    except ImportError:
        result.coverage_warnings.append("parser_dependency_unavailable")
    except UnicodeError:
        result.coverage_warnings.append("text_encoding_unreadable")
    except Exception:
        # Keep extraction data and native parser diagnostics out of service logs.
        result.coverage_warnings.append("document_malformed_or_unreadable")
    output.finish()
    if not result.blocks and result.quality != "UNSUPPORTED" and not result.coverage_warnings:
        result.coverage_warnings.append("no_readable_content")
    return result


def apply_limits():
    try:
        import resource
    except ImportError:
        return
    resource.setrlimit(resource.RLIMIT_CPU, (40, 45))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024 * 1024, 16 * 1024 * 1024))
    if sys.platform.startswith("linux"):
        resource.setrlimit(resource.RLIMIT_AS, (1024 * 1024 * 1024, 1024 * 1024 * 1024))


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    warnings.simplefilter("ignore")
    apply_limits()
    command, input_path, output_path, *args = sys.argv[1:]
    if command == "preview":
        doc_format, page = args
        renderer = render_pdf_page if doc_format == "pdf" else render_image_frame
        Path(output_path).write_bytes(renderer(Path(input_path), int(page)))
    else:
        result = extract(Path(input_path), *args)
        Path(output_path).write_text(result.model_dump_json(), encoding="utf-8")
