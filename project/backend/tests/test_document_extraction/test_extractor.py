"""Synthetic parser fixtures. No organizational documents or remote calls."""

import io
import shutil
from zipfile import ZipFile

import pytest

from app.document_extraction.extractor import extract_document
from app.document_extraction.scanned import _ocr_lines


def _extract(path, **hints):
    return extract_document(path, "synthetic-document", path.stem, **hints)


def fixture_package(path, parts):
    with ZipFile(path, "w") as archive:
        for name, body in parts.items():
            archive.writestr(name, body)
    return path


def image_bytes(low_contrast=False):
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    image = Image.new("RGB", (950, 220), "white" if not low_contrast else (210,) * 3)
    draw = ImageDraw.Draw(image)
    draw.text((45, 55), "SYNTHETIC Travel Policy", fill="black" if not low_contrast else (165,) * 3,
              font=ImageFont.load_default(size=44))
    if low_contrast:
        image = image.filter(ImageFilter.GaussianBlur(1.6))
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def make_pdf(path, content):
    pymupdf = pytest.importorskip("pymupdf")
    with pymupdf.open() as document:
        for text, image in content:
            page = document.new_page(width=600, height=420)
            if text:
                page.insert_text((60, 55), text)
            if image:
                page.insert_image(pymupdf.Rect(20, 90, 580, 270), stream=image)
        document.save(path)
    return path


@pytest.mark.parametrize(("filename", "body", "expected_format", "expected_text"), [
    ("plain.txt", b"SYNTHETIC. Eligible staff receive 4 credits.", "txt", "4 credits"),
    ("markdown.md", b"# Travel\n\nSYNTHETIC. Travel requires approval.", "md", "requires approval"),
    ("table.csv", b"Region,Limit\nSynthetic,20", "csv", "Synthetic\t20"),
    ("plain.rtf", br"{\rtf1{\fonttbl{\f0 Ignored;}}SYNTHETIC Travel\par Four credits.}", "rtf", "Four credits"),
    ("sample.html", b"<html><script>ignored</script><p>SYNTHETIC Travel</p></html>", "html", "SYNTHETIC Travel"),
])
def test_text_formats(tmp_path, filename, body, expected_format, expected_text):
    source = tmp_path / filename
    source.write_bytes(body)
    result = _extract(source)
    assert result.format == expected_format
    assert result.status == "PENDING_EXTRACTION_REVIEW"
    assert any(expected_text in block.extracted_text for block in result.blocks)
    assert all(block.ocr_confidence is None and "ignored" not in block.extracted_text for block in result.blocks)


def test_digital_pdf_signature_structure_and_repaired_xref(tmp_path):
    source = make_pdf(tmp_path / "vault-key.bin", [
        ("1. Synthetic Expenses\nTravel reimbursement is 20 credits.", None),
        ("Receipts are required for synthetic claims.", None),
    ])
    result = _extract(source, mime_type="application/octet-stream")
    assert result.format == "pdf"
    assert result.quality == "HIGH_QUALITY"
    assert [unit.location.page for unit in result.units] == [1, 2]
    assert all(block.bbox is not None and block.ocr_confidence is None for block in result.blocks)
    damaged = tmp_path / "damaged.pdf"
    damaged.write_bytes(source.read_bytes().split(b"\nxref", 1)[0])
    repaired = _extract(damaged)
    assert len(repaired.units) == 2
    assert repaired.blocks
    assert repaired.quality == "PARTIALLY_EXTRACTED"
    assert "pdf_original_page_count_unconfirmed" in repaired.coverage_warnings


