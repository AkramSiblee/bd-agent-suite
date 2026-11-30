"""Write drafted confirmation requests and chase reminders to Word, for the engagement team to send.

The suite never sends anything and never runs --live, so without this file the drafted letters would exist only in
memory. Output/04_Confirmations/:
  Confirmation_Letters_<date>.docx    one request per page, grouped by type, each marked DRAFT
  Confirmation_Reminders_<date>.docx  chase reminders drafted this run (if any)

Bank, AR and legal requests are written in the client's voice (ISA 505 / AU-C 505): the team prints them on the
client's letterhead, has an authorised signatory sign, and sends them under the auditor's control so that replies
come back directly to the auditor. Intercompany requests are internal balance agreements.
"""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor

SECTIONS = [("bank", "Bank confirmations"), ("ar", "Accounts receivable confirmations"),
            ("legal", "Legal letters"), ("legal-bring-down", "Legal letters - bring-down"),
            ("intercompany", "Intercompany balance agreements")]


def _doc(title: str, lines: list[str]) -> Document:
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name, st.font.size = "Calibri", Pt(10.5)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(title)
    r.bold, r.font.size, r.font.color.rgb = True, Pt(15), RGBColor(0xC0, 0x00, 0x00)
    for line in lines:
        doc.add_paragraph(line)
    return doc


def _letter_page(doc: Document, letter, extra_rows: list[tuple[str, str]] = ()) -> None:
    doc.add_page_break()
    t = doc.add_table(rows=0, cols=2)
    t.style = "Light Grid Accent 1"
    for k, v in [("Reference", letter.record_reference), ("Send to", letter.recipient_email or "ADDRESS TO CONFIRM"),
                 ("Template", letter.template_used.replace("\\", "/").split("/templates/")[-1]),
                 *(("Form", "Negative confirmation - no reply expected unless the balance disagrees")
                   for _ in [0] if getattr(letter, "is_negative_ar", False)), *extra_rows]:
        cells = t.add_row().cells
        cells[0].text, cells[1].text = k, str(v)
        cells[0].paragraphs[0].runs[0].bold = True
        cells[0].width, cells[1].width = Inches(1.3), Inches(5.2)
    doc.add_paragraph()
    # Templates are wrapped at ~72 characters; once names and amounts are filled in, those breaks fall in the middle
    # of sentences. Running text is re-flowed; short lines (address blocks, amounts, headings) keep their breaks.
    for block in re.split(r"\n\s*\n", letter.body.strip()):
        lines = block.splitlines()
        labelled = any(re.match(r"\s*[A-Z][\w ()/.-]{1,30}:\s", x) for x in lines[1:]) or lines[0].startswith(("[", "("))
        flowing = len(lines) > 1 and not labelled and all(len(x) >= 50 and not x.startswith(" ") for x in lines[:-1])
        texts = [" ".join(x.strip() for x in lines)] if flowing else [x.rstrip() for x in lines]
        for i, text in enumerate(texts):
            para = doc.add_paragraph(text)
            para.paragraph_format.space_after = Pt(8 if i == len(texts) - 1 else 0)


def write_letters(batch, engagement: dict, out_dir: Path, on: date) -> Path:
    client = engagement.get("Client Name", "the client")
    doc = _doc("DRAFT CONFIRMATION REQUESTS - NOT SENT", [
        f"{client} - {engagement.get('Engagement Code', '')} - drafted {on.isoformat()}.",
        f"Bank, accounts receivable and legal requests are written in {client}'s name: print each on {client}'s letterhead, "
        "have an authorised signatory sign it, and send it yourselves (or through the e-confirmation platform) so that "
        "the reply comes back directly to the audit team. Never let the client send or receive the reply.",
        "Check every amount, address and email against the population before sending. Intercompany requests are internal "
        "balance agreements between group entities.",
        f"{len(batch.drafted)} request(s) drafted; {len(batch.blocked)} could not be drafted (listed at the end).",
    ])
    for key, heading in SECTIONS:
        letters = [x for x in batch.drafted if x.confirmation_type == key]
        if not letters:
            continue
        doc.add_page_break()
        doc.add_heading(f"{heading} ({len(letters)})", level=1)
        for x in letters:
            _letter_page(doc, x)
    if batch.blocked:
        doc.add_page_break()
        doc.add_heading("Not drafted - fix before sending", level=1)
        t = doc.add_table(rows=1, cols=3)
        t.style = "Light Grid Accent 1"
        for c, h in zip(t.rows[0].cells, ("Population", "Reference", "Why")):
            c.text = h
        for sheet, ref, why in batch.blocked:
            cells = t.add_row().cells
            cells[0].text, cells[1].text, cells[2].text = str(sheet), str(ref), str(why)
    out = Path(out_dir) / f"Confirmation_Letters_{on.isoformat()}.docx"
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out)
    return out


def write_reminders(chase_batch, engagement: dict, out_dir: Path, on: date) -> Path | None:
    letters = getattr(chase_batch, "letters", [])
    if not letters:
        return None
    doc = _doc("DRAFT CONFIRMATION REMINDERS - NOT SENT", [
        f"{engagement.get('Client Name', '')} - reminders drafted {on.isoformat()} for requests still unanswered.",
        "Send from the audit team's mailbox. Negative AR confirmations are never chased (a non-reply is the expected outcome).",
    ])
    tiers = {e.record_reference: e.tier for e in chase_batch.log}
    for x in letters:
        _letter_page(doc, x, [("Reminder", tiers.get(x.record_reference, ""))])
    out = Path(out_dir) / f"Confirmation_Reminders_{on.isoformat()}.docx"
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out)
    return out
