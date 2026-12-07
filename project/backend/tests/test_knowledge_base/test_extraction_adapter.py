from types import SimpleNamespace

import pytest

from app.knowledge_base.extraction_adapter import approved_content_to_sections


SOURCE_SHA256 = "a" * 64


def make_block(
    block_id,
    text,
    *,
    document_id="policy",
    version_id="v1",
    review_status="APPROVED",
    section=None,
    index=1,
    page=None,
    worksheet=None,
    slide=None,
    row_start=None,
    row_end=None,
    bbox=None,
    coordinate_space=None,
):
    return SimpleNamespace(
        block_id=block_id,
        document_id=document_id,
        version_id=version_id,
        review_status=review_status,
        section=section,
        text=text,
        location=SimpleNamespace(
            index=index,
            page=page,
            worksheet=worksheet,
            slide=slide,
            row_start=row_start,
            row_end=row_end,
        ),
        bbox=bbox,
        coordinate_space=coordinate_space,
    )


def make_content(blocks, *, coverage_warnings=None):
    return SimpleNamespace(
        document_id="policy",
        version_id="v1",
        source_sha256=SOURCE_SHA256,
        coverage_warnings=coverage_warnings or [],
        blocks=blocks,
    )


def test_numbered_section_spanning_pages_keeps_each_source_reference():
    content = make_content(
        [
            make_block(
                "block-1",
                "1. Leave Policy\nAnnual leave starts here.",
                section="1",
                index=1,
                page=2,
            ),
            make_block(
                "block-2",
                "The next paragraph continues the same section.",
                index=2,
                page=3,
            ),
        ]
    )

    section = approved_content_to_sections(content)[0]

    assert section.section_id == "1"
    assert "Annual leave starts here." in section.text
    assert "continues the same section" in section.text
    assert [source.source_page for source in section.source_references] == [2, 3]
    assert [source.source_unit_index for source in section.source_references] == [1, 2]


def test_non_pdf_source_location_does_not_invent_a_page():
    content = make_content(
        [
            make_block(
                "block-sheet",
                "2. Spreadsheet policy\nApprovals are required.",
                index=5,
                worksheet="Policy",
                slide=4,
                row_start=10,
                row_end=12,
                bbox=(1.0, 2.0, 3.0, 4.0),
                coordinate_space="ocr_pixels",
            )
        ]
    )

    source = approved_content_to_sections(content)[0].source_references[0]

    assert source.source_page is None
    assert source.source_unit_index == 5
    assert source.worksheet == "Policy"
    assert source.slide == 4
    assert source.row_start == 10
    assert source.row_end == 12
    assert source.bbox == (1.0, 2.0, 3.0, 4.0)
    assert source.coordinate_space == "ocr_pixels"
    assert source.source_sha256 == SOURCE_SHA256


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (None, "Approved content is required"),
        (
            make_content(
                [make_block("block-1", "1. Policy\nText")],
                coverage_warnings=["missing_pages:2"],
            ),
            "coverage warnings",
        ),
        (
            make_content(
                [make_block("block-1", "1. Policy\nText", review_status="PENDING")]
            ),
            "must be approved",
        ),
        (
            make_content(
                [
                    make_block(
                        "block-1",
                        "1. Policy\nText",
                        document_id="another-policy",
                    )
                ]
            ),
            "source identity",
        ),
        (
            make_content(
                [
                    make_block(
                        "block-1",
                        "1. Policy\nText",
                        version_id="v2",
                    )
                ]
            ),
            "source identity",
        ),
    ],
)
def test_rejects_missing_or_incomplete_approved_content(content, message):
    with pytest.raises(ValueError, match=message):
        approved_content_to_sections(content)


def test_rejects_unmapped_content_and_duplicate_headings():
    with pytest.raises(ValueError, match="unambiguous numbered section"):
        approved_content_to_sections(
            make_content([make_block("block-1", "Unnumbered policy content")])
        )

    with pytest.raises(ValueError, match="Duplicate section heading"):
        approved_content_to_sections(
            make_content(
                [
                    make_block("block-1", "1. Policy\nFirst text", section="1"),
                    make_block("block-2", "1. Policy continued\nSecond text"),
                ]
            )
        )


def test_rejects_section_metadata_that_conflicts_with_heading():
    with pytest.raises(ValueError, match="conflicts with its heading"):
        approved_content_to_sections(
            make_content(
                [
                    make_block(
                        "block-1",
                        "2. Other Policy\nText",
                        section="1",
                    )
                ]
            )
        )
