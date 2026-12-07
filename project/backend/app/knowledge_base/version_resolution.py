"""Document versioning and amendment resolution."""

import re
from collections.abc import Iterable, Sequence

from app.schemas.document_versions import EffectiveSection

SECTION_PATTERN = re.compile(
    r"^(\d+(?:\.\d+)+|\d+[.)])\s+(?=[A-Za-z])"
)


def parse_sections(text: str) -> dict[str, str]:
    """Split document text into numbered sections."""
    sections = {}
    current_id = "preamble"
    lines = []

    def save_section():
        content = "\n".join(lines).strip()
        if content:
            if current_id in sections:
                raise ValueError(
                    f"Duplicate section: {current_id}"
                )
            sections[current_id] = content

    for line in text.splitlines():
        match = SECTION_PATTERN.match(line.strip())

        if match:
            save_section()
            current_id = match.group(1).rstrip(".)")
            lines = [line]
        else:
            lines.append(line)

    save_section()
    return sections


def compare_documents(
    original_text: str,
    amendment_text: str,
    deleted_sections: tuple[str, ...] = (),
) -> list[dict]:
    """Compare an original document with a partial amendment."""
    original = parse_sections(original_text)
    amendment = parse_sections(amendment_text)

    if "preamble" in amendment:
        raise ValueError(
            "Unstructured amendment content requires human review"
        )

    if "preamble" in deleted_sections:
        raise ValueError("Cannot delete the preamble automatically")


    if not original or not amendment and not deleted_sections:
        raise ValueError("Missing document content")

    for section_id in deleted_sections:
        if section_id not in original or section_id in amendment:
            raise ValueError(f"Invalid deletion: {section_id}")

    changes = []

    for section_id, old_text in original.items():
        if section_id in deleted_sections:
            change_type = "deleted"
            new_text = None
        elif section_id not in amendment:
            change_type = "unchanged"
            new_text = old_text
        else:
            new_text = amendment[section_id]
            change_type = (
                "unchanged"
                if old_text == new_text
                else "modified"
            )

        changes.append({
            "section_id": section_id,
            "change_type": change_type,
            "original_text": old_text,
            "proposed_text": new_text,
        })

    for section_id, new_text in amendment.items():
        if section_id not in original:
            changes.append({
                "section_id": section_id,
                "change_type": "added",
                "original_text": None,
                "proposed_text": new_text,
            })

    return changes


def resolve_document(
    changes: list[dict],
    approved_sections: list[str],
) -> str:
    """Generate effective content using approved changes."""
    sections = []

    known_ids = {change["section_id"] for change in changes}
    if set(approved_sections) - known_ids:
        raise ValueError("Unknown approved section")

    for change in changes:
        section_id = change["section_id"]
        change_type = change["change_type"]

        if change_type == "unchanged":
            content = change["original_text"]
        elif section_id in approved_sections:
            content = change["proposed_text"]
        else:
            content = change["original_text"]

        if content:
            sections.append(content)

    return "\n\n".join(sections)


def resolve_with_provenance(
    changes: list[dict],
    approved_sections: list[str],
    original_version: str,
    amendment_version: str,
    original_document_id: str,
    amendment_document_id: str,
) -> list[dict]:
    """Resolve approved sections with source references."""

    known_ids = {c["section_id"] for c in changes}

    if set(approved_sections) - known_ids:
        raise ValueError("Unknown approved section")

    result = []

    for change in changes:
        section_id = change["section_id"]

        use_amendment = (
            section_id in approved_sections
            and change["change_type"] != "unchanged"
        )

        content = (
            change["proposed_text"]
            if use_amendment
            else change["original_text"]
        )

        if not content:
            continue

        result.append({
            "section_id": section_id,
            "text": content,
            "source_document_id": (
                amendment_document_id
                if use_amendment
                else original_document_id
            ),
            "source_version": (
                amendment_version
                if use_amendment
                else original_version
            ),
        })

    return result


def apply_amendment(
    current_sections: list[dict],
    amendment_text: str,
    approved_sections: list[str],
    amendment_document_id: str,
    amendment_version: str,
    deleted_sections: tuple[str, ...] = (),
) -> list[dict]:
    """Apply another amendment while preserving source history."""

    current_text = "\n\n".join(
        section["text"] for section in current_sections
    )

    changes = compare_documents(
        current_text,
        amendment_text,
        deleted_sections,
    )

    previous = {
        section["section_id"]: section
        for section in current_sections
    }

    if set(approved_sections) - {
        c["section_id"] for c in changes
    }:
        raise ValueError("Unknown approved section")

    result = []

    for change in changes:
        section_id = change["section_id"]

        if (
            section_id in approved_sections
            and change["change_type"] != "unchanged"
        ):
            if change["proposed_text"]:
                result.append({
                    "section_id": section_id,
                    "text": change["proposed_text"],
                    "source_document_id": amendment_document_id,
                    "source_version": amendment_version,
                })
        elif section_id in previous:
            result.append(previous[section_id].copy())

    return result


def apply_amendment_with_provenance(
    current_sections: Sequence[EffectiveSection],
    amendment_sections: Sequence[EffectiveSection],
    approved_sections: Iterable[str],
    deleted_sections: Iterable[str] = (),
) -> list[EffectiveSection]:
    """Apply approved section changes while preserving their source references.

    ``deleted_sections`` describes proposed deletions; a section is removed
    only when it is also present in ``approved_sections``. Unapproved edits
    retain the current section and its original provenance.
    """
    current_by_id: dict[str, EffectiveSection] = {}
    for section in current_sections:
        if section.section_id in current_by_id:
            raise ValueError(f"Duplicate current section: {section.section_id}")
        current_by_id[section.section_id] = section

    amendment_by_id: dict[str, EffectiveSection] = {}
    for section in amendment_sections:
        if section.section_id in amendment_by_id:
            raise ValueError(f"Duplicate amendment section: {section.section_id}")
        amendment_by_id[section.section_id] = section

    approved = set(approved_sections)
    proposed_deletions = set(deleted_sections)
    current_ids = set(current_by_id)
    amendment_ids = set(amendment_by_id)

    if proposed_deletions - current_ids:
        raise ValueError("Cannot delete an unknown section")
    if proposed_deletions & amendment_ids:
        raise ValueError("A section cannot be amended and deleted together")
    if approved - (amendment_ids | proposed_deletions):
        raise ValueError("Approved section has no proposed amendment or deletion")

    resolved: list[EffectiveSection] = []
    for section in current_sections:
        section_id = section.section_id
        if section_id in proposed_deletions and section_id in approved:
            continue
        if section_id in amendment_by_id and section_id in approved:
            resolved.append(amendment_by_id[section_id])
        else:
            resolved.append(section)

    for section in amendment_sections:
        if section.section_id not in current_by_id and section.section_id in approved:
            resolved.append(section)

    return resolved
