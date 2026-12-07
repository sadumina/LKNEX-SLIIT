"""Signature-based detection and passive text/Office adapters."""

import csv
import io
import posixpath
import re
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree

from .models import SourceLocation

MAX_UNITS = 120
MAX_XML_BYTES = 12 * 1024 * 1024


class ExtractionError(Exception):
    """A safe, machine-readable failure code."""


class ExtractionLimit(ExtractionError):
    """Stop the document parser and preserve the output collected so far."""


def open_package(path: Path) -> zipfile.ZipFile:
    archive = zipfile.ZipFile(path)
    members = archive.infolist()
    if (len(members) > 2000
        or sum(member.file_size for member in members) > 64 * 1024 * 1024
        or len(set(archive.namelist())) != len(members)
        or any(member.flag_bits & 1 for member in members)):
        archive.close()
        raise ExtractionError("archive_encrypted_or_exceeds_limits")
    return archive


def read_xml(archive, name):
    if archive.getinfo(name).file_size > MAX_XML_BYTES:
        raise ExtractionError("xml_exceeds_limits")
    data = archive.read(name)
    # Strip NULs before the declaration check to cover UTF-16/32 markup.
    if re.search(br"<!\s*(?:DOCTYPE|ENTITY)", data.replace(b"\x00", b""), re.I):
        raise ExtractionError("xml_declarations_disallowed")
    root = ElementTree.fromstring(data)
    for node in root.iter():
        node.tag = node.tag.rsplit("}", 1)[-1]
        attributes = {}
        for key, value in node.attrib.items():
            namespace, _, local_name = key.rpartition("}")
            label = "rel_id" if local_name == "id" and namespace.endswith("/relationships") else local_name
            attributes[label] = value
        node.attrib = attributes
    return root


def detect_format(path: Path, filename: str, mime_type: str | None) -> str | None:
    with path.open("rb") as source:
        header = source.read(4096)
    if re.search(br"%PDF-\d\.\d", header[:1024]):
        return "pdf"
    if header.startswith(b"PK"):
        with open_package(path) as archive:
            for doc_format, entry in (
                ("docx", "word/document.xml"), ("xlsx", "xl/workbook.xml"),
                ("pptx", "ppt/presentation.xml"),
            ):
                if entry in archive.namelist():
                    return doc_format
        return None
    if header.startswith(b"\xd0\xcf\x11\xe0"):
        if Path(filename).suffix.lower() == ".doc":
            return "doc"
        raise ExtractionError("legacy_office_or_password_protected")
    for signature, doc_format in (
        (b"\x89PNG\r\n\x1a\n", "png"), (b"\xff\xd8\xff", "jpeg"),
        (b"II*\x00", "tiff"), (b"MM\x00*", "tiff"), (b"BM", "bmp"),
    ):
        if header.startswith(signature):
            return doc_format
    if header.startswith(b"RIFF") and header[8:12] == b"WEBP":
        return "webp"
    if header.lstrip().startswith(b"{\\rtf"):
        return "rtf"
    if re.match(br"\s*<(?:!DOCTYPE\s+html|html|head|body)\b", header, re.I):
        return "html"
    suffix = Path(filename).suffix.lower().lstrip(".")
    mime = (mime_type or "").split(";", 1)[0].strip().lower()
    mime_formats = {
        "text/plain": "txt", "text/markdown": "md", "text/csv": "csv",
        "text/html": "html",
    }
    if b"\x00" in header and not header.startswith((b"\xff\xfe", b"\xfe\xff")):
        return None
    if suffix in {"txt", "md", "markdown", "csv", "htm", "html"}:
        return {"markdown": "md", "htm": "html"}.get(suffix, suffix)
    return mime_formats.get(mime)


