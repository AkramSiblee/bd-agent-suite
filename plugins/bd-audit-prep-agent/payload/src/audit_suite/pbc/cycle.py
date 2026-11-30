"""One PBC monitoring cycle: work out every item's status, what may be chased, what is blocked and why,
and write the tracker and dashboard the engagement team keeps.

    python -m audit_suite.pbc.cycle [--as-of YYYY-MM-DD]

Deterministic. Statuses are recomputed every cycle from the PBC list and everything in the submission
log (plus the team's resolutions of the submissions the classifier can't decide), so re-running is
safe. Only the chase history (what was drafted, when) is carried between cycles, in
Working/03_PBC_Requests/tracker_state.json.

Reads (Working/03_PBC_Requests/): extracted_items.json, submission_classifications.json, config/*.json,
                                   review_resolutions.json (optional; written by Claude in /run-pbc-chase)
Writes: Working/03_PBC_Requests/chase_plan.json   - what may be chased this cycle, grouped by client contact
        Output/03_PBC_Requests/Master_Tracker.xlsx  - every item and its status, review queue, chase log
        Output/03_PBC_Requests/PBC_Dashboard.xlsx   - progress, overdue, lanes; Restricted items as a count only

The chase letters themselves are drafted by Claude from chase_plan.json (analyst-led, never by this code)
and rendered by render_chase.py, which refuses any letter that breaks the plan.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from audit_suite.core.paths import output_dir, working_dir
from audit_suite.pbc import build_master_tracker as bmt
from audit_suite.pbc.chase_engine import _default_cadence_days, evaluate, should_draft_non_response_memo, should_escalate
from audit_suite.pbc.dashboard_builder import build_dashboard
from audit_suite.pbc.privacy_gate import _load_rules as _privacy_rules, check_transmission
from audit_suite.pbc.utils import business_days_between, canonical_entity, find_item_ids, parse_date

STATUSES = ("Not Yet Requested", "Requested", "Received", "Partial", "Rolled Forward — Confirmed No Change",
            "Overdue", "Disputed — Pending Manager Adjudication", "Escalated", "Non-Responsive")
RESTRICTED_MASK = "[Restricted - partner only]"

# Classifier outcomes the code may apply on its own (needs_agent_review is False). Anything else waits
# for the team's resolution in review_resolutions.json and is listed in the Review Queue meanwhile.
AUTO_STATUS = {
    "standard_receive": ("Received", None),
    "final_version_received": ("Received", "Final version received."),
    "duplicate_id_resolved_by_entity": ("Received", "Item ID shared by several entities - resolved by entity."),
    "rollforward_confirmed": ("Rolled Forward — Confirmed No Change", None),
    "dispute_pending_manager": ("Disputed — Pending Manager Adjudication", None),
    "partial_submission": ("Partial", None),
    "draft_version_pending_final": ("Partial", "Draft received; final version still due."),
    "wrong_period_quality_fail": ("Requested", "Submission failed quality check (wrong period) - still requested."),
}
NO_STATUS_CHANGE = {"gdpr_block", "non_response_candidate"}
ACTION_LABEL = {"standard_receive": "received", "final_version_received": "final version received",
                "duplicate_id_resolved_by_entity": "received (item ID shared by several entities - resolved by entity)",
                "rollforward_confirmed": "rolled forward - no-change representation", "dispute_pending_manager": "disputed by the client",
                "partial_submission": "partial submission", "draft_version_pending_final": "draft received - final due",
                "wrong_period_quality_fail": "failed quality check - wrong period", "gdpr_block": "draft blocked before sending (privacy)",
                "non_response_candidate": "no submission"}


def _paths():
    w, o = working_dir("pbc"), output_dir("pbc")
    return {"state": w / "tracker_state.json", "plan": w / "chase_plan.json", "resolutions": w / "review_resolutions.json",
            "classifications": w / "submission_classifications.json", "contacts": w / "config" / "contact_matrix.json",
            "team": w / "config" / "team_escalation.json", "tracker": o / "Master_Tracker.xlsx",
            "dashboard": o / "PBC_Dashboard.xlsx"}


def _load(path: Path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else default


def _key(item_id, entity) -> str:
    return f"{item_id}|{entity}"


def load_state() -> dict:
    return _load(_paths()["state"], {"items": {}, "chase_log": []})


def save_state(state: dict) -> None:
    p = _paths()["state"]
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(state, indent=2, ensure_ascii=False, default=str), encoding="utf-8")


def _submission_ref(c: dict) -> str:
    return f"{c.get('date')}|{c.get('filename')}"


def load_items() -> list[dict]:
    """The PBC list (audit programs + fieldwork samples) with materiality tiers, before any status."""
    # build_master_tracker resolves its paths at import; refresh them for the current engagement home
    bmt.EXTRACTED_PATH = working_dir("pbc") / "extracted_items.json"
    bmt.MATERIALITY_PATH = working_dir("pbc") / "config" / "materiality_thresholds.json"
    bmt.DEPENDENCY_PATH = working_dir("pbc") / "config" / "dependency_map.json"
    from audit_suite.core.paths import input_dir
    bmt.SAMPLE_REQUESTS_PATH = input_dir("pbc") / "fieldwork" / bmt.SAMPLE_REQUESTS_PATH.name
    items = bmt.load_static_items() + bmt.load_sample_items()
    bmt.apply_materiality(items)
    # A fieldwork sample goes to whoever owns the item it was drawn from (a payroll sample to Payroll/HR,
    # not to the finance fallback).
    owners = {_key(i["item_id"], i["entity"]): i.get("owner") for i in items if i.get("owner")}
    for i in items:
        if not i.get("owner") and i.get("population_item_id"):
            i["owner"] = owners.get(_key(i["population_item_id"], i["entity"]))
        m = re.search(r"Sampled references:\s*(.+)", str(i.get("notes") or ""))
        if m and m.group(1).strip() not in ("None", ""):
            i["sampled_references"] = m.group(1).strip()
    scope_specific_risk(items)
    apply_phase_due_dates(items)
    return items


def scope_specific_risk(items: list[dict]) -> None:
    """'specific risk (related party)' in an entity's materiality notes makes only that area specific-risk,
    not every item of the entity; the rest keep the default tier."""
    rows = _load(working_dir("pbc") / "config" / "materiality_thresholds.json", [])
    areas = {}
    for r in rows:
        notes = str(r.get("basis___notes") or "")
        # "specific risk (related party)" or "the related-party specific risk"
        m = re.search(r"specific[ -]risk\s*\(([^)]+)\)", notes, re.I) or \
            re.search(r"([a-z]+(?:[- ][a-z]+)?)\s+specific[ -]risk", notes, re.I)
        if m:
            area = re.sub(r"^(the|a|an|for)\s+", "", m.group(1).lower())
            areas[canonical_entity(str(r.get("entity", "")).split(" (")[0]) or r.get("entity")] = area
    for i in items:
        area = areas.get(i["entity"])
        if area and str(i.get("materiality_tier", "")).startswith("Specific-Risk"):
            words = [w for w in re.findall(r"[a-z]{4,}", area)]
            if "related" in area or "party" in area:
                words += ["intercompany", "management fee", "loan"]
            text = f"{i.get('audit_area')} {i.get('description')}".lower()
            if not any(w[:5] in text for w in words):
                i["materiality_tier"] = "Above Performance Materiality (default - confirm)"


def apply_cadence_overrides(items: list[dict]) -> None:
    """'<Entity>: every N business days' in the Cadence Defaults' override notes sets that entity's
    standard chase cadence."""
    rows = _load(working_dir("pbc") / "config" / "cadence_defaults.json", [])
    overrides = {}
    for r in rows:
        for ent, n in re.findall(r"([A-Z][^:;]{2,60}?):\s*every\s+(\d+)\s+business\s+days?", str(r.get("override_notes") or ""), re.I):
            name = canonical_entity(ent.strip())
            if name:
                overrides[name] = int(n)
    for i in items:
        if i["entity"] in overrides:
            i["cadence_override_days"] = overrides[i["entity"]]


def apply_phase_due_dates(items: list[dict]) -> None:
    """An item with no due date takes its entity's Year-End / Final phase due date from the phase calendar,
    marked as such, so it can become overdue and be chased in time."""
    cal = _load(working_dir("pbc") / "config" / "phase_calendar.json", [])
    final = {}
    for r in cal:
        if re.search(r"final|year.?end", str(r.get("phase") or ""), re.I) and r.get("due_date"):
            final.setdefault(canonical_entity(str(r.get("entity", ""))) or r.get("entity"), str(r["due_date"])[:10])
    for i in items:
        if not i.get("due_date") and final.get(i["entity"]):
            i["due_date"] = final[i["entity"]]
            i["notes"] = "; ".join(x for x in (i.get("notes"), "Due date from the phase calendar (Year-End / Final) - confirm") if x)


def apply_submissions(items: list[dict], classifications: list[dict], resolutions: list[dict],
                      as_of: dt.date | None = None, later: list | None = None, applied: list | None = None) -> list[dict]:
    """Apply each submission dated on or before the cycle date (in date order) to its item. Later-dated
    rows are not applied; they are appended to `later`. Returns the review queue: submissions the
    classifier flagged and the team hasn't resolved, and submissions that match no item."""
    by_key = {_key(i["item_id"], i["entity"]): i for i in items}
    resolved = {_submission_ref(r): r for r in resolutions}
    for r in resolutions:
        if r.get("status") and r["status"] not in STATUSES:
            raise ValueError(f"review_resolutions.json: '{r['status']}' is not a tracker status ({', '.join(STATUSES)})")
    queue = []
    for c in sorted(classifications, key=lambda x: str(x.get("date"))):
        when = parse_date(c.get("date"))
        if as_of and when and when > as_of:
            if later is not None:
                later.append({"date": str(c.get("date")), "filename": c.get("filename"), "item_reference": c.get("item_reference"),
                              "reason": "Dated after the cycle date - not applied (check the date, or run a later cycle)."})
            continue
        ref = _submission_ref(c)
        res = resolved.get(ref)
        ids = find_item_ids(c.get("item_reference") or "")
        entity = canonical_entity(c.get("entity") or "") or c.get("entity")
        item_id = (res or {}).get("item_id") or (ids[0] if ids else None)
        entity = (res or {}).get("entity") or entity
        item = by_key.get(_key(item_id, entity))
        if res:
            if item is None:
                queue.append({**c, "reason": f"Resolution names {item_id} ({entity}), which is not on the PBC list."})
                continue
            if res.get("status"):
                item["status"] = res["status"]
                if res["status"] == "Received":
                    item["date_received"] = str(c.get("date"))
            elif not c.get("needs_agent_review") and c.get("action") in AUTO_STATUS:
                # a note-only resolution keeps what the classifier decided
                item["status"] = AUTO_STATUS[c["action"]][0]
                if item["status"] == "Received":
                    item["date_received"] = str(c.get("date"))
            item["notes"] = "; ".join(x for x in (item.get("notes"), f"{c.get('date')}: {res.get('note') or 'resolved by team'}") if x)
            if applied is not None:
                applied.append((item, c))
            continue
        if c.get("needs_agent_review") or c.get("action") not in AUTO_STATUS:
            if c.get("action") in NO_STATUS_CHANGE and not c.get("needs_agent_review"):
                if item is not None:
                    item["notes"] = "; ".join(x for x in (item.get("notes"), f"{c.get('date')}: {ACTION_LABEL.get(c['action'], c['action'])}") if x)
                continue
            queue.append({**c, "reason": c.get("detail") or "Classifier could not decide - needs the team's review."})
            continue
        if item is None:
            queue.append({**c, "reason": f"No PBC item {item_id or '(no ID)'} for {entity} - match it by hand."})
            continue
        status, note = AUTO_STATUS[c["action"]]
        item["status"] = status
        if status == "Received":
            item["date_received"] = str(c.get("date"))
        if c["action"] == "final_version_received":
            item["version"] = "final"
        item["notes"] = "; ".join(x for x in (item.get("notes"), f"{c.get('date')}: {note or ACTION_LABEL.get(c['action'], c['action'])}") if x)
        if applied is not None:
            applied.append((item, c))
    return queue


