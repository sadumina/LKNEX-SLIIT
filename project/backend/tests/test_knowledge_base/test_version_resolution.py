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
