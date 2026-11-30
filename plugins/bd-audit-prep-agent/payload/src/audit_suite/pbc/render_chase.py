"""Render the chase letters Claude drafted into a Word file for the team to send, and log them.

    python -m audit_suite.pbc.render_chase [--drafts Working/03_PBC_Requests/chase_drafts.json]

Draft-only: nothing is sent. The drafts (written by Claude in /run-pbc-chase from chase_plan.json) are
checked against the plan and REFUSED (exit 1, nothing written, nothing logged) if any letter:
  - is for a client contact / entity the plan has no letter for, or covers an item the plan doesn't list for it;
  - names or describes a Restricted item, in a letter or its subject;
  - covers a secure-portal item (blocked from email by the privacy rules) without telling the client to use
    the secure portal;
  - omits an item it claims to cover.
Internal notes (escalations, non-response memos, disputes for the Manager) go in a separate section marked
for the engagement team only.

On success writes Output/03_PBC_Requests/Chase_Letters_<as_of>.docx, records each chased item in the chase
log (chase count +1, last chase date = as of; re-rendering the same date does not count twice), and
re-runs the cycle so the tracker and dashboard show it.

Drafts file shape:
{"as_of": "YYYY-MM-DD",
 "letters": [{"entity": str, "contact_name": str, "email": str, "subject": str,
              "paragraphs": [str, ...], "item_ids": [str, ...]}],
 "internal": [{"type": "escalation | non_response_memo | dispute_for_manager | other", "to": str,
               "subject": str, "paragraphs": [str, ...], "item_ids": [str, ...]}]}
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor

from audit_suite.core.paths import output_dir, working_dir
from audit_suite.pbc import cycle


class DraftRejected(ValueError):
    pass


# Words too common in PBC requests to signal that a letter describes a Restricted item.
COMMON = {"support", "schedule", "listing", "including", "provide", "please", "detail", "details", "documentation",
          "records", "report", "reports", "agreement", "global", "holdings", "meridian", "financial", "statements",
          "current", "period", "year", "years", "entity", "company", "item", "items", "reconcile", "reconciliation",
          "consolidated", "balance", "balances", "account", "accounts", "fiscal", "prepared", "supporting", "copies",
          "related", "separately", "request", "requested", "parent", "component", "group", "subsidiary"}

ITEM_ID = re.compile(r"(?<![A-Z0-9-])[A-Z]{2,8}(?:-[A-Z]{2,8}){0,3}-\d{2,3}(?![A-Z0-9-])")

# Backstop vocabulary for Restricted topics, on top of the firm's own Confidentiality Rules examples. A term is
# refused in a client letter unless one of that letter's own planned items uses it. Paraphrase can never be
# fully excluded by a text check: the documents say the letters must be reviewed before sending.
RESTRICTED_TOPICS = {
    "executive compensation": r"executive (pay|compensation|remuneration)|(ceo|cfo|coo|executive|director)s?'? (bonus|pay|salary|salaries|compensation)|"
                              r"leadership (team )?(pay|compensation)|pay packages?|bonus plans?|share grants?|stock (awards?|options)|"
                              r"equity (awards?|grants?)|severance|\bneos?\b|named executive",
    "legal": r"litigation|lawsuits?|legal (claims?|letters?|privilege)|outside counsel|privileged|settlement (talks|negotiations)",
    "related party": r"related[- ]part(y|ies)|intercompany loans?|loan agreement|management fees?|cost allocations?",
    "business combination": r"purchase price allocation|deal (valuation|model|economics)|acquisition agreements?",
    "fraud / whistleblower": r"whistle-?blow|fraud (allegation|investigation)|hotline (report|complaint)",
}
EMAILISH = re.compile(r"\be-?mail|\battach", re.I)
PORTAL_DENIAL = re.compile(r"(no need|not necessary|needn'?t|don'?t|do not|instead of|rather than|skip|bypass)\W+(\w+\W+){0,4}?(the )?secure portal|"
                           r"(just|simply) (e-?mail|send|attach)", re.I)


def restricted_terms() -> dict[str, str]:
    """Topic -> regex: the backstop vocabulary plus phrases from the firm's Restricted confidentiality rules."""
    terms = dict(RESTRICTED_TOPICS)
    rules_path = working_dir("pbc") / "config" / "confidentiality_rules.json"
    if rules_path.is_file():
        for r in json.loads(rules_path.read_text(encoding="utf-8")):
            if str(r.get("tier", "")).strip().lower() != "restricted":
                continue
            phrases = [p.strip() for p in re.split(r"[,;/]", str(r.get("rule___examples") or "")) if len(p.strip()) > 6]
            phrases = [p for p in phrases if len(p.split()) >= 2]
            if phrases:
                key = str(r.get("category") or "restricted").lower()
                firm = "|".join(re.escape(p.lower()) for p in phrases)
                terms[key] = f"{terms[key]}|{firm}" if key in terms else firm   # add to, never replace, the backstop
    return terms


