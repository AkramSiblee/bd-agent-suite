"""Corporate (RJSC) intake workbook: build the blank workbook and read a filled one.

Build:  python tools/corporate/intake.py   -> templates/Corporate_Intake_Workbook.xlsx
Sheets: Instructions, Fields (one row per template placeholder), Directors, Shareholders, Transactions.
The field list is taken from the template specs, so a new placeholder appears in the workbook on the next build.
Personal data (addresses, NID, TIN) belongs in the filled copy in input/, never in the knowledge base.
"""
import os
import sys
from datetime import date, datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import build_templates as bt  # noqa: E402
from calc_corporate_filings import TRANSACTIONS  # noqa: E402
from corp_comm_specs import COMM_TEMPLATES  # noqa: E402
from template_specs import DIR_KEYS, SH_KEYS, TEMPLATES, TX_KEYS  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
COMPANY_TYPES = ["private", "public", "opc"]
# Filled from the tables, the calculators or the transaction when left blank
DERIVED = {"director_names", "director_1_name", "director_2_name", "shareholder_1_name", "shareholder_2_name",
           "company_type_text", "stamp_duty_amount", "transaction_label", "follow_up_deadlines", "sole_member_name"}
# Typed values used by the calculators (in addition to text placeholders)
CALC_FIELDS = [("event_date", "Date the transaction takes effect: incorporation, allotment, appointment, resolution or AGM (date)"),
               ("incorporation_date_value", "Date of incorporation (date) - first AGM deadline"),
               ("financial_year_end_date", "Financial year-end for the current year (date) - OPC accounts deadline"),
               ("authorised_capital_value", "Authorised capital in BDT (number) - incorporation fees"),
               ("transfer_price_value", "Share transfer price in BDT (number) - stamp duty")]
HELP = {
    "company_name": "Exact name with LTD. / PLC. / OPC suffix (s.11A)",
    "registration_number": "RJSC registration number (C-xxxxx)",
    "effective_date": "Date shown on the documents, e.g. 15 July 2026",
    "financial_year_end": "Text, e.g. 30 June",
    "registered_office_address": "Full address in Bangladesh",
    "share_class": "e.g. ordinary", "nominal_value": "Per share, e.g. 10 or 100",
    "consideration": "e.g. BDT 1,000,000 paid by bank transfer",
    "signing_authority": "e.g. the managing director and any one director jointly",
    "secure_upload_link": "Link to the firm's secure client portal",
    "firm_name": "Your firm's name as it should appear on letters and emails",
    "special_resolution_text": "Full wording of the resolution",
    "agm_number": "e.g. 3rd",
}
DIRECTOR_HEADS = DIR_KEYS + ["TIN", "NID or passport no."]
SHAREHOLDER_HEADS = SH_KEYS
TRANSACTION_HEADS = TX_KEYS


def field_list():
    seen, out = set(), []
    for t in TEMPLATES + COMM_TEMPLATES:
        for p in bt.placeholders(t):
            if p not in seen and p not in DERIVED:
                seen.add(p)
                out.append((p, t["id"]))
    return out


def build_workbook(path):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation
    wb = Workbook()
    ins = wb.active
    ins.title = "Instructions"
    for r in ["Corporate (RJSC) intake workbook - Bangladesh, Companies Act 1994",
              "1. Fields: choose transaction_type and company_type first, then fill every field the transaction needs. Leave others blank.",
              "2. Directors, Shareholders, Transactions: one row per person or per allotment/transfer. The first rows feed "
              "director_1_name, shareholder_1_name, etc.",
              "3. Calculator rows (dates and numbers) must be real dates (yyyy-mm-dd) or numbers.",
              "4. Save the filled copy in input/ and run: python tools/corporate/generate.py input/<file>.xlsx",
              "Output: Word documents, client emails, deadlines.md and _missing_fields.md in output/<company>/.",
              "Never invent a name, address, date or share number: leave it blank and it is listed in _missing_fields.md.",
              "Personal data stays in input/ and output/. Documents are drafts for review by legal counsel before signing or filing."]:
        ins.append([r])
    ins["A1"].font = Font(bold=True, size=13)
    ins.column_dimensions["A"].width = 125
    ws = wb.create_sheet("Fields")
    ws.append(["Field", "Value", "Help", "First used in"])
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F4E79")
    ws.append(["transaction_type", "", "One of: " + ", ".join(sorted(TRANSACTIONS)), "generator"])
    ws.append(["company_type", "", "private, public or opc (taken from the transaction for incorporations)", "generator"])
    for k, h in CALC_FIELDS:
        ws.append([k, None, h, "deadline / fee calculator"])
    for k, src in field_list():
        ws.append([k, "", HELP.get(k, ""), src])
    dv1 = DataValidation(type="list", formula1='"' + ",".join(sorted(TRANSACTIONS)) + '"')
    ws.add_data_validation(dv1)
    dv1.add("B2")
    dv2 = DataValidation(type="list", formula1='"' + ",".join(COMPANY_TYPES) + '"')
    ws.add_data_validation(dv2)
    dv2.add("B3")
    for col, w in zip("ABCD", (34, 45, 70, 40)):
        ws.column_dimensions[col].width = w
    for name, heads in (("Directors", DIRECTOR_HEADS), ("Shareholders", SHAREHOLDER_HEADS),
                        ("Transactions", TRANSACTION_HEADS)):
        s = wb.create_sheet(name)
        s.append(heads)
        for c in s[1]:
            c.font = Font(bold=True)
        for i in range(len(heads)):
            s.column_dimensions[chr(65 + i)].width = 22
    tx = wb["Transactions"]
    dv3 = DataValidation(type="list", formula1='"allotment,transfer"')
    tx.add_data_validation(dv3)
    dv3.add("A2:A200")
    wb.save(path)
    return path


def _fmt(v):
    if isinstance(v, datetime):
        v = v.date()
    if isinstance(v, date):
        return "%d %s" % (v.day, v.strftime("%B %Y"))
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def read_workbook(path):
    """Return (values: dict str->str, calc: dict of typed values, tables: {directors, shareholders, transactions})."""
    from openpyxl import load_workbook
    wb = load_workbook(path, data_only=True)
    values, calc = {}, {}
    calc_keys = {k for k, _ in CALC_FIELDS}
    for row in wb["Fields"].iter_rows(min_row=2, values_only=True):
        k, v = row[0], row[1]
        if not k or v is None or (isinstance(v, str) and not v.strip()):
            continue
        if isinstance(v, datetime):
            v = v.date()
        if k in calc_keys:
            calc[k] = v
            continue
        values[k] = _fmt(v)

    def table(name):
        s = wb[name]
        heads = [c.value for c in s[1]]
        out = []
        for row in s.iter_rows(min_row=2, values_only=True):
            if row and any(x not in (None, "") for x in row):
                out.append({h: (_fmt(v) if v is not None else "") for h, v in zip(heads, row) if h})
        return out
    return values, calc, {"directors": table("Directors"), "shareholders": table("Shareholders"),
                          "transactions": table("Transactions")}


if __name__ == "__main__":
    p = build_workbook(os.path.join(ROOT, "templates", "Corporate_Intake_Workbook.xlsx"))
    print("written", p, "-", len(field_list()), "fields")
