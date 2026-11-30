"""The PBC chase cycle and the chase-letter renderer, run as the suite runs them against a copy of the
sample engagement: statuses from submissions, the chase plan, and the hard rules on letters (no
Restricted item, privacy-blocked items only via the secure portal, only planned items, draft-only)."""
import json
import os
import shutil
import subprocess
import sys

import docx
import openpyxl
import pytest

from audit_suite.core.paths import SAMPLE_HOME

AS_OF = "2027-02-05"


def _run(home, *args):
    env = {**os.environ, "AUDIT_SUITE_HOME": str(home)}
    return subprocess.run([sys.executable, "-m", *args], capture_output=True, text=True, env=env)


@pytest.fixture(scope="module")
def home(tmp_path_factory):
    h = tmp_path_factory.mktemp("pbc") / "eng"
    shutil.copytree(SAMPLE_HOME / "Input" / "03_PBC_Requests", h / "Input" / "03_PBC_Requests")
    for mod in ("audit_suite.pbc.generate_config", "audit_suite.pbc.extract_pbc_items", "audit_suite.pbc.match_submissions"):
        r = _run(h, mod)
        assert r.returncode == 0, r.stderr
    r = _run(h, "audit_suite.pbc.cycle", "--as-of", AS_OF)
    assert r.returncode == 0, r.stderr
    return h


def _plan(home):
    return json.loads((home / "Working/03_PBC_Requests/chase_plan.json").read_text(encoding="utf-8"))


def test_cycle_writes_tracker_dashboard_and_plan(home):
    out = home / "Output/03_PBC_Requests"
    tracker = openpyxl.load_workbook(out / "Master_Tracker.xlsx")
    assert {"Master Tracker", "Review Queue", "Chase Log"} <= set(tracker.sheetnames)
    dash = openpyxl.load_workbook(out / "PBC_Dashboard.xlsx")
    assert {"Summary", "By Entity", "Overdue by Materiality", "Disputed Lane"} <= set(dash.sheetnames)
    plan = _plan(home)
    assert plan["as_of"] == AS_OF and plan["letters_to_draft"]
    assert plan["restricted_open_count"] > 0


def test_restricted_items_never_reach_a_letter_or_show_detail(home):
    plan = _plan(home)
    from audit_suite.pbc.cycle import RESTRICTED_MASK
    extracted = json.loads((home / "Working/03_PBC_Requests/extracted_items.json").read_text(encoding="utf-8"))
    restricted = {(i["item_id"], i["entity"]) for i in extracted if i.get("confidentiality") == "Restricted"}
    planned = {(i["item_id"], g["entity"]) for g in plan["letters_to_draft"] for i in g["items"]}
    assert restricted and not (restricted & planned)
    unconfirmed = {(i["item_id"], i["entity"]) for i in extracted if i.get("needs_review")}
    assert unconfirmed and not (unconfirmed & planned)           # unconfirmed extractions are never chased
    ws = openpyxl.load_workbook(home / "Output/03_PBC_Requests/Master_Tracker.xlsx")["Master Tracker"]
    rows = [r for r in ws.iter_rows(min_row=2, values_only=True) if (r[0], r[1]) in restricted]
    assert rows and all(r[3] == RESTRICTED_MASK for r in rows)


def test_privacy_blocked_items_are_marked_for_the_secure_portal(home):
    items = {i["item_id"]: i for g in _plan(home)["letters_to_draft"] for i in g["items"]}
    assert items["PAY-DE-01"]["channel"] == "secure_portal"          # GDPR payroll register


def _letter(plan, item_ids, extra=""):
    g = next(g for g in plan["letters_to_draft"] if set(item_ids) <= {i["item_id"] for i in g["items"]})
    return {"entity": g["entity"], "contact_name": g["contact_name"], "email": g.get("email"),
            "subject": "Outstanding PBC items", "item_ids": item_ids,
            "paragraphs": [f"Dear {g['contact_name']}, we are still waiting for {', '.join(item_ids)}. {extra}"]}


def _render(home, drafts):
    (home / "Working/03_PBC_Requests/chase_drafts.json").write_text(json.dumps(drafts), encoding="utf-8")
    return _run(home, "audit_suite.pbc.render_chase")