def test_pdf_independent_unreadable_page(tmp_path):
    result = _extract(make_pdf(tmp_path / "gap.pdf", [
        ("Synthetic first page is readable.", None), (None, None),
        ("Synthetic third page is readable.", None),
    ]))
    assert {block.location.page for block in result.blocks} == {1, 3}
    assert result.units[1].missing_content
    assert result.quality == "PARTIALLY_EXTRACTED"


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="local Tesseract is unavailable")
def test_real_ocr_images_scanned_and_mixed_pdf(tmp_path, record_property):
    pytest.importorskip("PIL")
    clear = image_bytes()
    low_contrast = image_bytes(low_contrast=True)
    inputs = [
        make_pdf(tmp_path / "scan.pdf", [(None, clear)]),
        make_pdf(tmp_path / "mixed.pdf", [("Searchable synthetic travel paragraph.", None), (None, clear)]),
        make_pdf(tmp_path / "mixed-same-page.pdf", [("Searchable synthetic appendix.", clear)]),
    ]
    for name, data in [("clear.png", clear), ("low-contrast.png", low_contrast)]:
        path = tmp_path / name
        path.write_bytes(data)
        inputs.append(path)

    for path in inputs:
        result = _extract(path)
        ocr = [block for block in result.blocks if block.method.startswith("ocr")]
        record_property(path.stem, {
            "elapsed_ms": result.elapsed_ms, "quality": result.quality,
            "method": [block.method for block in ocr],
            "ocr_confidence": [block.ocr_confidence for block in ocr],
        })
        assert len(ocr) == 1
        assert "Travel Policy" in ocr[0].extracted_text
        assert ocr[0].bbox and 0 <= ocr[0].ocr_confidence <= 100
        if path.name == "mixed.pdf":
            assert ocr[0].location.page == 2
            assert result.units[0].methods == ["native_pdf"]
        if path.name == "mixed-same-page.pdf":
            assert any(block.method == "native_pdf" for block in result.blocks)


def test_ocr_scores_are_measured_word_values():
    tsv = (
        "level\tblock_num\tpar_num\tline_num\tleft\ttop\twidth\theight\tconf\ttext\n"
        "4\t2\t1\t1\t1\t1\t99\t99\t-1\t\n"
        "5\t2\t1\t1\t10\t20\t25\t20\t83.75\tTravel\n"
    )
    assert _ocr_lines(tsv) == [[("Travel", 83.75, 10, 20, 35, 40)]]


def test_word_document_preserves_order_headings_lists_and_tables(tmp_path):
    source = fixture_package(tmp_path / "word.docx", {
        "word/document.xml": """<document><body>
            <p><pPr><pStyle val="Heading1"/></pPr><r><t>1. Synthetic leave</t></r></p>
            <p><r><t>Eligibility is listed below.</t></r></p>
            <tbl><tr><tc><p><r><t>Role</t></r></p></tc><tc><p><r><t>Days</t></r></p></tc></tr>
            <tr><tc><p><r><t>Analyst</t></r></p></tc><tc><p><r><t>12</t></r></p></tc></tr></tbl>
            <p><pPr><numPr/></pPr><r><t>Manager approval required.</t></r></p>
            </body></document>""",
    })
    result = _extract(source)
    assert [block.content_type for block in result.blocks] == ["heading", "paragraph", "table", "list_item"]
    assert result.blocks[2].extracted_text == "Role\tDays\nAnalyst\t12"
    assert result.blocks[2].section == "1. Synthetic leave"


def test_spreadsheet_and_presentation(tmp_path):
    workbook = fixture_package(tmp_path / "cells.xlsx", {
        "xl/workbook.xml": '<workbook xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Synthetic" r:id="r1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": '<Relationships><Relationship Id="r1" Target="worksheets/sheet1.xml"/></Relationships>',
        "xl/worksheets/sheet1.xml": """<worksheet><sheetData><row r="4">
            <c r="A4" t="inlineStr"><is><t>Limit</t></is></c><c r="C4"><v>60</v></c>
            </row><row r="5"><c r="C5"><f>2+3</f></c></row></sheetData></worksheet>""",
    })
    sheet = _extract(workbook)
    assert sheet.blocks[0].location.worksheet == "Synthetic"
    assert sheet.blocks[0].location.row_start == 4
    assert sheet.blocks[0].extracted_text == "A4: Limit\tC4: 60"
    assert sheet.units[0].missing_content

    slides = fixture_package(tmp_path / "slide.pptx", {
        "ppt/presentation.xml": '<presentation xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sldIdLst><sldId r:id="r1" id="3"/></sldIdLst></presentation>',
        "ppt/_rels/presentation.xml.rels": '<Relationships><Relationship Id="r1" Target="slides/slide3.xml"/></Relationships>',
        "ppt/slides/slide3.xml": """<sld><cSld><spTree>
            <sp><txBody><p><r><t>Synthetic slide</t></r></p></txBody></sp>
            <graphicFrame><graphic><tbl><tr><tc><txBody><p><r><t>500 credits</t></r></p></txBody></tc></tr></tbl></graphic></graphicFrame>
            </spTree></cSld></sld>""",
    })
    presentation = _extract(slides)
    assert [block.content_type for block in presentation.blocks] == ["paragraph", "table"]
    assert presentation.blocks[1].location.slide == 1


