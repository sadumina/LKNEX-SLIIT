import pytest

from app.knowledge_base.extraction_adapter import approved_content_to_sections
from app.knowledge_base.version_resolution import (
    apply_amendment_with_provenance,
    parse_sections,
    compare_documents,
    resolve_document,
)

ORIGINAL = """1. Return Policy
Returns allowed within 30 days.

2. Refund Policy
Refunds processed within 5 days.

3. Receipt Policy
Receipt required."""

AMENDMENT = """1. Return Policy
Returns allowed within 14 days.

4. Exchange Policy
Exchanges allowed within 7 days."""


def test_section_detection():
    assert list(parse_sections(ORIGINAL)) == ["1", "2", "3"]


def test_change_detection():
    changes = compare_documents(ORIGINAL, AMENDMENT)
    assert [c["change_type"] for c in changes] == [
        "modified", "unchanged", "unchanged", "added"
    ]


def test_approved_changes():
    changes = compare_documents(ORIGINAL, AMENDMENT)
    result = resolve_document(changes, ["1", "4"])

    assert "14 days" in result
    assert "30 days" not in result
    assert "5 days" in result
    assert "Receipt required" in result
    assert "7 days" in result


def test_rejected_changes():
    changes = compare_documents(ORIGINAL, AMENDMENT)
    assert resolve_document(changes, []) == ORIGINAL


def test_explicit_deletion():
    changes = compare_documents(
        ORIGINAL, "", deleted_sections=("3",)
    )
    result = resolve_document(changes, ["3"])
    assert "Receipt required" not in result
    assert "30 days" in result


def test_multiple_amendments():
    first = resolve_document(
        compare_documents(ORIGINAL, AMENDMENT),
        ["1", "4"],
    )

    second = resolve_document(
        compare_documents(
            first,
            "2. Refund Policy\nRefunds processed within 3 days."
        ),
        ["2"],
    )

    assert "14 days" in second
    assert "3 days" in second
    assert "7 days" in second
    assert "Receipt required" in second
    assert "5 days" not in second


def test_duplicate_sections():
    with pytest.raises(ValueError):
        parse_sections("1. First\n\n1. Duplicate")


def test_unknown_approval():
    changes = compare_documents(ORIGINAL, AMENDMENT)
    with pytest.raises(ValueError):
        resolve_document(changes, ["99"])


def test_number_is_not_section():
    sections = parse_sections(
        "1. Return Policy\n14 days are allowed."
    )
    assert list(sections) == ["1"]


def test_invalid_deletion():
    with pytest.raises(ValueError):
        compare_documents(
            ORIGINAL, "", deleted_sections=("99",)
        )


def test_unstructured_amendment_requires_review():
    with pytest.raises(ValueError, match="human review"):
        compare_documents(
            ORIGINAL,
            "Change the return period to 14 days."
        )


def test_original_preamble_preserved():
    original = "Company Policy\n\n" + ORIGINAL

    changes = compare_documents(original, AMENDMENT)
    result = resolve_document(changes, ["1", "4"])

    assert result.startswith("Company Policy")
    assert "14 days" in result
    assert "Receipt required" in result


def test_source_provenance():
    from app.knowledge_base.version_resolution import (
        resolve_with_provenance,
    )

    result = resolve_with_provenance(
        changes=compare_documents(ORIGINAL, AMENDMENT),
        approved_sections=["1", "4"],
        original_version="1",
        amendment_version="2",
        original_document_id="policy-original",
        amendment_document_id="policy-amendment",
    )

    sections = {s["section_id"]: s for s in result}

    assert sections["1"]["source_version"] == "2"
    assert sections["2"]["source_version"] == "1"
    assert sections["3"]["source_version"] == "1"
    assert sections["4"]["source_version"] == "2"

    assert sections["1"]["source_document_id"] == "policy-amendment"
    assert sections["2"]["source_document_id"] == "policy-original"