def _sentences(text: str) -> list[str]:
    return [x for x in re.split(r"(?<=[.!?;:])\s+|\n+", text) if x.strip()]


def _restricted_hits(text: str, restricted: list[dict], terms: dict[str, str], allowed_text: str) -> list[str]:
    """Why `text` may disclose a Restricted item: its ID, its description (verbatim or reworded), or a
    Restricted topic not used by the letter's own items. Checked across every entity."""
    out, low, allowed_low = [], text.lower(), allowed_text.lower()
    for r in restricted:
        desc = (r.get("description") or "").lower()
        if len(desc) > 25 and desc[:40] in low:
            out.append(f"describes Restricted item {r['item_id']} ({r['entity']})")
            continue
        words = {w for w in re.findall(r"[a-z]{4,}", desc) if w not in COMMON}
        hits = {w for w in words if re.search(r"(?<![a-z])" + re.escape(w), low)}
        if len(words) >= 4 and len(hits) >= max(4, int(0.5 * len(words) + 0.5)):
            out.append(f"reads like Restricted item {r['item_id']} ({', '.join(sorted(hits))})")
    for topic, rx in terms.items():
        m = re.search(rx, low)
        if m and not re.search(rx, allowed_low):
            out.append(f"touches a Restricted topic ({topic}: '{m.group(0)}')")
    return out


def check(drafts: dict, plan: dict, restricted: list[dict], terms: dict[str, str] | None = None) -> list[str]:
    """Allow-list checks: a letter may name only its own planned items, goes only to the plan's contact and
    address, requests portal items only through the portal, and never discloses a Restricted item or topic.
    Internal notes touching Restricted matters must be addressed to the Partner (they go to a partner-only file)."""
    terms = restricted_terms() if terms is None else terms
    problems = []
    if str(drafts.get("as_of")) != str(plan.get("as_of")):
        problems.append(f"Drafts are dated {drafts.get('as_of')} but the chase plan is for {plan.get('as_of')} - re-run the cycle.")
    groups = {(g["entity"], g["contact_name"]): g for g in plan.get("letters_to_draft", [])}
    restricted_ids = {r["item_id"] for r in restricted}
    for n, L in enumerate(drafts.get("letters", []), 1):
        label = f"Letter {n} ({L.get('contact_name')}, {L.get('entity')})"
        g = groups.get((L.get("entity"), L.get("contact_name")))
        if g is None:
            problems.append(f"{label}: the chase plan has no letter for this contact and entity.")
            continue
        if L.get("email") and g.get("email") and L["email"].strip().lower() != g["email"].strip().lower():
            problems.append(f"{label}: addressed to {L['email']}, but the plan's contact email is {g['email']}.")
        allowed = {i["item_id"]: i for i in g["items"]}
        mine = [iid for iid in (L.get("item_ids") or []) if iid in allowed]
        text = " ".join([L.get("subject") or ""] + list(L.get("paragraphs") or []))
        for iid in L.get("item_ids") or []:
            if iid not in allowed:
                problems.append(f"{label}: {iid} is not chase-eligible for this contact in the plan.")
            elif not re.search(r"(?<![A-Z0-9-])" + re.escape(iid) + r"(?![A-Z0-9-])", text):
                problems.append(f"{label}: claims to cover {iid} but never mentions it.")
        related = {x for iid in mine for x in (allowed[iid].get("related_ids") or [])}
        for ref in sorted(set(ITEM_ID.findall(text))):
            if ref in mine or (ref in related and ref not in restricted_ids):
                continue
            why = "a Restricted item" if ref in restricted_ids else "not one of this letter's planned items"
            problems.append(f"{label}: mentions {ref} - {why}. A letter may name only the items it chases.")
        portal = [iid for iid in mine if allowed[iid]["channel"] == "secure_portal"]
        if portal:
            if PORTAL_DENIAL.search(text):
                problems.append(f"{label}: tells the client to bypass the secure portal ('{PORTAL_DENIAL.search(text).group(0)}').")
            # Everything said about an item: from each mention of its ID up to the next mention of another item ID
            # (or the end), so a portal instruction after a long description still counts.
            marks = [(m.start(), m.group(0)) for m in ITEM_ID.finditer(text)]
            for iid in portal:
                sents = [text[pos: next((p for p, x in marks if p > pos and x != iid), len(text))] for pos, x in marks if x == iid]
                if not any("secure portal" in x.lower() for x in sents):
                    problems.append(f"{label}: {iid} must be requested through the secure portal (privacy rule) - say so "
                                    "where the item is requested.")
                if any(EMAILISH.search(x) and "never" not in x.lower() and "not by" not in x.lower() for x in sents):
                    problems.append(f"{label}: {iid} is a secure-portal item - the sentence requesting it must not ask for email.")
        own_text = " ".join(str(allowed[i].get("description") or "") for i in mine)
        for why in _restricted_hits(text, restricted, terms, own_text):
            problems.append(f"{label}: {why} - Restricted matters never go in a client letter.")
    for n, m in enumerate(drafts.get("internal") or [], 1):
        text = " ".join([m.get("subject") or ""] + list(m.get("paragraphs") or []))
        named = [r for r in restricted_ids if re.search(r"(?<![A-Z0-9-])" + re.escape(r) + r"(?![A-Z0-9-])", text)]
        hits = named + _restricted_hits(text, restricted, terms, "")
        if hits and "partner" not in str(m.get("to") or "").lower():
            problems.append(f"Internal note {n} ({m.get('subject')}): concerns Restricted matters ({'; '.join(map(str, hits))[:160]}) "
                            "- address it to the Partner (it then goes in the partner-only file).")
    return problems