def test_unsupported_unreadable_encrypted_and_unsafe_xml(tmp_path):
    unknown = tmp_path / "program.bin"
    unknown.write_bytes(b"\x7fELF\x00\x00")
    assert _extract(unknown).quality == "UNSUPPORTED"
    unreadable = tmp_path / "bad.pdf"
    unreadable.write_bytes(b"%PDF-1.7\nno pages or readable objects")
    assert _extract(unreadable).quality == "FAILED"

    pymupdf = pytest.importorskip("pymupdf")
    encrypted = tmp_path / "password.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page()
        pdf.save(encrypted, encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="synthetic-owner", user_pw="synthetic-user")
    assert "password_protected_pdf" in _extract(encrypted).warnings
    broken = fixture_package(tmp_path / "xml.docx", {
        "word/document.xml": '<!DOCTYPE document [<!ENTITY demo SYSTEM "file:///never-loaded">]><document>&demo;</document>',
    })
    assert "xml_declarations_disallowed" in _extract(broken).warnings


def test_alternative_pdf_parser_is_explicit_and_preserves_pages(tmp_path, monkeypatch):
    pytest.importorskip("pypdf")
    pymupdf = pytest.importorskip("pymupdf")
    from app.document_extraction.worker import extract

    source = make_pdf(tmp_path / "fallback.pdf", [
        ("Synthetic page one remains readable.", None), ("Synthetic page two remains readable.", None),
    ])

    def failed_native_open(*args, **kwargs):
        raise RuntimeError("synthetic native-parser failure")

    monkeypatch.setattr(pymupdf, "open", failed_native_open)
    result = extract(source, source.name, "application/pdf", "synthetic-document", "fallback-version")
    assert all(block.method == "recovery_pypdf" for block in result.blocks)
    assert [block.location.page for block in result.blocks] == [1, 2]
    assert result.quality == "PARTIALLY_EXTRACTED"
    assert "pdf_original_structure_unconfirmed" in result.coverage_warnings


def test_raster_preview_emits_only_png():
    pytest.importorskip("PIL")
    from app.document_extraction.extractor import preview_page

    preview = preview_page(image_bytes(), "png", 1)
    assert preview.startswith(b"\x89PNG\r\n\x1a\n")


def test_pdf_table_structure(tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    path = tmp_path / "table.pdf"
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        for y in [50, 75, 100]:
            page.draw_line((50, y), (235, y))
        for x in [50, 145, 235]:
            page.draw_line((x, 50), (x, 100))
        for point, text in [
            ((60, 65), "Synthetic role"), ((155, 65), "Days"),
            ((60, 90), "Analyst"), ((155, 90), "14"),
        ]:
            page.insert_text(point, text)
        pdf.save(path)
    result = _extract(path)
    tables = [block for block in result.blocks if block.content_type == "table"]
    assert len(tables) == 1
    assert tables[0].extracted_text == "Synthetic role\tDays\nAnalyst\t14"
    assert tables[0].bbox


def test_low_confidence_triggers_preprocessed_ocr_retry(monkeypatch):
    pytest.importorskip("PIL")
    from app.document_extraction import scanned
    from app.document_extraction.models import ExtractionResult, SourceLocation
    from app.document_extraction.worker import Output

    attempts = iter([
        [[("Trave1", 42.0, 10, 10, 55, 30)]],
        [[("Travel", 93.5, 10, 10, 55, 30)]],
    ])
    monkeypatch.setattr(scanned.shutil, "which", lambda _: "/test/tesseract")
    monkeypatch.setattr(scanned, "_run_ocr", lambda *_: next(attempts))
    result = ExtractionResult(document_id="synthetic", version_id="retry-1")
    output = Output(result)
    unit = output.unit(SourceLocation(index=1, page=1), "image")
    scanned.ocr(output, unit, image_bytes(low_contrast=True))
    output.finish()
    assert result.blocks[0].extracted_text == "Travel"
    assert result.blocks[0].method == "ocr_preprocessed"
    assert result.blocks[0].ocr_confidence == 93.5


def test_preview_composites_invisible_pixels_onto_white():
    image_module = pytest.importorskip("PIL.Image")
    from app.document_extraction.extractor import preview_page

    data = io.BytesIO()
    image_module.new("RGBA", (4, 4), (0, 0, 0, 0)).save(data, format="PNG")
    with image_module.open(io.BytesIO(preview_page(data.getvalue(), "png", 1))) as preview:
        assert preview.getpixel((0, 0)) == (255, 255, 255)