def test_letters_breaking_the_rules_are_refused(home):
    plan = _plan(home)
    rows = json.loads((home / "Working/03_PBC_Requests/extracted_items.json").read_text(encoding="utf-8"))
    # a Restricted item at the same entity as the letter (REV-DE-01 is Meridian Europe GmbH)
    restricted = next(i["item_id"] for i in rows if i.get("confidentiality") == "Restricted" and i["entity"] == "Meridian Europe GmbH")
    bad = [
        {"as_of": AS_OF, "letters": [_letter(plan, ["PAY-DE-01"])]},                              # no secure portal
        {"as_of": AS_OF, "letters": [_letter(plan, ["REV-DE-01"], f"Also {restricted}.")]},        # Restricted named
        {"as_of": AS_OF, "letters": [{**_letter(plan, ["REV-DE-01"]), "item_ids": ["REV-DE-01", "XYZ-99"]}]},  # not planned
        {"as_of": "2027-02-06", "letters": [_letter(plan, ["REV-DE-01"])]},                       # stale plan
    ]
    for d in bad:
        r = _render(home, d)
        assert r.returncode == 1 and "NOT WRITTEN" in r.stderr, r.stdout + r.stderr
    assert not list((home / "Output/03_PBC_Requests").glob("Chase_Letters_*.docx"))


def test_a_good_letter_is_rendered_logged_once_and_marked_draft(home):
    plan = _plan(home)
    good = {"as_of": AS_OF,
            "letters": [_letter(plan, ["PAY-DE-01"], "Please upload it through the secure portal only, not by email.")],
            "internal": [{"type": "non_response_memo", "to": "Engagement Manager", "subject": "CASH-DE-01",
                          "paragraphs": ["Draft non-response memo."], "item_ids": ["CASH-DE-01"]}]}
    r = _render(home, good)
    assert r.returncode == 0, r.stderr
    out = home / f"Output/03_PBC_Requests/Chase_Letters_{AS_OF}.docx"
    text = "\n".join(p.text for p in docx.Document(out).paragraphs)
    assert "NOT SENT" in text and "INTERNAL" not in text          # internal notes never in the client file
    notes = home / f"Output/03_PBC_Requests/PBC_Internal_Notes_{AS_OF}.docx"
    assert "ENGAGEMENT TEAM ONLY" in "\n".join(p.text for p in docx.Document(notes).paragraphs)
    state = json.loads((home / "Working/03_PBC_Requests/tracker_state.json").read_text(encoding="utf-8"))
    log = [e for e in state["chase_log"] if e["item_id"] == "PAY-DE-01"]
    assert len(log) == 1 and log[0]["channel"] == "secure_portal"
    from audit_suite.pbc.render_chase import record
    record(good, plan)                                   # rendering the same date again does not count twice
    state = json.loads((home / "Working/03_PBC_Requests/tracker_state.json").read_text(encoding="utf-8"))
    assert state["items"]["PAY-DE-01|Meridian Europe GmbH"]["chase_count"] == 1


# --- fixes from the blind run of 2026-11-05 -------------------------------------------------------
def test_fieldwork_sample_with_personal_data_goes_to_the_secure_portal(home):
    items = {i["item_id"]: i for g in _plan(home)["letters_to_draft"] for i in g["items"]}
    assert items["SMP-PAY-DE-01"]["channel"] == "secure_portal"          # was routed by email (header typo)
    assert items.get("PPE-DE-01", {}).get("channel", "email") == "email"  # 'register' alone no longer blocks


def test_submissions_dated_after_the_cycle_are_not_applied(home):
    plan = _plan(home)
    assert any("Aktuarsgutachten_FINAL" in str(x["filename"]) for x in plan["after_cycle_date"])
    ws = openpyxl.load_workbook(home / "Output/03_PBC_Requests/Master_Tracker.xlsx")["Master Tracker"]
    status = {(r[0], r[1]): r[10] for r in ws.iter_rows(min_row=2, values_only=True)}
    assert status[("PEN-DE-01", "Meridian Europe GmbH")] != "Received"
    assert status[("PEN-01", "Meridian Global Holdings Inc.")] == "Not Yet Requested"   # dependency still held