class HTMLText(HTMLParser):
    hidden = {"script", "style", "template", "iframe", "object", "svg"}
    boundaries = {"p", "br", "div", "li", "tr", "section", "article", "h1", "h2", "h3", "h4"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.ignored: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in self.hidden:
            self.ignored.append(tag)
        elif not self.ignored:
            if tag in self.boundaries:
                self.parts.append("\n\n")
            elif tag in {"td", "th"}:
                self.parts.append("\t")

    def handle_endtag(self, tag):
        if self.ignored and tag == self.ignored[-1]:
            self.ignored.pop()
        elif not self.ignored and tag in self.boundaries:
            self.parts.append("\n\n")

    def handle_data(self, data):
        if not self.ignored:
            self.parts.append(data)


class RTFText:
    """Conservative reader for simple RTF; skips non-body destinations."""

    tokens = re.compile(r"\\([a-zA-Z]+)(-?\d+)? ?|\\'([a-fA-F0-9]{2})|\\([^a-zA-Z'])|([{}])|([^\\{}]+)")
    destinations = {
        "fonttbl", "colortbl", "stylesheet", "info", "pict", "object",
        "header", "footer", "filetbl", "fldinst", "nonshppict", "shppict",
    }

    @classmethod
    def parse(cls, raw):
        state = (False, 1)
        stack = []
        parts = []
        skip_chars = 0
        for control, arg, hexadecimal, symbol, brace, plain in cls.tokens.findall(raw):
            ignored, fallback = state
            if brace == "{":
                stack.append(state)
            elif brace == "}":
                if not stack:
                    raise ExtractionError("malformed_rtf")
                state = stack.pop()
            elif control == "bin":
                raise ExtractionError("rtf_binary_unsupported")
            elif control in cls.destinations or symbol == "*":
                state = (True, fallback)
            elif ignored:
                continue
            elif control == "uc":
                state = (False, min(16, max(0, int(arg or 0))))
            elif control == "u":
                parts.append(chr(int(arg or 0) % 65536))
                skip_chars = fallback
            elif control in {"par", "line", "row", "tab", "cell"}:
                parts.append("\t" if control in {"tab", "cell"} else "\n\n")
            elif hexadecimal or symbol in {"{", "}", "\\"} or plain:
                value = bytes.fromhex(hexadecimal).decode("cp1252", "replace") if hexadecimal else symbol or plain
                value = value.replace("\r", "").replace("\n", "")
                parts.append(value[skip_chars:])
                skip_chars = max(0, skip_chars - len(value))
        if stack:
            raise ExtractionError("malformed_rtf")
        return "".join(parts).encode("utf-16", "surrogatepass").decode("utf-16", "replace")


def parse_text(path, doc_format, output):
    unit = output.unit(SourceLocation(index=1), "native_" + doc_format)
    raw = path.read_bytes()
    if doc_format == "rtf":
        text = RTFText.parse(raw.decode("cp1252", "replace"))
        unit.warnings.append("rtf_complex_layout_requires_review")
    else:
        encoding = "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
        text = raw.decode(encoding)
    if doc_format == "html":
        parser = HTMLText()
        parser.feed(text)
        parser.close()
        text = "".join(parser.parts)
        unit.warnings.append("html_visual_layout_requires_review")
    if doc_format == "csv":
        for number, row in enumerate(csv.reader(io.StringIO(text, newline=""), strict=True), 1):
            output.block(unit, "\t".join(row), kind="table_row", location=unit.location.model_copy(
                update={"row_start": number, "row_end": number}
            ))
        return
    section = None
    for paragraph in re.split(r"\n\s*\n|(?m:^(?=#{1,6} ))" if doc_format == "md" else r"\n\s*\n", text):
        if doc_format == "md" and re.match(r"^#{1,6} ", paragraph):
            section, _, body = paragraph.partition("\n")
            output.block(unit, section, kind="heading", section=section)
            output.block(unit, body, section=section)
        else:
            output.block(unit, paragraph, section=section)


def _paragraph(node):
    return "".join(
        element.text or "" if element.tag == "t" else "\t" if element.tag == "tab" else "\n"
        for element in node.iter() if element.tag in {"t", "tab", "br"}
    )


def _table(rows, cell_tag):
    return "\n".join(
        "\t".join(" ".join(_paragraph(p) for p in cell.iter("p")) for cell in row.findall(cell_tag))
        for row in rows
    )


def _relationships(archive, part):
    directory, name = posixpath.split(part)
    rels = f"{directory}/_rels/{name}.rels"
    if rels not in archive.namelist():
        return {}
    return {
        node.attrib["Id"]: posixpath.normpath(
            target.lstrip("/") if target.startswith("/") else posixpath.join(directory, target)
        )
        for node in read_xml(archive, rels)
        if node.get("TargetMode") != "External" and (target := node.get("Target"))
    }


def parse_docx(archive, output, ocr):
    part = "word/document.xml"
    root = read_xml(archive, part)
    body = root.find("body")
    if body is None:
        raise ExtractionError("word_body_missing")
    unit = output.unit(SourceLocation(index=1), "native_docx")
    relationships = _relationships(archive, part)
    section = None
    for node in body:
        if node.tag == "tbl":
            output.block(unit, _table(node.findall("tr"), "tc"), kind="table", section=section)
        elif node.tag == "p":
            text = _paragraph(node)
            style = node.find("./pPr/pStyle")
            kind = "paragraph"
            if style is not None and style.get("val", "").lower().startswith(("heading", "title")):
                kind, section = "heading", text
            elif node.find("./pPr/numPr") is not None:
                kind = "list_item"
            output.block(unit, text, kind=kind, section=section)
        elif node.tag != "sectPr":
            output.gap(unit, "word_body_element_unsupported")
        for image in node.iter("blip"):
            target = relationships.get(image.get("embed"))
            if not target or not target.startswith("word/media/"):
                output.gap(unit, "embedded_image_unavailable")
                continue
            ocr(unit, archive.read(target), section=section)
        if any(element.tag in {"object", "pict", "del", "ins", "txbxContent"} for element in node.iter()):
            output.gap(unit, "word_complex_content_unavailable")
    if any(name.startswith(("word/header", "word/footer", "word/footnotes", "word/endnotes"))
           for name in archive.namelist()):
        output.gap(unit, "word_auxiliary_parts_unavailable")


def parse_xlsx(archive, output):
    part = "xl/workbook.xml"
    relationships = _relationships(archive, part)
    shared = []
    if "xl/sharedStrings.xml" in archive.namelist():
        shared = [
            "".join(node.text or "" for node in item.iter("t"))
            for item in read_xml(archive, "xl/sharedStrings.xml")
        ]
    for number, sheet in enumerate(read_xml(archive, part).findall("./sheets/sheet"), 1):
        unit = output.unit(SourceLocation(index=number, worksheet=sheet.get("name")), "native_xlsx")
        try:
            root = read_xml(archive, relationships[sheet.attrib["rel_id"]])
            for row in root.findall("./sheetData/row"):
                cells = []
                row_number = int(row.get("r", "0")) or None
                for cell in row.findall("c"):
                    value = cell.findtext("v")
                    cell_type = cell.get("t")
                    if cell_type == "inlineStr":
                        value = "".join(node.text or "" for node in cell.iter("t"))
                    elif cell_type == "s" and value is not None:
                        shared_index = int(value)
                        if shared_index < 0:
                            raise ValueError("negative shared-string index")
                        value = shared[shared_index]
                    elif cell_type == "b" and value in {"0", "1"}:
                        value = "TRUE" if value == "1" else "FALSE"
                    elif cell_type == "e":
                        output.gap(unit, "spreadsheet_cell_error")
                    if cell.find("f") is not None:
                        if value is None:
                            output.gap(unit, "spreadsheet_formula_without_cached_value")
                        elif "spreadsheet_cached_formula_values" not in unit.warnings:
                            unit.warnings.append("spreadsheet_cached_formula_values")
                    if value is not None:
                        cells.append(f"{cell.get('r', '?')}: {value}")
                output.block(unit, "\t".join(cells), kind="table_row", location=unit.location.model_copy(
                    update={"row_start": row_number, "row_end": row_number}
                ))
            if root.find("drawing") is not None:
                output.gap(unit, "spreadsheet_drawing_unavailable")
        except ExtractionLimit:
            raise
        except (ExtractionError, KeyError, ValueError, IndexError, ElementTree.ParseError):
            output.gap(unit, "worksheet_unreadable")


def parse_pptx(archive, output):
    part = "ppt/presentation.xml"
    relationships = _relationships(archive, part)
    for number, slide in enumerate(read_xml(archive, part).findall("./sldIdLst/sldId"), 1):
        unit = output.unit(SourceLocation(index=number, slide=number), "native_pptx")
        try:
            root = read_xml(archive, relationships[slide.attrib["rel_id"]])
            tree = root.find("./cSld/spTree")
            if tree is None:
                raise ExtractionError("slide_content_missing")
            for shape in tree:
                if shape.tag == "sp":
                    text = "\n".join(_paragraph(p) for p in shape.findall("./txBody/p"))
                    output.block(unit, text)
                elif (table := shape.find(".//tbl")) is not None:
                    output.block(unit, _table(table.findall("tr"), "tc"), kind="table")
                elif shape.tag not in {"nvGrpSpPr", "grpSpPr"}:
                    output.gap(unit, "slide_graphic_or_group_unavailable")
        except ExtractionLimit:
            raise
        except (ExtractionError, KeyError, ElementTree.ParseError):
            output.gap(unit, "slide_unreadable")