def apply_dependencies(items: list[dict]) -> None:
    """Hold items whose prerequisites aren't in yet; release them once all are Received."""
    deps = _load(working_dir("pbc") / "config" / "dependency_map.json", [])
    received = {_key(i["item_id"], i["entity"]) for i in items if i["status"] in ("Received", "Rolled Forward — Confirmed No Change")}
    lookup: dict[str, list[dict]] = {}
    for d in deps:
        lookup.setdefault(_key(d["item_id"], d["entity"]), []).append(d)
    for item in items:
        mine = lookup.get(_key(item["item_id"], item["entity"]), [])
        if not mine:
            item["dependency_received"] = True
            continue
        item["depends_on"] = ", ".join(d["depends_on_item_id"] for d in mine)
        unmet = [d for d in mine if _key(d["depends_on_item_id"], d["depends_on_entity"]) not in received]
        item["dependency_received"] = not unmet
        if unmet and item["status"] == "Requested":
            item["status"] = "Not Yet Requested"
            item["notes"] = "; ".join(x for x in (item.get("notes"), "Held: waiting on " + ", ".join(
                f"{d['depends_on_item_id']} ({d['depends_on_entity']})" for d in unmet)) if x)


def apply_chase_history(items: list[dict], state: dict, today: dt.date) -> None:
    for item in items:
        h = state["items"].get(_key(item["item_id"], item["entity"]), {})
        item["chase_count"] = h.get("chase_count", 0)
        item["last_chase_date"] = h.get("last_chase_date")
        due = parse_date(item.get("due_date"))
        if item["status"] in ("Requested", "Partial") and due and due < today:
            item["status"] = "Overdue"
        last = parse_date(item.get("last_chase_date"))
        cadence = item.get("cadence_override_days") or _default_cadence_days(item)
        unanswered = bool(last) and business_days_between(last, today) >= cadence
        if item["status"] == "Overdue" and item["chase_count"] >= 1 and unanswered and should_draft_non_response_memo(item, today):
            item["status"] = "Non-Responsive"
        elif item["status"] == "Overdue" and should_escalate(item):
            item["status"] = "Escalated"