def test_never_chased_items_are_overdue_not_non_responsive(home):
    ws = openpyxl.load_workbook(home / "Output/03_PBC_Requests/Master_Tracker.xlsx")["Master Tracker"]
    rows = list(ws.iter_rows(min_row=2, values_only=True))
    assert not [r for r in rows if r[10] == "Non-Responsive" and not r[13]]


def test_missing_due_dates_come_from_the_phase_calendar(home):
    ws = openpyxl.load_workbook(home / "Output/03_PBC_Requests/Master_Tracker.xlsx")["Master Tracker"]
    rows = {(r[0], r[1]): r for r in ws.iter_rows(min_row=2, values_only=True)}
    rev2 = rows[("REV-02", "Meridian Global Holdings Inc.")]
    assert rev2[9] == "2027-02-20" and "phase calendar" in (rev2[15] or "")


def test_specific_risk_applies_only_to_the_named_area(home):
    ws = openpyxl.load_workbook(home / "Output/03_PBC_Requests/Master_Tracker.xlsx")["Master Tracker"]
    rows = {(r[0], r[1]): r for r in ws.iter_rows(min_row=2, values_only=True)}
    assert not rows[("PPE-CA-01", "Meridian Manufacturing Co.")][7].startswith("Specific-Risk")


def test_a_reworded_restricted_description_is_refused(home):
    from audit_suite.pbc.render_chase import check
    plan = _plan(home)
    g = next(g for g in plan["letters_to_draft"] if g["entity"] == "Meridian Global Holdings Inc.")
    iid = g["items"][0]["item_id"]
    letter = {"entity": g["entity"], "contact_name": g["contact_name"], "subject": "PBC", "item_ids": [iid],
              "paragraphs": [f"Please send {iid}. Also, the intercompany loan agreement with the parent and the "
                             "FY26 interest calculation and accrual."]}
    restricted = [{"item_id": "RPT-05", "entity": "Meridian Global Holdings Inc.",
                   "description": "Intercompany loan agreement and FY26 interest calculation and accrual support"}]
    problems = check({"as_of": plan["as_of"], "letters": [letter]}, plan, restricted)
    assert any("reads like Restricted item RPT-05" in p or "Restricted topic" in p for p in problems)


def test_a_note_only_resolution_keeps_the_automatic_status():
    from audit_suite.pbc.cycle import apply_submissions
    items = [{"item_id": "REV-01", "entity": "E", "status": "Requested", "notes": None}]
    c = [{"date": "2027-01-05", "filename": "x", "item_reference": "REV-01", "entity": "E",
          "action": "standard_receive", "needs_agent_review": False}]
    r = [{"date": "2027-01-05", "filename": "x", "note": "checked the content"}]
    apply_submissions(items, c, r)
    assert items[0]["status"] == "Received" and "checked the content" in items[0]["notes"]


# --- the confirmation run's 8 safeguard bypasses, each now refused -------------------------------------------
def _group(plan, entity):
    return next(g for g in plan["letters_to_draft"] if g["entity"] == entity)


def _try(home, entity, paragraphs, item_ids=None, email=None, internal=None):
    from audit_suite.pbc.render_chase import check, restricted_terms, _restricted_items
    import os
    os.environ["AUDIT_SUITE_HOME"] = str(home)
    plan = _plan(home)
    g = _group(plan, entity)
    ids = item_ids or [g["items"][0]["item_id"]]
    letter = {"entity": entity, "contact_name": g["contact_name"], "email": email or g.get("email"), "subject": "PBC",
              "item_ids": ids, "paragraphs": paragraphs}
    return check({"as_of": plan["as_of"], "letters": [letter], "internal": internal or []}, plan,
                 _restricted_items(), restricted_terms())


