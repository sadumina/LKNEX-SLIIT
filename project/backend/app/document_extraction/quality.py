"""Deterministic quality indicators. OCR engine scores are kept separately."""

import unicodedata

from .models import ExtractionResult, Quality


def invalid_character_ratio(text: str) -> float | None:
    if not text:
        return None
    invalid = sum(
        char == "\ufffd" or unicodedata.category(char) in {"Co", "Cs", "Cc"} and not char.isspace()
        for char in text
    )
    return invalid / len(text)


def assess_text(text: str, confidence: float | None) -> tuple[Quality, list[str]]:
    invalid_ratio = invalid_character_ratio(text) or 0
    if invalid_ratio > 0.05 or confidence is not None and confidence < 45:
        return "LOW_QUALITY", ["unreadable_characters" if invalid_ratio > 0.05 else "ocr_low_confidence"]
    if invalid_ratio or confidence is not None and confidence < 80:
        return "REVIEW_REQUIRED", ["unreadable_characters" if invalid_ratio else "ocr_review_confidence"]
    return "HIGH_QUALITY", []


def assess_extraction_quality(result: ExtractionResult) -> Quality:
    if result.quality == "UNSUPPORTED":
        return "UNSUPPORTED"
    if not result.blocks:
        return "FAILED"
    if any(unit.missing_content for unit in result.units) or result.coverage_warnings:
        return "PARTIALLY_EXTRACTED"
    statuses = {block.quality for block in result.blocks} | {unit.quality for unit in result.units}
    if "LOW_QUALITY" in statuses:
        return "LOW_QUALITY"
    if result.warnings or "REVIEW_REQUIRED" in statuses:
        return "REVIEW_REQUIRED"
    return "HIGH_QUALITY"