def _restricted_items() -> list[dict]:
    return [{"item_id": i["item_id"], "entity": i["entity"], "description": i.get("description")} for i in cycle.load_items()
            if (i.get("confidentiality_tier") or "") == "Restricted"]


def render(drafts: dict, plan: dict, out: Path) -> Path:
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name, st.font.size = "Calibri", Pt(11)
    from audit_suite.core.firm import load_profile
    firm = load_profile()
    t = doc.add_paragraph()
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = t.add_run("DRAFT CHASE LETTERS - NOT SENT")
    r.bold, r.font.size, r.font.color.rgb = True, Pt(16), RGBColor(0xC0, 0x00, 0x00)
    doc.add_paragraph(f"{firm.name} - PBC requests as of {plan['as_of']}. Review every letter before sending it from your "
                      "own mailbox: the product checks them, but cannot rule out every way of wording a confidential "
                      "matter. Nothing has been sent by the product.").alignment = WD_ALIGN_PARAGRAPH.CENTER
    if firm.name in ("Sample CPA LLP", "[Firm name]"):
        w = doc.add_paragraph()
        w.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = w.add_run("WARNING: the firm profile is still the sample - set your firm in knowledge/firm/Firm_Profile.xlsx before sending.")
        r.bold, r.font.color.rgb = True, RGBColor(0xC0, 0x00, 0x00)
    groups = {(g["entity"], g["contact_name"]): g for g in plan["letters_to_draft"]}
    for L in drafts.get("letters", []):
        doc.add_page_break()
        g = groups[(L["entity"], L["contact_name"])]
        hdr = doc.add_table(rows=0, cols=2)
        for k, v in (("To", f"{L['contact_name']} <{g.get('email') or 'email to confirm'}>"),
                     ("Entity", L["entity"]), ("Subject", L["subject"])):
            row = hdr.add_row().cells
            row[0].text, row[1].text = k, v
            row[0].paragraphs[0].runs[0].bold = True
            row[0].width, row[1].width = Inches(0.9), Inches(5.6)
        doc.add_paragraph()
        paras = list(L["paragraphs"])
        closing = paras.pop() if len(paras) > 1 else None   # the last paragraph is the sign-off
        for p in paras:
            doc.add_paragraph(p)
        items = {i["item_id"]: i for i in g["items"]}
        tbl = doc.add_table(rows=1, cols=4)
        tbl.style = "Light Grid Accent 1"
        for c, h in zip(tbl.rows[0].cells, ("Item", "What we need", "Originally due", "How to send")):
            c.text = h
        for iid in L["item_ids"]:
            i = items[iid]
            cells = tbl.add_row().cells
            what = i.get("description") or ""
            if i.get("sampled_references"):
                what += f" (sample: {i['sampled_references']})"
            cells[0].text, cells[1].text, cells[2].text = iid, what, str(i.get("due_date") or "")
            cells[3].text = "Secure portal only" if i["channel"] == "secure_portal" else "Email or portal"
        if closing:
            doc.add_paragraph()
            doc.add_paragraph(closing)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out)
    return out


