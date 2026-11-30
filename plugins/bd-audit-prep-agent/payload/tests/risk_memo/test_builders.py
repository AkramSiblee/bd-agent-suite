"""The risk-memo narrative is analyst-led (Claude in-session), but the two renderers
are deterministic and must keep their contract: sections in order with sources,
and real formulas (never hard-coded results) for every roll-up in the matrix."""
import json
import subprocess
import sys

import docx
import openpyxl

from audit_suite.risk_memo.build_matrix import build_matrix
from audit_suite.risk_memo.build_memo import build_memo

MEMO = {"meta": {"client": "Example Co", "period": "FY2026", "prepared_by": "Senior", "date": "2026-11-04"},
        "sections": [{"title": "Understanding the entity", "paragraphs": ["Para one."],
                      "sources": ["Questionnaire Q4"]},
                     {"title": "Significant risks", "paragraphs": ["Revenue cut-off."],
                      "tables": [{"headers": ["Risk", "Assertion"], "rows": [["Revenue", "Cut-off"]]}]}]}
MATRIX = {"group_audit": True,
          "risk_register": [{"Entity/Component": "Parent", "Account": "Revenue", "Significant risk (Y/N + criterion met)": "Y - fraud"},
                            {"Entity/Component": "Sub", "Account": "Inventory", "Significant risk (Y/N + criterion met)": "N"}],
          "group_rollup": [{"Component": "Parent", "Ownership %": 1, "Materiality Allocated": 100},
                           {"Component": "Sub", "Ownership %": 0.8, "Materiality Allocated": 50}],
          "itgc_coverage": [{"System/Service Org": "ERP", "Gap Identified (Y/N)": "Y"}],
          "escalation_log": [{"Item": "Going concern", "Status": "Open"}]}


def test_memo_sections_numbered_with_sources(tmp_path):
    out = tmp_path / "memo.docx"
    build_memo(MEMO, str(out))
    text = [p.text for p in docx.Document(out).paragraphs]
    assert "1. Understanding the entity" in text and "2. Significant risks" in text
    assert "Sources: Questionnaire Q4" in text


def test_matrix_uses_formulas_not_values(tmp_path):
    out = tmp_path / "matrix.xlsx"
    build_matrix(MATRIX, str(out))
    wb = openpyxl.load_workbook(out)
    reg = wb["Risk Register"]
    formulas = [c.value for row in reg.iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith("=")]
    assert any("COUNTIF" in f for f in formulas) and any("COUNTA" in f for f in formulas)
    assert wb["Group Roll-up"]["D2"].value.startswith("=COUNTIF('Risk Register'!")
    assert set(wb.sheetnames) >= {"Risk Register", "Group Roll-up", "ITGC & Service Org Coverage Map", "Escalation Log"}


def test_builders_run_as_modules(tmp_path):
    payload = tmp_path / "memo.json"
    payload.write_text(json.dumps(MEMO), encoding="utf-8")
    out = tmp_path / "m.docx"
    r = subprocess.run([sys.executable, "-m", "audit_suite.risk_memo.build_memo", str(payload), str(out)],
                       capture_output=True, text=True)
    assert r.returncode == 0 and out.is_file()


def test_group_rollup_does_not_total_materiality_given_as_text(tmp_path):
    """Component materiality in different currencies, or not yet allocated, must not be summed."""
    import openpyxl
    from audit_suite.risk_memo.build_matrix import build_matrix
    data = {"group_audit": True,
            "risk_register": [{"Entity/Component": "Sub A", "Account": "Revenue", "Significant risk (Y/N + criterion met)": "Y"}],
            "group_rollup": [{"Component": "Sub A", "Ownership %": 1, "Materiality Allocated": "USD 3,100,000"},
                             {"Component": "Sub B", "Ownership %": 1, "Materiality Allocated": "NOT YET ALLOCATED"}]}
    out = tmp_path / "m.xlsx"
    build_matrix(data, str(out))
    ws = openpyxl.load_workbook(out)["Group Roll-up"]
    total = [r for r in ws.iter_rows(values_only=True) if r[0] == "Group total"][0]
    assert isinstance(total[2], str) and "Not totalled" in total[2]
    assert str(total[3]).startswith("=SUM")


# --- firm profile and rating scale (knowledge/firm/) -----------------------------------------
def _firm(tmp_path):
    from audit_suite.core.firm import write_defaults, load_profile, load_scale
    profile, scale = write_defaults(tmp_path / "firm")
    return load_profile(profile), load_scale(scale)