def test_multiple_amendment_provenance():
    from app.knowledge_base.version_resolution import (
        resolve_with_provenance,
        apply_amendment,
    )

    first = resolve_with_provenance(
        compare_documents(ORIGINAL, AMENDMENT),
        ["1", "4"],
        "1", "2",
        "original", "amendment-1",
    )

    second = apply_amendment(
        current_sections=first,
        amendment_text=(
            "2. Refund Policy\n"
            "Refunds processed within 3 days."
        ),
        approved_sections=["2"],
        amendment_document_id="amendment-2",
        amendment_version="3",
    )

    sections = {s["section_id"]: s for s in second}

    assert sections["1"]["source_document_id"] == "amendment-1"
    assert sections["2"]["source_document_id"] == "amendment-2"
    assert sections["3"]["source_document_id"] == "original"
    assert sections["4"]["source_document_id"] == "amendment-1"

    assert "14 days" in sections["1"]["text"]
    assert "3 days" in sections["2"]["text"]


def _approved_sections(version_id, contents):
    from types import SimpleNamespace

    blocks = []
    for index, (section_id, text) in enumerate(contents, start=1):
        blocks.append(
            SimpleNamespace(
                block_id=f"{version_id}-block-{index}",
                document_id="policy",
                version_id=version_id,
                review_status="APPROVED",
                section=section_id,
                text=f"{section_id}. Section {section_id}\n{text}",
                location=SimpleNamespace(
                    index=index,
                    page=index,
                    worksheet=None,
                    slide=None,
                    row_start=None,
                    row_end=None,
                ),
                bbox=None,
                coordinate_space=None,
            )
        )
    content = SimpleNamespace(
        document_id="policy",
        version_id=version_id,
        source_sha256=(version_id.encode().hex() * 64)[:64],
        coverage_warnings=[],
        blocks=blocks,
    )
    return approved_content_to_sections(content)


def test_three_sequential_amendments_preserve_each_unchanged_source():
    current = _approved_sections(
        "v1",
        [("1", "Original one"), ("2", "Original two")],
    )

    amendment_v2 = _approved_sections("v2", [("1", "Updated one")])
    current = apply_amendment_with_provenance(
        current, amendment_v2, approved_sections={"1"}
    )

    amendment_v3 = _approved_sections("v3", [("2", "Updated two")])
    current = apply_amendment_with_provenance(
        current, amendment_v3, approved_sections={"2"}
    )

    amendment_v4 = _approved_sections("v4", [("1", "Updated one again")])
    current = apply_amendment_with_provenance(
        current, amendment_v4, approved_sections={"1"}
    )

    sections = {section.section_id: section for section in current}
    assert "Updated one again" in sections["1"].text
    assert sections["1"].source_references[0].source_version_id == "v4"
    assert "Updated two" in sections["2"].text
    assert sections["2"].source_references[0].source_version_id == "v3"


def test_rejected_change_preserves_text_and_original_source_references():
    current = _approved_sections("v1", [("1", "Original")])
    original = current[0]
    proposal = _approved_sections("v2", [("1", "Proposed")])

    resolved = apply_amendment_with_provenance(
        current, proposal, approved_sections=set()
    )

    assert resolved == [original]
    assert resolved[0].source_references == original.source_references


def test_only_approved_deletion_removes_a_section():
    current = _approved_sections(
        "v1",
        [("1", "Keep this"), ("2", "Remove this")],
    )

    rejected = apply_amendment_with_provenance(
        current,
        amendment_sections=[],
        approved_sections=set(),
        deleted_sections={"2"},
    )
    assert [section.section_id for section in rejected] == ["1", "2"]

    approved = apply_amendment_with_provenance(
        current,
        amendment_sections=[],
        approved_sections={"2"},
        deleted_sections={"2"},
    )
    assert [section.section_id for section in approved] == ["1"]


def test_unapproved_additions_are_not_inserted_and_duplicate_ids_rejected():
    current = _approved_sections("v1", [("1", "Original")])
    proposal = _approved_sections("v2", [("2", "New section")])

    assert apply_amendment_with_provenance(
        current, proposal, approved_sections=set()
    ) == current

    with pytest.raises(ValueError, match="Duplicate amendment section"):
        apply_amendment_with_provenance(
            current,
            proposal + proposal,
            approved_sections={"2"},
        )
