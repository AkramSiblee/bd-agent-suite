"""Real implementations of the 3 documented LLM extension points.

This is the ONLY module in the package allowed to import `openai` --
`pbc_tracker.py`, `confirmations.py`, and `variance_narrative.py` all stay
free of any API dependency (CLAUDE.md principle 1: "deterministic core,
narrow LLM use"). `openai` is an optional dependency (the `llm` extras
group in pyproject.toml); a base install of this package makes zero API
calls possible.

Every implementation here is strictly opt-in, selected via a CLI flag in
pipeline.py's main() (never a default), and its use is disclosed in the Run
Manifest's Determinism_Notice -- this is the sanctioned, documented
exception to byte-identical reproducibility that the 3 extension points
already carve out of CLAUDE.md principle 5.
"""
from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Callable

from .confirmations import ConfirmationRecord
from .io_utils import _to_date
from .pbc_tracker import PBCItem, _index_from_section

try:
    import openai
except ImportError:  # pragma: no cover - exercised via the RuntimeError path in tests
    openai = None


def _require_openai():
    if openai is None:
        raise RuntimeError(
            "The 'openai' package isn't installed. Install the optional 'llm' extra "
            "to use this feature: pip install -e '.[llm]' -- and set the OPENAI_API_KEY "
            "environment variable (a .env file in the project root is loaded automatically "
            "if python-dotenv is installed)."
        )


def openai_complete_fn(model: str = "gpt-4o", api_key: str | None = None) -> Callable[[str], str]:
    """Returns a complete(prompt) -> str closure backed by a real OpenAI
    Chat Completions call. Reads OPENAI_API_KEY from the environment if
    api_key is omitted -- the key is never accepted as a CLI argument
    anywhere in this package, to avoid shell-history/process-list leakage."""
    _require_openai()
    client = openai.OpenAI(api_key=api_key)

    def complete(prompt: str) -> str:
        resp = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
        )
        return resp.choices[0].message.content

    return complete


def openai_vision_complete_fn(model: str = "gpt-4o", api_key: str | None = None):
    """Returns a complete_vision(prompt, content_block) -> str closure that
    sends an image content block alongside a text prompt. Separate from
    openai_complete_fn because confirmation-document extraction needs an
    actual multi-modal message, not just a text prompt -- reusing the plain
    text-only closure there would silently drop the image.

    `content_block` must be an OpenAI-shaped image part, e.g.
    {"type": "image_url", "image_url": {"url": "data:image/png;base64,..."}}.
    OpenAI's Chat Completions vision input only accepts images, not raw PDF
    bytes -- see _extract_confirmation_from_bytes, which raises a clear error
    for .pdf inputs rather than silently mishandling them."""
    _require_openai()
    client = openai.OpenAI(api_key=api_key)

    def complete_vision(prompt: str, content_block: dict) -> str:
        resp = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": [{"type": "text", "text": prompt}, content_block]}],
        )
        return resp.choices[0].message.content

    return complete_vision


class LLMPBCParser:
    """PBCParser Protocol implementation (see pbc_tracker.py) for firm PBC
    templates the deterministic RegexPBCParser doesn't fit. Enforces the
    same 'never invent, skip what doesn't parse' guarantee RegexPBCParser is
    tested on (tests/test_pbc_tracker.py::test_parses_30_of_31_items): a
    candidate item is only kept if its description text appears verbatim in
    the source raw_text, and only if it has a due date -- anything else is
    silently dropped, never guessed."""

    def __init__(self, complete_fn: Callable[[str], str]):
        self._complete_fn = complete_fn

    def parse(self, raw_text: str) -> list[PBCItem]:
        prompt = (
            "Extract every PBC (prepared-by-client) request line item from the text below. "
            "Return ONLY a JSON array of objects with keys: item_number, section, description, "
            "due_date (YYYY-MM-DD, or an empty string if no due date is stated for that item). "
            "Do not invent items or dates that are not present in the text -- if an item has no "
            "due date stated, still include it with due_date as an empty string.\n\n" + raw_text
        )
        try:
            candidates = json.loads(_extract_json_array(self._complete_fn(prompt)))
        except (json.JSONDecodeError, TypeError, ValueError):
            return []
        items = []
        for c in candidates:
            if not isinstance(c, dict):
                continue
            desc = str(c.get("description", "")).strip()
            due_date = str(c.get("due_date", "") or "").strip()
            if desc and desc in raw_text and due_date:
                section = str(c.get("section", "General"))
                items.append(PBCItem(
                    item_number=str(c.get("item_number", "")),
                    section=section,
                    description=desc,
                    due_date=due_date,
                    workpaper_index=_index_from_section(section),
                ))
        return items