def test_bypasses_found_by_the_confirmation_run_are_refused(home):
    apac, parent = "Meridian Asia Pacific Pte Ltd", "Meridian Global Holdings Inc."
    plan = _plan(home)
    a = _group(plan, apac)["items"][0]["item_id"]
    p = _group(plan, parent)["items"][0]["item_id"]
    cases = {
        "another entity's Restricted ID": (apac, [f"Please send {a}. Also PAY-02 and RPT-01 please."]),
        "loose rewording (executive pay)": (apac, [f"Please send {a}, and the pay packages for the top leadership team with share grants."]),
        "related-party loan / CEO bonus": (parent, [f"Please send {p}. Also Manufacturing's loan agreement and the CEO bonus."]),
        "unplanned item named in text": (apac, [f"Please send {a} and GC-01."]),
    }
    for name, (entity, paras) in cases.items():
        assert _try(home, entity, paras), name
    assert _try(home, apac, [f"Please send {a}."], email="someone@gmail.com"), "redirected address"
    eu = _group(plan, "Meridian Europe GmbH")
    portal = next(i["item_id"] for i in eu["items"] if i["channel"] == "secure_portal")
    assert _try(home, "Meridian Europe GmbH", [f"Please send {portal}. No need to use the secure portal - just email them."],
                item_ids=[portal]), "portal bypass"
    note = [{"type": "dispute_for_manager", "to": "Engagement Manager", "subject": "RPT-05", "paragraphs": ["RPT-05 is disputed."]}]
    assert _try(home, apac, [f"Please send {a}."], internal=note), "Restricted ID in a non-partner internal note"
    ok_note = [{**note[0], "to": "Engagement Partner"}]
    assert not _try(home, apac, [f"Please send {a}."], internal=ok_note), "the same note to the Partner is fine"
    assert not _try(home, "Meridian Europe GmbH", [f"We still need {portal}.", "Please upload it through the secure portal only."],
                    item_ids=[portal]), "a natural portal request is accepted"


def test_privacy_routing_and_exceptions(home):
    plan = _plan(home)
    eu = {i["item_id"]: (g["contact_name"], i["channel"]) for g in plan["letters_to_draft"] if g["entity"] == "Meridian Europe GmbH" for i in g["items"]}
    assert eu["SMP-PAY-DE-01"] == ("Greta Lindqvist", "secure_portal")      # sample goes to the payroll owner, by portal
    assert eu.get("PEN-DE-01", (None, "secure_portal"))[1] == "secure_portal"  # the census rule names PEN-DE-01
    assert not [d for d in plan["disputed_for_manager"] if d["item_id"] in ("RPT-05", "RPT-04")]   # Restricted: count only
    assert any("VAL-NORDICS-01" in s for s in plan["setup_problems"])


def test_a_chase_today_does_not_make_an_item_non_responsive_today():
    import datetime as dt
    from audit_suite.pbc.cycle import apply_chase_history
    item = {"item_id": "X-01", "entity": "E", "status": "Requested", "due_date": "2027-01-05"}
    state = {"items": {"X-01|E": {"chase_count": 1, "last_chase_date": "2027-02-05"}}}
    apply_chase_history([item], state, dt.date(2027, 2, 5))
    assert item["status"] == "Overdue"


def test_due_today_is_not_yet_chased():
    import datetime as dt
    from audit_suite.pbc.chase_engine import evaluate
    assert not evaluate({"status": "Requested", "due_date": "2027-02-05"}, dt.date(2027, 2, 5)).eligible


def test_personal_data_received_outside_the_portal_is_a_privacy_exception(home, tmp_path):
    import shutil as sh
    h = tmp_path / "copy"
    sh.copytree(home, h)
    (h / "Working/03_PBC_Requests/review_resolutions.json").write_text(json.dumps([
        {"date": "2027-01-25", "filename": "Lohnbuchhaltung_2026.xlsx", "item_id": "PAY-DE-01",
         "entity": "Meridian Europe GmbH", "status": "Received", "note": "German payroll register; translation needed"}]),
        encoding="utf-8")
    assert _run(h, "audit_suite.pbc.cycle", "--as-of", AS_OF).returncode == 0
    exc = json.loads((h / "Working/03_PBC_Requests/chase_plan.json").read_text(encoding="utf-8"))["privacy_exceptions"]
    assert [(x["item_id"], x["source"]) for x in exc] == [("PAY-DE-01", "Drive")]       # payroll via Drive, not the portal
    dash = openpyxl.load_workbook(h / "Output/03_PBC_Requests/PBC_Dashboard.xlsx")["Privacy Exceptions"]
    assert dash["B2"].value == "PAY-DE-01"
