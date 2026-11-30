"""The blank confirmation templates (templates/04_Confirmations/) drive the whole confirmation pipeline for a client
that has nothing to do with the sample, and carry none of the sample's client data."""
import datetime as dt
import re

import docx
import openpyxl

from audit_suite.confirmations import main as conf_main
from audit_suite.confirmations.build_input_templates import OUT_DIR, build_all

ENT = "Harbourview Foods (UK) Limited"


def _setup(ws, values):
    for r in range(5, ws.max_row + 1):
        label = ws.cell(row=r, column=2).value
        if label in values:
            ws.cell(row=r, column=3, value=values[label])


def _row(ws, values):
    headers = [c.value for c in ws[3]]
    r = next(i for i in range(4, ws.max_row + 2) if not ws.cell(row=i, column=1).value)
    for k, v in values.items():
        ws.cell(row=r, column=headers.index(k) + 1, value=v)


def test_templates_carry_no_sample_client_data(tmp_path):
    book, _ = build_all(tmp_path)
    wb = openpyxl.load_workbook(book)
    text = " ".join(str(c.value) for ws in wb.worksheets for row in ws.iter_rows() for c in row if c.value)
    assert not re.search(r"Meridian|Fennimore|Okafor|MSG-FY|ctbank|Hargrove|Northgate", text)


def test_filled_template_runs_the_whole_pipeline_for_another_client(tmp_path):
    book, log = build_all(tmp_path / "t")
    wb = openpyxl.load_workbook(book)
    setup = wb["Engagement Setup"]
    for r in range(5, setup.max_row + 1):          # rename the placeholder entity rows
        label = str(setup.cell(row=r, column=2).value or "")
        if label.endswith("[Entity 1]"):
            setup.cell(row=r, column=2, value=label.replace("[Entity 1]", ENT))
    _setup(setup, {"Client Name": "Harbourview Foods Group", "Engagement Code": "HVF-FY26", "Period-End Date": "2026-12-31",
                   "Confirmation Date (Bank)": "2026-12-31", "Confirmation Date (AR)": "2026-12-31",
                   "Confirmation Date (Legal)": "2026-12-31", "Rollforward Required (Bank)": "N", "Rollforward Required (AR)": "N",
                   "Group Reporting Currency": "GBP", f"Component Framework — {ENT}": "ISA (UK) 505 / IAS 37",
                   "Group Materiality": "£200,000 GBP", f"Component Materiality — {ENT}": "£150,000 GBP",
                   "FX Rate Source & Convention": "Single-currency engagement (GBP)", "Bring-Down Letter Cutoff": "2027-02-15",
                   "Engagement Partner": "A. Partner", "Engagement Manager": "B. Manager", "EQCR": "N/A",
                   "Group Audit?": "N", "Component Auditors": "None", "Data Protection Note": "UK GDPR"})
    _row(wb["Bank Confirmation Population"], {"Entity/Component Name": ENT, "Jurisdiction / Template Standard": "UK-ICAEW",
                                              "Bank Name": "Example Bank plc", "Bank Contact Email": "confirmations@examplebank.co.uk",
                                              "Account Number(s)": "12-34-56 7890", "GL Balance (Local Currency)": 250000,
                                              "Local Currency": "GBP", "Confirmation Form Type": "Standard"})
    ar = wb["AR Confirmation Population"]
    for cust, email, bal in (("Coastline Grocers Ltd", "ap@coastline.example", 82000), ("Inland Markets plc", "ledger@inland.example", 61000)):
        _row(ar, {"Entity/Component Name": ENT, "Customer Name": cust, "Customer Contact Email": email,
                  "GL/Subledger Balance (Local Currency)": bal, "Local Currency": "GBP", "Confirmation Type": "Positive-Standard",
                  "Threshold Rule Applied": "All balances > £50,000", "Related Party? (self-reported)": "N"})
    gl = wb["GL_Subledger Extract"]
    for ref, bal in (("12-34-56 7890", 250000), ("Coastline Grocers Ltd", 82000), ("Inland Markets plc", 61000)):
        _row(gl, {"Entity/Component Name": ENT, "Account/Customer/Matter Reference": ref,
                  "GL Balance as of Confirmation Date": bal, "Local Currency": "GBP"})
    inp = tmp_path / "Confirmation_Input_Package.xlsx"
    wb.save(inp)
    lw = openpyxl.load_workbook(log)
    ws = lw.active
    for c, v in enumerate(["Coastline Grocers Ltd", "GBP", "2027-01-10", "Email", "ap@coastline.example", "82000"], 1):
        ws.cell(row=2, column=c, value=v)
    resp = tmp_path / "Confirmation_Response_Log.xlsx"
    lw.save(resp)

    out = tmp_path / "out"
    rc = conf_main.run(inp, "workpaper", responses=resp, dispatch_date=dt.date(2027, 1, 4), as_of=dt.date(2027, 2, 10),
                       out_path=out / "Workpaper.xlsx")
    assert rc == 0
    letters = docx.Document(out / "Confirmation_Letters_2027-01-04.docx")
    text = "\n".join(p.text for p in letters.paragraphs)
    assert "Harbourview Foods Group" in text and "250,000.00" in text and "Coastline Grocers Ltd" in text
    assert "ICAEW" in text or "UK" in text                                # UK bank form chosen by jurisdiction
    wp = openpyxl.load_workbook(out / "Workpaper.xlsx")
    assert {"Bank Tracker", "AR Tracker", "Exception Schedule"} <= set(wp.sheetnames)
    ar_rows = [r for r in wp["AR Tracker"].iter_rows(values_only=True) if r and "Coastline Grocers Ltd" in [str(x) for x in r]]
    assert ar_rows                                                         # the replied customer is tracked


def test_shipped_templates_are_the_ones_the_script_builds(tmp_path):
    for fresh in build_all(tmp_path):
        f, s = openpyxl.load_workbook(fresh), openpyxl.load_workbook(OUT_DIR / fresh.name)
        assert f.sheetnames == s.sheetnames
        for n in f.sheetnames:
            assert [[c.value for c in r] for r in f[n].iter_rows()] == [[c.value for c in r] for r in s[n].iter_rows()], n
