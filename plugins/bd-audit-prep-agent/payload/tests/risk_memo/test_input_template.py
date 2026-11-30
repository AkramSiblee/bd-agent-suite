"""The blank Risk Assessment Input Package sent to clients (templates/01_Risk_Assessment/).
It must keep the layout the risk-assessment skill reads (the sample engagement's package),
cover all eight ISA 315 areas, and stay in step with the script that builds it."""
import openpyxl

from audit_suite.core.paths import input_dir
from audit_suite.risk_memo.build_input_template import DEFAULT_OUT, QUESTIONNAIRE, build

SAMPLE = next(input_dir("risk_memo").glob("*Risk_Assessment_Input_Package.xlsx"))


def _headers(ws, row=1):
    return [c.value for c in ws[row] if c.value is not None]


def test_template_has_every_tab_of_the_sample_package_plus_the_checklist(tmp_path):
    wb = openpyxl.load_workbook(build(tmp_path / "t.xlsx"))
    sample = openpyxl.load_workbook(SAMPLE)
    assert wb.sheetnames == sample.sheetnames + ["Documents Checklist"]


def test_table_columns_match_what_the_skill_reads(tmp_path):
    wb = openpyxl.load_workbook(build(tmp_path / "t.xlsx"))
    sample = openpyxl.load_workbook(SAMPLE)
    for tab in ("Group Structure & Components", "IT Environment Profile", "Industry-Sector Data"):
        ours, theirs = _headers(wb[tab]), _headers(sample[tab])
        assert len(ours) >= len(theirs), tab
        for a, b in zip(ours, theirs):
            # same meaning; the template only generalises the currency / source wording
            first = lambda h: "".join(ch for ch in h.split(" (")[0].split()[0] if not ch.isdigit())  # FY2025 -> FY
            assert first(a) == first(b), (tab, a, b)
    assert _headers(wb["Engagement Info"])[:2] == _headers(sample["Engagement Info"])
    fields = [ws_row[0].value for ws_row in wb["Engagement Info"].iter_rows(min_row=2)]
    sample_fields = [r[0].value for r in sample["Engagement Info"].iter_rows(min_row=2)]
    assert fields == sample_fields


def test_questionnaire_covers_the_eight_isa_315_areas(tmp_path):
    ws = openpyxl.load_workbook(build(tmp_path / "t.xlsx"))["Current-Yr Risk Questionnaire"]
    titles = [r[0].value for r in ws.iter_rows() if isinstance(r[0].value, str) and r[0].value[:3] in {f"{n}. " for n in range(1, 9)}]
    assert titles == [t for t, _ in QUESTIONNAIRE]
    for word in ("Entity", "Objectives", "Performance", "Internal Control", "IT", "Related Parties", "Fraud", "Going Concern"):
        assert any(word in t for t in titles), word
    assert all(len(qs) >= 4 for _, qs in QUESTIONNAIRE)


def test_mandatory_discussion_minutes_are_on_the_checklist(tmp_path):
    ws = openpyxl.load_workbook(build(tmp_path / "t.xlsx"))["Documents Checklist"]
    rows = {r[0].value: r[2].value for r in ws.iter_rows(min_row=2) if r[0].value}
    assert rows["Engagement team discussion minutes"] == "Required"


def test_shipped_template_is_the_one_the_script_builds(tmp_path):
    fresh = openpyxl.load_workbook(build(tmp_path / "t.xlsx"))
    shipped = openpyxl.load_workbook(DEFAULT_OUT)
    for name in fresh.sheetnames:
        a = [[c.value for c in row] for row in fresh[name].iter_rows()]
        b = [[c.value for c in row] for row in shipped[name].iter_rows()]
        assert a == b, f"{name}: rebuild with python -m audit_suite.risk_memo.build_input_template"
