"""Adapt approved extraction blocks without importing the extraction package."""

from collections.abc import Mapping
import re

from app.schemas.document_versions import EffectiveSection, SourceReference

_SECTION_PATTERN = re.compile(r"^(\d+(?:\.\d+)+|\d+[.)])\s+(?=[A-Za-z])")
_MISSING = object()


def _value(source: object, name: str, default: object = None) -> object:
    if isinstance(source, Mapping):
        return source.get(name, default)
    return getattr(source, name, default)


def _required_text(source: object, name: str) -> str:
    value = _value(source, name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Approved content requires {name}")
    return value.strip()


def _section_id(value: object) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Block section must be a non-empty string")

    value = value.strip()
    match = _SECTION_PATTERN.match(value)
    section_id = match.group(1).rstrip(".)") if match else value
    if section_id == "preamble":
        raise ValueError("Unstructured content requires human review")
    return section_id


def approved_content_to_sections(
    approved_content: object,
) -> list[EffectiveSection]:
    """Convert Member 2's finalized approved content into sourced sections.

    The adapter intentionally uses structural access instead of importing
    ``app.document_extraction`` so this branch can run before that package is
    merged.
    """
    if approved_content is None:
        raise ValueError("Approved content is required")

    document_id = _required_text(approved_content, "document_id")
    version_id = _required_text(approved_content, "version_id")
    source_sha256 = _required_text(approved_content, "source_sha256")
    coverage_warnings = _value(approved_content, "coverage_warnings", _MISSING)
    if not isinstance(coverage_warnings, (list, tuple)):
        raise ValueError("Approved content requires coverage_warnings")
    if coverage_warnings:
        raise ValueError("Extraction coverage warnings require human review")

    blocks = _value(approved_content, "blocks", _MISSING)
    if not isinstance(blocks, (list, tuple)) or not blocks:
        raise ValueError("Approved content requires approved blocks")

    section_order: list[str] = []
    section_parts: dict[str, list[str]] = {}
    section_sources: dict[str, list[SourceReference]] = {}
    seen_headings: set[str] = set()
    current_section: str | None = None

    for block in blocks:
        block_document_id = _required_text(block, "document_id")
        block_version_id = _required_text(block, "version_id")
        if block_document_id != document_id or block_version_id != version_id:
            raise ValueError("Approved block source identity does not match content")

        if _value(block, "review_status") != "APPROVED":
            raise ValueError("Every extraction block must be approved")

        text = _value(block, "text")
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Approved blocks must contain non-empty text")

        location = _value(block, "location")
        if location is None:
            raise ValueError("Approved blocks require a source location")
        source_reference = SourceReference(
            source_document_id=document_id,
            source_version_id=version_id,
            source_sha256=source_sha256,
            block_id=_required_text(block, "block_id"),
            source_unit_index=_value(location, "index"),
            source_page=_value(location, "page"),
            worksheet=_value(location, "worksheet"),
            slide=_value(location, "slide"),
            row_start=_value(location, "row_start"),
            row_end=_value(location, "row_end"),
            bbox=_value(block, "bbox"),
            coordinate_space=_value(block, "coordinate_space"),
            method=_value(block, "method"),
            quality=_value(block, "quality"),
            ocr_confidence=_value(block, "ocr_confidence"),
            review_status=_value(block, "review_status"),
            reviewer_id=_value(block, "reviewer_id"),
            reviewed_at=_value(block, "reviewed_at"),
        )

        declared_section = _section_id(_value(block, "section"))
        active_section = declared_section or current_section
        block_parts: list[tuple[str, str]] = []
        lines: list[str] = []

        def save_part() -> None:
            content = "\n".join(lines).strip()
            if content:
                if active_section is None:
                    raise ValueError(
                        "Approved block content has no unambiguous numbered section"
                    )
                block_parts.append((active_section, content))

        for line in text.splitlines():
            match = _SECTION_PATTERN.match(line.strip())
            if match:
                save_part()
                heading_id = match.group(1).rstrip(".)")
                if heading_id in seen_headings:
                    raise ValueError(f"Duplicate section heading: {heading_id}")
                if declared_section is not None and heading_id != declared_section:
                    raise ValueError(
                        "Block section metadata conflicts with its heading"
                    )
                seen_headings.add(heading_id)
                active_section = heading_id
                current_section = heading_id
                lines = [line]
            else:
                if line.strip() and active_section is None:
                    raise ValueError(
                        "Approved block content has no unambiguous numbered section"
                    )
                lines.append(line)
        save_part()

        if active_section is not None:
            current_section = active_section

        for section_id, content in block_parts:
            if section_id not in section_parts:
                section_order.append(section_id)
                section_parts[section_id] = []
                section_sources[section_id] = []
            section_parts[section_id].append(content)
            if source_reference not in section_sources[section_id]:
                section_sources[section_id].append(source_reference)

    if not section_order:
        raise ValueError("Approved content contains no resolvable sections")

    return [
        EffectiveSection(
            section_id=section_id,
            text="\n\n".join(section_parts[section_id]),
            source_references=section_sources[section_id],
        )
        for section_id in section_order
    ]
