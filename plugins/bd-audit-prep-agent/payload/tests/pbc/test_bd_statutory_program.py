"""Bangladesh statutory PBC items (knowledge/pbc/BD_Statutory_PBC_Items.csv) and the audit-program template built
from them (templates/03_PBC_Requests/BD_Statutory_Audit_Program.xlsx). The template must be exactly what the
builder writes from the knowledge file, and the PBC extractor must read every item from it unchanged."""
import openpyxl

from audit_suite.pbc.build_input_templates import (BD_PROGRAM_NAME, CONFIDENTIALITY_TIERS, OUT_DIR,
                                                   bd_statutory_items, build_bd_statutory_program)
from audit_suite.pbc.chase_engine import evaluate
from audit_suite.pbc.extract_pbc_items import CONFIDENCE_THRESHOLD, extract_from_xlsx
from audit_suite.pbc.utils import ITEM_ID_PATTERN

ITEMS = bd_statutory_items()
ENTITY = "Bonolota Knit Composite Ltd"


def _values(path):
    return [tuple(r) for r in openpyxl.load_workbook(path, data_only=True).active.iter_rows(values_only=True)]


def test_items_are_well_formed():
    ids = [i["Item ID"] for i in ITEMS]
    assert len(ids) == len(set(ids)) >= 25
    for i in ITEMS:
        assert ITEM_ID_PATTERN.fullmatch(i["Item ID"]) and "-BD-" in i["Item ID"], i["Item ID"]
        assert i["Confidentiality"] in CONFIDENTIALITY_TIERS, i["Item ID"]
        for field in ("Audit Area", "PBC Item Description", "Suggested Owner", "Applies To", "Basis"):
            assert i[field].strip(), (i["Item ID"], field)
        assert i["Status"] in ("Unverified", "Verified"), i["Item ID"]


def test_bangladesh_statutory_requests_are_covered():
    text = " ".join(i["PBC Item Description"] for i in ITEMS)
    for must in ("RJSC", "e-TIN", "return of income", "BIN", "Mushak 9.1", "Workers' Profit Participation Fund",
                 "DVS", "VDS", "CIB", "ERQ", "bKash", "BSEC", "Bangladesh Bank"):
        assert must in text, must


def test_personal_and_regulator_data_is_not_standard_tier():
    tier = {i["Item ID"]: i["Confidentiality"] for i in ITEMS}
    assert tier["EMP-BD-04"] == tier["EMP-BD-01"] == "Sensitive"          # payroll and WPPF: personal data
    assert tier["REG-BD-02"] == tier["RPT-BD-01"] == "Restricted"         # regulator inspections, related parties
    restricted = next(i for i in ITEMS if i["Confidentiality"] == "Restricted")
    assert not evaluate({"confidentiality": "Restricted", "status": "Requested", "item_id": restricted["Item ID"]}).eligible


def test_committed_template_is_what_the_builder_writes(tmp_path):
    fresh = build_bd_statutory_program(tmp_path / BD_PROGRAM_NAME)
    assert _values(fresh) == _values(OUT_DIR / BD_PROGRAM_NAME), \
        "re-run: python -m audit_suite.pbc.build_input_templates"


def test_extractor_reads_every_item_and_holds_blank_due_dates(tmp_path):
    items = extract_from_xlsx(OUT_DIR / BD_PROGRAM_NAME, ENTITY)
    assert [i["item_id"] for i in items] == [i["Item ID"] for i in ITEMS]
    by_id = {i["Item ID"]: i for i in ITEMS}
    for got in items:
        src = by_id[got["item_id"]]
        assert (got["description"], got["owner"], got["confidentiality"], got["audit_area"]) == \
               (src["PBC Item Description"], src["Suggested Owner"], src["Confidentiality"], src["Audit Area"])
        assert got["missing_fields"] == ["due_date"] and got["confidence"] < CONFIDENCE_THRESHOLD

    # Filled in as a team would (due dates added, inapplicable rows deleted), it extracts at full confidence.
    wb = openpyxl.load_workbook(OUT_DIR / BD_PROGRAM_NAME)
    ws = wb.active
    for r in range(ws.max_row, 4, -1):
        notes = ws.cell(row=r, column=8).value or ""
        if "only" in notes:
            ws.delete_rows(r)
        elif ws.cell(row=r, column=1).value:
            ws.cell(row=r, column=5, value="2025-07-31")
    filled = tmp_path / f"{ENTITY}_BD_Statutory_Audit_Program.xlsx"
    wb.save(filled)
    items = extract_from_xlsx(filled, ENTITY)
    assert items and all(not i["missing_fields"] and i["confidence"] >= CONFIDENCE_THRESHOLD for i in items)
    assert not {"REG-BD-01", "REG-BD-02", "REG-BD-03"} & {i["item_id"] for i in items}