def _contact_for(item: dict, contacts: list[dict]) -> dict | None:
    """The client contact for an item: same entity, title or area matching the item's owner."""
    owner = (item.get("owner") or "").lower().strip()
    mine = [c for c in contacts if canonical_entity(c.get("entity") or "") == item["entity"] or c.get("entity") == item["entity"]]
    if owner:
        for c in mine:
            title, area = (c.get("title") or "").lower(), (c.get("functional_area") or "").lower()
            if owner == title or owner in title or (title and title in owner) or (area and (owner in area or area.split("/")[0] in owner)):
                return c
    for c in mine:
        if re.search(r"finance|gl|controller", f"{c.get('functional_area')} {c.get('title')}", re.I):
            return c
    return None


def privacy_channel(item: dict, extra: str = "", named_rules: bool = True):
    """The privacy decision for sending an item: the data-privacy rules (by data type, or - when named_rules - a
    rule naming the item's ID, e.g. the census supporting an actuarial report), then the item's own privacy note."""
    privacy = check_transmission(item["entity"], f"{item.get('description')} {item.get('data_privacy_flag') or ''} {extra}",
                                 "email_attachment")
    if not privacy.blocked and named_rules:
        try:
            rules = _privacy_rules()
        except (FileNotFoundError, ValueError):
            rules = []
        for rule in rules:
            if rule.get("entity") == item["entity"] and item["item_id"] in find_item_ids(str(rule.get("data_type") or "")) \
                    and re.search(r"never attach|must be uploaded|secure portal", str(rule.get("required_handling") or ""), re.I):
                return type(privacy)(blocked=True, reason=f"Privacy rule names {item['item_id']}.",
                                     required_handling=rule.get("required_handling"))
    own = str(item.get("data_privacy_flag") or "")
    if not privacy.blocked and re.search(r"secure portal|never (as )?(an )?email attachment|never attach|must be uploaded", own, re.I):
        privacy = type(privacy)(blocked=True, reason="Item's own privacy note.", required_handling=own)
    return privacy


