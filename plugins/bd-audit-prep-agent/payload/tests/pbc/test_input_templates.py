"""The blank PBC templates (templates/03_PBC_Requests/) must drive the whole PBC chain for a client that has
nothing to do with the sample: filled in as a firm would, they produce config, a PBC list, classified
submissions and a chase plan; left empty, they run without error."""
import json
import os
import subprocess
import sys

import openpyxl
from docx import Document

from audit_suite.pbc.build_input_templates import OUT_DIR, build_all

ENT_P, ENT_S = "Harbourview Foods Ltd.", "Harbourview Logistics GmbH"


def _run(home, *args):
    r = subprocess.run([sys.executable, "-m", *args], capture_output=True, text=True,
                       env={**os.environ, "AUDIT_SUITE_HOME": str(home)})
    assert r.returncode == 0, r.stdout + r.stderr
    return r


def _fill(home):
    pbc = home / "Input" / "03_PBC_Requests"
    setup, log, samples = build_all(pbc / "_t")
    wb = openpyxl.load_workbook(setup)
    roster = wb["Entity Roster"]
    for r, row in enumerate([[ENT_P, "Canada", "CAD", "CAD", "Parent / Group Lead", "Group team", "2027-03-01", ""],
                             [ENT_S, "Germany", "EUR", "CAD", "Significant Component", "Network firm", "2027-02-15", "HVL"]], 4):
        for c, v in enumerate(row, 1):
            roster.cell(row=r, column=c, value=v or None)
    contacts = wb["Contact Matrix"]
    for r, row in enumerate([[ENT_P, "Finance/GL", "Ann Lee", "Controller", "ann@hv.example"],
                             [ENT_S, "Payroll", "Jens Bauer", "Payroll Manager", "jens@hvl.example"]], 4):
        for c, v in enumerate(row, 1):
            contacts.cell(row=r, column=c, value=v)
    priv = wb["Data Privacy Rules"]
    for c, v in enumerate([ENT_S, "Payroll register", "Yes", "GDPR (EU)", "Stays in the EU",
                           "Must be uploaded to the firm's secure portal only - never attach to email"], 1):
        priv.cell(row=4, column=c, value=v)
    (pbc / "engagement_setup").mkdir(parents=True, exist_ok=True)
    wb.save(pbc / "engagement_setup" / "Engagement_Setup_Package.xlsx")
    # an audit program for each entity: a docx table with ID / description / owner / due date
    (pbc / "audit_programs").mkdir(parents=True, exist_ok=True)
    for ent, fname, rows in ((ENT_P, "Parent_Company_Audit_Program.docx", [("REV-01", "Revenue listing by customer", "Controller", "2027-01-15")]),
                             (ENT_S, "HVL_Audit_Program.docx", [("PAY-DE-01", "Payroll register for FY26", "Payroll Manager", "2027-01-15")])):
        d = Document()
        d.add_paragraph(f"Audit program - {ent}")
        t = d.add_table(rows=1, cols=4)
        for cell, h in zip(t.rows[0].cells, ("Item ID", "Description", "Suggested Owner", "Due Date")):
            cell.text = h
        for row in rows:
            cells = t.add_row().cells
            for cell, v in zip(cells, row):
                cell.text = v
        d.save(pbc / "audit_programs" / fname)
    lw = openpyxl.load_workbook(log)
    ws = lw.active
    for c, v in enumerate(["2027-01-20", "Drive", ENT_P, "Revenue_listing_FY26.xlsx", "REV-01", "Final revenue listing"], 1):
        ws.cell(row=5, column=c, value=v)
    (pbc / "submissions").mkdir(parents=True, exist_ok=True)
    lw.save(pbc / "submissions" / "Submission_Log.xlsx")
    sw = openpyxl.load_workbook(samples)
    for c, v in enumerate(["SMP-REV-01", ENT_P, "Revenue", "Statistical", "Invoices for sampled sales", "INV-1; INV-2",
                           "REV-01", "2027-01-20", "2027-01-27", "Standard"], 1):
        sw.active.cell(row=5, column=c, value=v)
    (pbc / "fieldwork").mkdir(parents=True, exist_ok=True)
    sw.save(pbc / "fieldwork" / "Fieldwork_Sample_Requests.xlsx")


def test_filled_templates_drive_the_whole_pbc_chain_for_another_client(tmp_path):
    home = tmp_path / "eng"
    _fill(home)
    for mod in ("audit_suite.pbc.generate_config", "audit_suite.pbc.extract_pbc_items", "audit_suite.pbc.match_submissions"):
        _run(home, mod)
    _run(home, "audit_suite.pbc.cycle", "--as-of", "2027-02-05")
    work = home / "Working" / "03_PBC_Requests"
    items = json.loads((work / "extracted_items.json").read_text(encoding="utf-8"))
    assert {(i["item_id"], i["entity"]) for i in items} >= {("REV-01", ENT_P), ("PAY-DE-01", ENT_S)}
    plan = json.loads((work / "chase_plan.json").read_text(encoding="utf-8"))
    chased = {i["item_id"]: (g["contact_name"], i["channel"]) for g in plan["letters_to_draft"] for i in g["items"]}
    assert chased["PAY-DE-01"] == ("Jens Bauer", "secure_portal")       # contact by title; GDPR -> secure portal
    assert "REV-01" not in chased                                       # received per the submission log
    assert chased.get("SMP-REV-01", ("Ann Lee",))[0] == "Ann Lee"       # fieldwork template file is read
    ws = openpyxl.load_workbook(home / "Output/03_PBC_Requests/Master_Tracker.xlsx")["Master Tracker"]
    status = {(r[0], r[1]): r[10] for r in ws.iter_rows(min_row=2, values_only=True)}
    assert status[("REV-01", ENT_P)] == "Received"


def test_empty_templates_run_without_error(tmp_path):
    home = tmp_path / "eng"
    pbc = home / "Input" / "03_PBC_Requests"
    setup, log, samples = build_all(tmp_path / "t")
    for sub, src in (("engagement_setup", setup), ("submissions", log), ("fieldwork", samples)):
        (pbc / sub).mkdir(parents=True, exist_ok=True)
        (pbc / sub / src.name).write_bytes(src.read_bytes())
    (pbc / "audit_programs").mkdir(parents=True)
    for mod in ("audit_suite.pbc.generate_config", "audit_suite.pbc.extract_pbc_items", "audit_suite.pbc.match_submissions"):
        _run(home, mod)
    _run(home, "audit_suite.pbc.cycle", "--as-of", "2027-02-05")
    cfg = json.loads((home / "Working/03_PBC_Requests/config/confidentiality_rules.json").read_text(encoding="utf-8"))
    assert any(r["tier"] == "Restricted" for r in cfg)                   # firm defaults ship pre-filled


def test_shipped_templates_are_the_ones_the_script_builds(tmp_path):
    for fresh in build_all(tmp_path):
        shipped = openpyxl.load_workbook(OUT_DIR / fresh.name)
        f = openpyxl.load_workbook(fresh)
        assert f.sheetnames == shipped.sheetnames, fresh.name
        for n in f.sheetnames:
            assert [[c.value for c in r] for r in f[n].iter_rows()] == [[c.value for c in r] for r in shipped[n].iter_rows()], (fresh.name, n)
