"""Corporate (RJSC) document generator: fixture share transfer, OPC incorporation, missing fields, company-type blocks."""
import os
import sys
import tempfile
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "corporate"))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import generate  # noqa: E402
import intake  # noqa: E402

FIXTURE = os.path.join(ROOT, "tests", "fixtures", "corporate_sample.xlsx")


def _text(path):
    import docx
    d = docx.Document(path)
    parts = [p.text for p in d.paragraphs]
    for t in d.tables:
        for row in t.rows:
            parts += [c.text for c in row.cells]
    return "\n".join(parts)


def _run(fields, directors=(), shareholders=(), transactions=()):
    from openpyxl import load_workbook
    tmp = tempfile.mkdtemp()
    x = intake.build_workbook(os.path.join(tmp, "intake.xlsx"))
    wb = load_workbook(x)
    ws = wb["Fields"]
    rows = {ws.cell(r, 1).value: r for r in range(2, ws.max_row + 1)}
    for k, v in fields.items():
        ws.cell(rows[k], 2).value = v
    for name, data in (("Directors", directors), ("Shareholders", shareholders), ("Transactions", transactions)):
        for r in data:
            wb[name].append(list(r))
    wb.save(x)
    return generate.generate(x, os.path.join(tmp, "out"))


def test_fixture_share_transfer():
    out = os.path.join(tempfile.mkdtemp(), "out")
    r = generate.generate(FIXTURE, out)
    files = sorted(os.listdir(out))
    assert "07_share_transfer_instrument.docx" in files and "08_board_resolution_approve_transfer.docx" in files
    assert "01_first_board_meeting_minutes.docx" not in files
    t7 = _text(os.path.join(out, "07_share_transfer_instrument.docx"))
    assert "BDT 75,000" in t7 and "BDT 5,000,000" in t7 and "Preparer note" not in t7
    assert "Investor C is the registered holder" in _text(os.path.join(out, "17_share_certificate.docx"))
    t18 = _text(os.path.join(out, "18_statutory_registers.docx"))
    assert "Shareholder B" in t18 and "Director B" in t18
    md = open(os.path.join(out, "deadlines.md"), encoding="utf-8").read()
    assert "2026-11-08" in md and "75,000.00" in md      # 90 days for certificates; 1.5% stamp duty
    assert "transferor_name" not in r["missing"] and "secure_upload_link" in r["missing"]


def test_opc_incorporation_one_director():
    r = _run({"transaction_type": "incorporation_opc", "event_date": date(2026, 9, 1),
              "incorporation_date_value": date(2026, 9, 1), "financial_year_end_date": date(2027, 6, 30),
              "authorised_capital_value": 2_500_000, "company_name": "Sample One Person Company",
              "nominee_name": "Nominee N"},
             directors=[("Member M", "", "", "Bangladeshi", "Business", "", "Director", "1 September 2026")],
             shareholders=[(1, "Member M", "", "Bangladeshi", "Business", "ordinary", 25000, 100)])
    out = r["out"]
    assert "19_opc_nominee_consent.docx" in os.listdir(out)
    t19 = _text(os.path.join(out, "19_opc_nominee_consent.docx"))
    assert "Nominee N" in t19 and "sole member of" in t19 and "Member M" in t19
    t1 = _text(os.path.join(out, "01_first_board_meeting_minutes.docx"))
    assert "one person company" in t1 and "Statutory meeting" not in t1
    t21 = _text(os.path.join(out, "21_closing_checklists.docx"))
    assert "Nominee consent" in t21 and "Forms I, VI, IX, X and XII" not in t21
    md = open(os.path.join(out, "deadlines.md"), encoding="utf-8").read()
    assert "2026-09-29" in md and "2026-10-01" in md and "2026-09-15" in md   # Form VI 28d, Form IX 30d, Form XII 14d
    assert "2027-12-27" in md                                                  # OPC accounts 180 days after year-end
    assert "14,900.00" in md                                                   # calc_company_law OPC example


def test_public_blocks_and_missing_fields():
    r = _run({"transaction_type": "incorporation_public", "company_name": "Sample PLC."},
             directors=[("Director A",), ("Director B",), ("Director C",)])
    t1 = _text(os.path.join(r["out"], "01_first_board_meeting_minutes.docx"))
    assert "Statutory meeting" in t1 and "{{managing_director_name}}" in t1
    assert "managing_director_name" in r["missing"] and "company_name" not in r["missing"]
    md = open(os.path.join(r["out"], "deadlines.md"), encoding="utf-8").read()
    assert "Enter event_date" in md and "enter authorised capital" in md


def test_private_drops_public_only_blocks():
    r = _run({"transaction_type": "agm_annual", "company_type": "private", "company_name": "Sample Trading LTD.",
              "event_date": date(2026, 12, 15)})
    t14 = _text(os.path.join(r["out"], "14_agm_notice.docx"))
    assert "retiring by rotation" not in t14 and "as the articles require" in t14
    t16 = _text(os.path.join(r["out"], "16_schedule_x_annual_return_particulars.docx"))
    assert "invitation to the public" in t16
    md = open(os.path.join(r["out"], "deadlines.md"), encoding="utf-8").read()
    assert "2027-01-05" in md and "2027-01-14" in md   # Schedule X 21 days, accounts 30 days after the AGM


def test_bad_transaction_type():
    try:
        _run({"transaction_type": "", "company_name": "X"})
    except ValueError as e:
        assert "transaction_type" in str(e)
        return
    raise AssertionError("expected ValueError")