def setup_problems(items: list[dict]) -> list[str]:
    """Setup rows that point at nothing: a dependency on an item or entity the PBC list doesn't have can never be
    released and must be fixed in the setup workbook."""
    keys = {_key(i["item_id"], i["entity"]) for i in items}
    out = []
    for d in _load(working_dir("pbc") / "config" / "dependency_map.json", []):
        for iid, ent, role in ((d.get("item_id"), d.get("entity"), "item"), (d.get("depends_on_item_id"), d.get("depends_on_entity"), "prerequisite")):
            if _key(iid, ent) not in keys:
                where = [i["entity"] for i in items if i["item_id"] == iid]
                out.append(f"Dependency Map: {role} {iid} ({ent}) is not on the PBC list"
                           + (f" - it is listed under {', '.join(where)}" if where else "") + ". Fix the setup workbook or the program.")
    return out


def build_plan(items: list[dict], today: dt.date, queue: list[dict], classifications: list[dict]) -> dict:
    contacts = _load(_paths()["contacts"], [])
    groups: dict[str, dict] = {}
    held, restricted, disputed, escalations, memos = [], 0, [], [], []
    restricted_disputed = 0
    for item in items:
        restricted_item = (item.get("confidentiality_tier") or "") == "Restricted"
        if restricted_item and item["status"] not in ("Received", "Rolled Forward — Confirmed No Change"):
            restricted += 1
        if item["status"] == "Disputed — Pending Manager Adjudication":
            if restricted_item:
                restricted_disputed += 1      # Restricted disputes go to the partner as a count, never detail
            else:
                disputed.append({"item_id": item["item_id"], "entity": item["entity"], "note": item.get("notes")})
        if item["status"] in ("Escalated",):
            escalations.append({"item_id": item["item_id"], "entity": item["entity"], "chase_count": item["chase_count"]})
        if item["status"] == "Non-Responsive" or (restricted_item and should_draft_non_response_memo(item, today)
                                                  and item["status"] not in ("Received", "Rolled Forward — Confirmed No Change")):
            memos.append({"item_id": item["item_id"], "entity": item["entity"], "restricted": restricted_item})
        decision = evaluate(item, today)
        if decision.eligible and item["status"] == "Non-Responsive":
            decision = type(decision)(False, "Non-responsive - a non-response memo, not another chase (spec Step 15).")
        if decision.eligible and str(item.get("notes") or "").startswith("NEEDS REVIEW"):
            # An extraction not yet confirmed by the team (/build-pbc-list) is never chased: it may be a
            # cross-reference, an incomplete row or the wrong entity.
            decision = type(decision)(False, "Extraction not yet confirmed - resolve it in /build-pbc-list before chasing.")
        if not decision.eligible:
            if item["status"] not in ("Received", "Rolled Forward — Confirmed No Change"):
                held.append({"item_id": item["item_id"] if not restricted_item else RESTRICTED_MASK,
                             "entity": item["entity"], "reason": decision.reason})
            continue
        privacy = privacy_channel(item)
        contact = _contact_for(item, contacts)
        cname = contact.get("contact_name") if contact else None
        gkey = f"{item['entity']}|{cname or 'CONTACT TO CONFIRM'}"
        g = groups.setdefault(gkey, {"entity": item["entity"], "contact_name": cname or "CONTACT TO CONFIRM",
                                     "title": contact.get("title") if contact else None,
                                     "email": contact.get("email") if contact else None, "items": []})
        due = parse_date(item.get("due_date"))
        g["items"].append({
            "item_id": item["item_id"], "description": item.get("description"), "due_date": item.get("due_date"),
            "days_overdue": (today - due).days if due and due < today else 0,
            "status": item["status"], "materiality_tier": item.get("materiality_tier"),
            "chase_number": item["chase_count"] + 1,
            "channel": "secure_portal" if privacy.blocked else "email",
            "channel_instruction": privacy.required_handling if privacy.blocked else None,
            "reason": decision.reason,
            "related_ids": [x for x in (item.get("population_item_id"),) if x],
            "sampled_references": item.get("sampled_references"),
        })
    blocked_drafts = sum(1 for c in classifications if c.get("action") == "gdpr_block")
    return {"as_of": today.isoformat(), "letters_to_draft": sorted(groups.values(), key=lambda g: (g["entity"], g["contact_name"])),
            "not_chased": held, "restricted_open_count": restricted, "disputed_for_manager": disputed,
            "escalations": escalations, "non_response_memos_due": memos, "review_queue": queue,
            "privacy_blocked_drafts_this_period": blocked_drafts,
            "restricted_disputed_count": restricted_disputed,
            "rules": ["Draft only - nothing is sent.", "Never name or describe a Restricted item in a letter.",
                      "Items with channel 'secure_portal' must be requested through the secure portal, never as an "
                      "email attachment; say so in the letter.", "Disputed items go to the Manager, not the client."]}