def test_memo_carries_the_firm_letterhead_scale_version_and_signoff(tmp_path):
    profile, scale = _firm(tmp_path)
    out = tmp_path / "memo.docx"
    build_memo(MEMO, str(out), profile=profile, scale=scale)
    d = docx.Document(out)
    text = "\n".join(p.text for p in d.paragraphs)
    cells = "\n".join(c.text for t in d.tables for r in t.rows for c in r.cells)
    assert "Sample CPA LLP" in text and "PLACEHOLDER" not in text
    assert scale.version in cells
    assert "Reviewed by (Engagement Manager)" in cells and "Approved by (Engagement Partner)" in cells


def test_matrix_refuses_ratings_that_break_the_firm_scale(tmp_path):
    import pytest
    from audit_suite.risk_memo.build_matrix import RatingScaleError
    _, scale = _firm(tmp_path)
    bad = {"risk_register": [{"Account": "Revenue", "Likelihood": "Probable", "Magnitude": "Material", "Combined rating": "Moderate"},
                             {"Account": "Cash", "Likelihood": "Likely", "Magnitude": "Material", "Combined rating": "Elevated"}]}
    with pytest.raises(RatingScaleError) as e:
        build_matrix(bad, str(tmp_path / "m.xlsx"), scale=scale)
    assert "scale gives 'Significant'" in str(e.value) and "'Likely' is not a level" in str(e.value)


def test_matrix_records_the_scale_it_used(tmp_path):
    _, scale = _firm(tmp_path)
    good = {"risk_register": [{"Account": "Revenue", "Likelihood": "Probable", "Magnitude": "Material", "Combined rating": "Significant"}]}
    out = tmp_path / "m.xlsx"
    build_matrix(good, str(out), scale=scale)
    ws = openpyxl.load_workbook(out)["Rating Scale"]
    assert ws["B1"].value == scale.version
    assert any(r[0] == "Probable" and "Significant" in r for r in ws.iter_rows(values_only=True))


def test_a_firm_can_change_the_grid_without_code(tmp_path):
    import openpyxl as ox
    from audit_suite.core.firm import write_defaults, load_scale
    _, path = write_defaults(tmp_path / "firm")
    wb = ox.load_workbook(path)
    wb["Grid"]["C3"] = "Elevated"            # Possible x Moderate: Moderate -> Elevated
    wb["Version"]["B2"] = "Acme CPA scale v2"
    wb.save(path)
    s = load_scale(path)
    assert s.rating("Possible", "Moderate") == "Elevated" and s.version == "Acme CPA scale v2"


def test_rollup_counts_every_label_a_component_matches_and_shows_unassigned(tmp_path):
    import subprocess as sp
    from audit_suite.risk_memo.recalc import soffice, recalc
    data = {"group_audit": True,
            "risk_register": [{"Entity/Component": "Group", "Account": "Override", "Significant risk (Y/N + criterion met)": "Y"},
                              {"Entity/Component": "Group payroll", "Account": "Payroll", "Significant risk (Y/N + criterion met)": "N"},
                              {"Entity/Component": "Sub A", "Account": "Revenue", "Significant risk (Y/N + criterion met)": "Y"},
                              {"Entity/Component": "Sub A typo", "Account": "Goodwill", "Significant risk (Y/N + criterion met)": "Y"}],
            "group_rollup": [{"Component": "Group", "Match": ["Group", "Group payroll"]}, {"Component": "Sub A"}]}
    out = tmp_path / "m.xlsx"
    build_matrix(data, str(out))
    ws = openpyxl.load_workbook(out)["Group Roll-up"]
    assert '"Group payroll"' in ws["D2"].value
    if soffice() is None:
        return                      # formula text checked; values need LibreOffice
    assert recalc(out) == []
    vals = {r[0]: r for r in openpyxl.load_workbook(out, data_only=True)["Group Roll-up"].iter_rows(values_only=True) if r[0]}
    assert vals["Group"][3] == 2 and vals["Group"][4] == 1 and vals["Sub A"][3] == 1
    assert vals["Risks not assigned to any component (should be 0)"][3] == 1     # 'Sub A typo' is caught


def test_memo_table_widths_are_applied(tmp_path):
    memo = {"meta": {}, "sections": [{"title": "T", "tables": [{"headers": ["Ref", "Risk", "Why"], "rows": [["R1", "x", "y"]],
                                                               "widths": [1, 3, 6]}]}]}
    out = tmp_path / "w.docx"
    build_memo(memo, str(out))
    t = [t for t in docx.Document(out).tables if t.rows[0].cells[0].text == "Ref"][0]
    w = [c.width for c in t.rows[1].cells]
    assert w[0] < w[1] < w[2]
