import pytest

from app.knowledge_base.version_resolution import (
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