# ---------------- workbook output ----------------
NAVY = PatternFill("solid", fgColor="1F3864")
HEAD = Font(name="Arial", bold=True, color="FFFFFF", size=10)
BODY = Font(name="Arial", size=10)
LINE = Side(style="thin", color="BFBFBF")
BOX = Border(left=LINE, right=LINE, top=LINE, bottom=LINE)
STATUS_FILL = {"Received": "E2EFDA", "Rolled Forward — Confirmed No Change": "E2EFDA", "Overdue": "FCE4D6",
               "Escalated": "F8CBAD", "Non-Responsive": "F4B084", "Disputed — Pending Manager Adjudication": "FFF2CC",
               "Not Yet Requested": "EDEDED", "Partial": "DDEBF7"}


def _sheet(wb, title, headers, rows, widths=None):
    ws = wb.create_sheet(title)
    for i, h in enumerate(headers, 1):
        c = ws.cell(row=1, column=i, value=h)
        c.font, c.fill, c.border, c.alignment = HEAD, NAVY, BOX, Alignment(wrap_text=True, vertical="center")
    for r, row in enumerate(rows, 2):
        for i, v in enumerate(row, 1):
            c = ws.cell(row=r, column=i, value=v)
            c.font, c.border, c.alignment = BODY, BOX, Alignment(wrap_text=True, vertical="top")
    for i, w in enumerate(widths or [18] * len(headers), 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"
    return ws


def write_tracker(items, queue, state, today, path):
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    cols = ["Item ID", "Entity", "Audit Area", "Description", "Source", "Owner", "Confidentiality", "Materiality",
            "Depends On", "Due Date", "Status", "Date Received", "Version", "Chase Count", "Last Chase", "Notes"]
    rows = []
    for i in items:
        r = i.get("confidentiality_tier") == "Restricted"
        rows.append([i["item_id"], i["entity"], i.get("audit_area"), RESTRICTED_MASK if r else i.get("description"),
                     i.get("source"), i.get("owner"), i.get("confidentiality_tier"), i.get("materiality_tier"),
                     i.get("depends_on"), i.get("due_date"), i["status"], i.get("date_received"), i.get("version"),
                     i.get("chase_count"), i.get("last_chase_date"), RESTRICTED_MASK if r else i.get("notes")])
    ws = _sheet(wb, "Master Tracker", cols, rows, [12, 26, 14, 44, 16, 16, 13, 22, 14, 12, 22, 13, 9, 9, 12, 50])
    for r_idx, i in enumerate(items, 2):
        fill = STATUS_FILL.get(i["status"])
        if fill:
            ws.cell(row=r_idx, column=11).fill = PatternFill("solid", fgColor=fill)
    ws.auto_filter.ref = f"A1:{get_column_letter(len(cols))}{len(rows) + 1}"
    _sheet(wb, "Review Queue", ["Date", "Entity", "File / Subject", "Item Ref", "Classifier Outcome", "Why it needs review"],
           [[q.get("date"), q.get("entity"), q.get("filename"), q.get("item_reference"), q.get("action"), q.get("reason")] for q in queue],
           [12, 26, 34, 14, 26, 70])
    _sheet(wb, "Chase Log", ["Date", "Item ID", "Entity", "Contact", "Action", "Channel"],
           [[e.get("date"), e.get("item_id"), e.get("entity"), e.get("contact"), e.get("action"), e.get("channel")]
            for e in state.get("chase_log", [])], [12, 12, 26, 24, 30, 14])
    about = wb.create_sheet("About")
    for r, line in enumerate([f"PBC Master Tracker - as of {today.isoformat()}",
                              "Statuses are recomputed each cycle from the PBC list and the submission log (python -m audit_suite.pbc.cycle).",
                              "Restricted items are shown without description; details are held by the partner.",
                              "Chase letters are drafts for the team to send. Nothing is sent by the product."], 1):
        about.cell(row=r, column=1, value=line).font = Font(name="Arial", size=10, bold=(r == 1))
    about.column_dimensions["A"].width = 110
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def write_dashboard(items, plan, today, path):
    d = build_dashboard(items, blocked_draft_count=plan["privacy_blocked_drafts_this_period"])
    g = d["group_rollup"]
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    _sheet(wb, "Summary", ["Measure", "Value"], [
        ["As of", today.isoformat()], ["Items on the PBC list", g["total"]], ["Received or rolled forward", g["complete"]],
        ["% complete", f"{g['pct_complete']}%"], ["Overdue (incl. escalated / non-responsive)", g["overdue"]],
        ["Escalated", g["escalated"]], ["Disputed - waiting on the Manager", len(d["disputed_lane"])],
        ["Restricted items open (partner-handled; count only)", plan["restricted_open_count"]],
        ["Letters to draft this cycle", len(plan["letters_to_draft"])],
        ["Submissions waiting for the team's review", len(plan["review_queue"])],
        ["Privacy: drafts blocked before sending this period", plan["privacy_blocked_drafts_this_period"]],
        ["Privacy: personal data received outside the approved channel", len(plan.get("privacy_exceptions", []))],
        ["Restricted items disputed (partner; count only)", plan.get("restricted_disputed_count", 0)],
        ["Setup problems to fix", len(plan.get("setup_problems", []))],
        ["Non-response memos due", len(plan["non_response_memos_due"])]], [52, 18])
    _sheet(wb, "By Entity", ["Entity", "Items", "Complete", "% Complete", "Overdue", "Escalated", "Disputed"],
           [[e, v["total"], v["complete"], v["pct_complete"], v["overdue"], v["escalated"], v["disputed"]]
            for e, v in sorted(d["per_entity"].items())], [34, 9, 10, 11, 9, 10, 9])
    order = lambda t: (0 if t.lower().startswith("specific") else 1 if "above" in t.lower() else 2, t)
    _sheet(wb, "Overdue by Materiality", ["Materiality tier", "Overdue items"],
           [[t, n] for t, n in sorted(d["materiality_weighted_overdue"].items(), key=lambda kv: order(kv[0]))], [52, 14])
    _sheet(wb, "Vendor-Specialist Lane", ["Entity", "Items", "Complete", "Overdue"],
           [[e, v["total"], v["complete"], v["overdue"]] for e, v in sorted(d["vendor_specialist_lane"].items())], [34, 9, 10, 9])
    _sheet(wb, "Disputed Lane", ["Item ID", "Entity", "Note"],
           [[x["item_id"], x["entity"], x.get("note")] for x in plan["disputed_for_manager"]], [12, 30, 80])
    _sheet(wb, "Privacy Exceptions", ["Date", "Item ID", "Entity", "Received via", "Rule"],
           [[x["date"], x["item_id"], x["entity"], x["source"], x["rule"]] for x in plan.get("privacy_exceptions", [])], [12, 14, 30, 16, 70])
    _sheet(wb, "Setup Problems", ["Problem"], [[p] for p in plan.get("setup_problems", [])], [120])
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def run(as_of: dt.date | None = None) -> dict:
    today = as_of or dt.date.today()
    p = _paths()
    items = load_items()
    for i in items:
        i["status"] = "Requested"
    classifications = _load(p["classifications"], [])
    resolutions = _load(p["resolutions"], [])
    later: list = []
    applied: list = []
    queue = apply_submissions(items, classifications, resolutions, today, later, applied)
    apply_dependencies(items)
    state = load_state()
    apply_cadence_overrides(items)
    apply_chase_history(items, state, today)
    plan = build_plan(items, today, queue, classifications)
    plan["after_cycle_date"] = later
    plan["setup_problems"] = setup_problems(items)
    # Personal data that arrived through a channel the privacy rules don't allow (e.g. Drive instead of the
    # secure portal): an exception for the Manager, whatever the status.
    plan["privacy_exceptions"] = [
        {"date": str(c.get("date")), "item_id": it["item_id"] if it.get("confidentiality_tier") != "Restricted" else RESTRICTED_MASK,
         "entity": it["entity"], "source": c.get("source"),
         "rule": privacy_channel(it, str(c.get("filename") or ""), named_rules=False).required_handling}
        for it, c in applied
        # what the received file is (description, file name), not a rule naming the item for its supporting data
        if privacy_channel(it, str(c.get("filename") or ""), named_rules=False).blocked
        and "portal" not in str(c.get("source") or "").lower()
        and it["status"] in ("Received", "Partial")]
    p["plan"].parent.mkdir(parents=True, exist_ok=True)
    p["plan"].write_text(json.dumps(plan, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    write_tracker(items, queue, state, today, p["tracker"])
    write_dashboard(items, plan, today, p["dashboard"])
    return {"items": items, "plan": plan}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Run one PBC monitoring cycle (statuses, chase plan, tracker, dashboard).")
    ap.add_argument("--as-of", type=dt.date.fromisoformat, default=None, help="Cycle date (default: today).")
    a = ap.parse_args(argv)
    res = run(a.as_of)
    plan = res["plan"]
    n = len(res["items"])
    done = sum(1 for i in res["items"] if i["status"] in ("Received", "Rolled Forward — Confirmed No Change"))
    print(f"PBC cycle as of {plan['as_of']}: {done}/{n} items complete; "
          f"{len(plan['letters_to_draft'])} letter(s) to draft covering "
          f"{sum(len(g['items']) for g in plan['letters_to_draft'])} item(s); "
          f"{len(plan['review_queue'])} submission(s) for review; {plan['restricted_open_count']} Restricted item(s) open "
          f"(partner); {len(plan['disputed_for_manager'])} disputed (Manager).")
    print(f"Wrote {_paths()['plan']}, {_paths()['tracker']}, {_paths()['dashboard']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