def _extract_json_array(text: str) -> str:
    """Models sometimes wrap JSON in prose or a markdown code fence -- pull
    out the first top-level [...] array rather than requiring a perfectly
    bare response."""
    start = text.find("[")
    end = text.rfind("]")
    if start == -1 or end == -1 or end < start:
        raise ValueError("No JSON array found in LLM response")
    return text[start:end + 1]


def load_confirmations_from_documents(
    folder: Path, jurisdiction_country: str, vision_complete_fn: Callable[[str, dict], str]
) -> list[ConfirmationRecord]:
    """Scans a folder of confirmation PDFs/images and extracts a
    ConfirmationRecord per document. Used when the pipeline is run with
    --confirmation-source documents instead of the structured A6 workbook.
    `vision_complete_fn` must be a complete_vision(prompt, content_block) -> str
    closure, e.g. from openai_vision_complete_fn() -- NOT the plain
    text-only closure from openai_complete_fn()."""
    records = []
    for p in sorted(Path(folder).glob("*")):
        if p.suffix.lower() not in (".pdf", ".png", ".jpg", ".jpeg"):
            continue
        records.append(_extract_confirmation_from_bytes(
            p.read_bytes(), p.suffix.lstrip(".").lower(), jurisdiction_country, vision_complete_fn))
    return records


def _extract_confirmation_from_bytes(document_bytes: bytes, doc_type: str, jurisdiction_country: str,
                                      vision_complete_fn: Callable[[str, dict], str]) -> ConfirmationRecord:
    """Vision-based extraction, keyed by jurisdiction_country since
    confirmation form layouts vary by market (see
    .claude/agents/confirmation-tracking-agent.md). This is a real
    implementation kept in llm_adapters.py rather than in confirmations.py's
    `extract_confirmation_from_document` stub, so confirmations.py stays
    free of any openai import."""
    if doc_type == "pdf":
        raise ValueError(
            "OpenAI's Chat Completions vision input only accepts images (PNG/JPG), not raw PDF "
            "bytes. Convert PDF confirmations to images first (e.g. with pdf2image) before placing "
            "them in the --confirmation-documents-dir folder."
        )
    media_type = f"image/{'jpeg' if doc_type == 'jpg' else doc_type}"
    b64 = base64.standard_b64encode(document_bytes).decode("ascii")
    prompt = (
        f"This is a confirmation document for a {jurisdiction_country} audit engagement. "
        "Extract: document_type (BankStatement/ARConfirmation/APConfirmation), counterparty name, "
        "stated_balance (a number), as_of_date (YYYY-MM-DD), response_type (Positive/Negative/empty "
        "string if not applicable), and any exception note. Return ONLY a JSON object with keys: "
        "document_type, counterparty, stated_balance, as_of_date, response_type, note."
    )
    content_block = {"type": "image_url", "image_url": {"url": f"data:{media_type};base64,{b64}"}}
    raw = vision_complete_fn(prompt, content_block)
    data = json.loads(_extract_json_object(raw))
    return ConfirmationRecord(
        document_type=str(data.get("document_type", doc_type)),
        counterparty=str(data.get("counterparty", "")),
        stated_balance=float(data.get("stated_balance", 0) or 0),
        as_of_date=_to_date(data.get("as_of_date")),
        response_type=str(data.get("response_type", "") or ""),
        confirmation_protocol="LLM-extracted",
        note=str(data.get("note", "") or ""),
    )


def _extract_json_object(text: str) -> str:
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise ValueError("No JSON object found in LLM response")
    return text[start:end + 1]