def render_internal(drafts: dict, plan: dict, out: Path, partner: bool = False) -> Path | None:
    """Escalations, non-response memos and disputes: a separate file for the engagement team, never handed to
    whoever sends the client letters. Notes addressed to the Partner (Restricted matters) go to their own file."""
    internal = [m for m in (drafts.get("internal") or []) if ("partner" in str(m.get("to") or "").lower()) == partner]
    if not internal:
        return None
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name, st.font.size = "Calibri", Pt(11)
    h = doc.add_paragraph()
    who = "PARTNER ONLY - RESTRICTED MATTERS" if partner else "INTERNAL - ENGAGEMENT TEAM ONLY"
    r = h.add_run(f"{who} - PBC notes as of {plan['as_of']} (never send to the client)")
    r.bold, r.font.size, r.font.color.rgb = True, Pt(13), RGBColor(0xC0, 0x00, 0x00)
    for m in internal:
        doc.add_heading(f"{m.get('type', 'note').replace('_', ' ').title()}: {m.get('subject', '')}", level=2)
        doc.add_paragraph(f"To: {m.get('to', '')}").runs[0].italic = True
        for p in m.get("paragraphs") or []:
            doc.add_paragraph(p)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out)
    return out


def record(drafts: dict, plan: dict) -> int:
    state = cycle.load_state()
    done = {(e["date"], e["item_id"], e["entity"]) for e in state["chase_log"] if e.get("action") == "chase letter drafted"}
    groups = {(g["entity"], g["contact_name"]): g for g in plan["letters_to_draft"]}
    n = 0
    for L in drafts.get("letters", []):
        g = groups[(L["entity"], L["contact_name"])]
        chans = {i["item_id"]: i["channel"] for i in g["items"]}
        for iid in L["item_ids"]:
            if (plan["as_of"], iid, L["entity"]) in done:
                continue
            h = state["items"].setdefault(cycle._key(iid, L["entity"]), {"chase_count": 0})
            h["chase_count"] = h.get("chase_count", 0) + 1
            h["last_chase_date"] = plan["as_of"]
            state["chase_log"].append({"date": plan["as_of"], "item_id": iid, "entity": L["entity"],
                                       "contact": L["contact_name"], "action": "chase letter drafted",
                                       "channel": chans.get(iid)})
            n += 1
    cycle.save_state(state)
    return n


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Check and render Claude's chase drafts into a Word file (draft-only).")
    ap.add_argument("--drafts", type=Path, default=None)
    a = ap.parse_args(argv)
    w = working_dir("pbc")
    drafts_path = a.drafts or w / "chase_drafts.json"
    plan_path = w / "chase_plan.json"
    if not plan_path.is_file() or not drafts_path.is_file():
        print(f"NOT WRITTEN - need {plan_path.name} (run python -m audit_suite.pbc.cycle) and {drafts_path.name} "
              "(drafted in /run-pbc-chase).", file=sys.stderr)
        return 1
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    drafts = json.loads(drafts_path.read_text(encoding="utf-8"))
    # Re-rendering a date already rendered checks against the plan those letters were drafted from
    # (after a render the cycle re-runs and the chased items leave the live plan).
    snapshot = w / f"chase_plan_{drafts.get('as_of')}_rendered.json"
    if snapshot.is_file():
        plan = json.loads(snapshot.read_text(encoding="utf-8"))
    problems = check(drafts, plan, _restricted_items())
    if problems:
        print("NOT WRITTEN - the drafts break the chase plan:\n  - " + "\n  - ".join(problems), file=sys.stderr)
        return 1
    out = render(drafts, plan, output_dir("pbc") / f"Chase_Letters_{plan['as_of']}.docx")
    notes = render_internal(drafts, plan, output_dir("pbc") / f"PBC_Internal_Notes_{plan['as_of']}.docx")
    partner_notes = render_internal(drafts, plan, output_dir("pbc") / f"PBC_Partner_Notes_{plan['as_of']}.docx", partner=True)
    (w / f"chase_plan_{plan['as_of']}_rendered.json").write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")
    n = record(drafts, plan)
    cycle.run(dt.date.fromisoformat(plan["as_of"]))
    covered = {i for L in drafts.get("letters", []) for i in L["item_ids"]}
    missed = [i["item_id"] for g in plan["letters_to_draft"] for i in g["items"] if i["item_id"] not in covered]
    print(f"Wrote {out} ({len(drafts.get('letters', []))} letter(s)); "
          + (f"{notes} (engagement team only); " if notes else "")
          + (f"{partner_notes} (partner only); " if partner_notes else "")
          + f"{n} chase(s) logged.")
    if missed:
        print(f"Note: chase-eligible but not in any letter this cycle: {', '.join(missed)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
