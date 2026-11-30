"""
Deterministic text extraction (Step 1). This module does not read for meaning -- it pulls
whatever text layer exists, falls back to OCR when the text layer is empty/near-empty, and
reports a confidence signal. Interpreting the result is Phase 1's job (a human/Claude Code
session), not this module's.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pdfplumber

MIN_CHARS_PER_PAGE_BEFORE_OCR = 40  # below this, treat the text layer as absent


@dataclass
class ExtractionResult:
    contract_id: str
    file_name: str
    page_count: int
    text: str
    extraction_method: str  # "text_layer" | "ocr" | "failed"
    ocr_confidence: float | None  # mean Tesseract word confidence, 0-100, when OCR was used
    needs_manual_rekey: bool
    error: str | None = None


def _extract_text_layer(path: Path) -> tuple[str, int]:
    text_parts = []
    with pdfplumber.open(str(path)) as pdf:
        page_count = len(pdf.pages)
        for page in pdf.pages:
            text_parts.append(page.extract_text() or "")
    return "\n".join(text_parts), page_count


def _extract_via_ocr(path: Path) -> tuple[str, float]:
    import pytesseract
    from pdf2image import convert_from_path

    images = convert_from_path(str(path))
    texts = []
    confidences = []
    for image in images:
        data = pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT)
        texts.append(" ".join(w for w in data["text"] if w.strip()))
        word_confs = [int(c) for c in data["conf"] if str(c).lstrip("-").isdigit() and int(c) >= 0]
        if word_confs:
            confidences.append(sum(word_confs) / len(word_confs))
    mean_confidence = sum(confidences) / len(confidences) if confidences else 0.0
    return "\n".join(texts), mean_confidence


def extract(contract_id: str, path: Path) -> ExtractionResult:
    file_name = path.name
    try:
        text, page_count = _extract_text_layer(path)
    except Exception as exc:  # corrupt/unreadable PDF
        return ExtractionResult(
            contract_id=contract_id, file_name=file_name, page_count=0, text="",
            extraction_method="failed", ocr_confidence=None, needs_manual_rekey=True, error=str(exc),
        )

    chars_per_page = len(text.strip()) / page_count if page_count else 0
    if chars_per_page >= MIN_CHARS_PER_PAGE_BEFORE_OCR:
        return ExtractionResult(
            contract_id=contract_id, file_name=file_name, page_count=page_count, text=text,
            extraction_method="text_layer", ocr_confidence=None, needs_manual_rekey=False,
        )

    try:
        ocr_text, confidence = _extract_via_ocr(path)
    except Exception as exc:
        return ExtractionResult(
            contract_id=contract_id, file_name=file_name, page_count=page_count, text=text,
            extraction_method="failed", ocr_confidence=None, needs_manual_rekey=True, error=str(exc),
        )

    # Tesseract confidence is 0-100; below ~60 on a lease document is unreliable enough that the
    # workflow calls for a human/Claude Code re-read of the actual image rather than trusting the
    # OCR dump (CLAUDE.md "Known failure modes").
    needs_rekey = confidence < 60
    return ExtractionResult(
        contract_id=contract_id, file_name=file_name, page_count=page_count, text=ocr_text,
        extraction_method="ocr", ocr_confidence=confidence, needs_manual_rekey=needs_rekey,
    )


def extract_population(contracts_dir: Path, id_to_filename: dict[str, str]) -> list[ExtractionResult]:
    results = []
    for contract_id, file_name in id_to_filename.items():
        path = contracts_dir / file_name
        if not path.exists():
            results.append(ExtractionResult(
                contract_id=contract_id, file_name=file_name, page_count=0, text="",
                extraction_method="failed", ocr_confidence=None, needs_manual_rekey=True,
                error="file not found in population folder",
            ))
            continue
        results.append(extract(contract_id, path))
    return results
