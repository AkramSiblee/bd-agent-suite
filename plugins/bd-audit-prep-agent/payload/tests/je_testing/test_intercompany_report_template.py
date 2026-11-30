"""Additions of 2026-11-05: the routine-intercompany exemption on R03/R06 (answer-key traps SEED_IC_ENT01/02), the
answer-key scorer's 'will still show up via R07' rows, no sample entity in the product defaults, the Word summary
report and the blank input template."""
import json

import docx
import openpyxl
import pandas as pd
import yaml

from audit_suite.core.paths import PACKAGE_DIR
from audit_suite.je_testing.rules import r03_round_dollar, r06_account_pair

COA = pd.DataFrame([{"Account_Code": "1150", "Account_Name": "Intercompany Receivable"},
                    {"Account_Code": "1000", "Account_Name": "Cash - Operating"},
                    {"Account_Code": "6100", "Account_Name": "Consulting"}])


def _row(je, dr, cr, amount):
    return {"je_id": je, "entity_id": "ENT-01", "primary_debit_account": dr, "primary_credit_account": cr,
            "amount": amount}


def _ctx(config, coa=COA):
    return {"config": config, "reference_tables": {"chart_of_accounts_sheet": coa}}


def test_intercompany_funding_leg_is_not_round_or_novel(base_config):
    df = pd.DataFrame([_row("IC-1", "1150", "1000", 52000.0), _row("X-1", "6100", "1000", 52000.0)])
    r03 = {f["je_id"] for f in r03_round_dollar.evaluate(df, _ctx(base_config))}
    r06 = {f["je_id"] for f in r06_account_pair.evaluate(df, _ctx(base_config))}
    assert "IC-1" not in r03 and "IC-1" not in r06
    assert "X-1" in r03 and "X-1" in r06                       # an ordinary round, novel pair still fires


def test_exemption_can_be_switched_off(base_config):
    cfg = {**base_config, "routine_intercompany_exempt_rules": []}
    df = pd.DataFrame([_row("IC-1", "1150", "1000", 52000.0)])
    assert r03_round_dollar.evaluate(df, _ctx(cfg)) and r06_account_pair.evaluate(df, _ctx(cfg))


def test_no_sample_entity_in_product_defaults():
    cfg = yaml.safe_load((PACKAGE_DIR / "je_testing" / "default_config.yaml").read_text(encoding="utf-8"))
    assert cfg["known_sod_limitation_entities"] == []


def test_summary_report_has_summary_detail_and_basis(tmp_path):
    from audit_suite.je_testing.generate_docx_summary import build_report
    payload = {"population_summary": {"population_size": 3, "population_value": 100.0, "count_flagged": 1,
                                      "count_reviewed": 1, "exception_rate_pct": 33.3, "high_severity_count": 1,
                                      "medium_severity_count": 0, "low_severity_count": 0, "run_timestamp": "2026-11-05T10:00:00",
                                      "dominant_patterns": ["PAIR-6100-1000: 2 entries -- same account pair, repeated"]},
               "flagged_entries": [{"JE_ID": "JE-9", "Date": "2026-01-01", "Entity": "E1", "Preparer": "a", "Approver": "a",
                                    "Debit_Account": "6100", "Credit_Account": "1000", "Amount": 50000.0, "Currency": "USD",
                                    "Description": "x", "Risk_Score": 9, "Severity_Band": "High", "Selected_For_Review": True,
                                    "Rules_Triggered": "R03, R07", "Narrative_Explanation": "", "Recommended_Next_Step": ""}],
               "validation_issues": [{"error_code": "RULE_NOT_PERFORMED", "je_id": None,
                                      "message": "R13 (related-party/intercompany) NOT PERFORMED: no list configured."}]}
    out = tmp_path / "r.docx"
    build_report(payload, str(out))
    d = docx.Document(out)
    text = "\n".join([p.text for p in d.paragraphs] + [c.text for t in d.tables for r in t.rows for c in r.cells])
    for h in ("Results by Rule", "Recurring Patterns", "Tests Not Performed or Limited",
              "Next Steps for the Engagement Team", "Basis", "Review"):
        assert h in text, h
    assert "Knowledge register reviewed" in text and "**" not in text and "2026-11-05 10:00" in text


def test_blank_template_has_every_tab_and_no_client_data(tmp_path):
    from audit_suite.core.paths import REPO_ROOT
    from audit_suite.je_testing.build_input_template import build
    sample = REPO_ROOT / "sample_engagement" / "Input" / "07_JE_Testing" / "JE_Testing_Agent_Validation_File.xlsx"
    wb = openpyxl.load_workbook(build(tmp_path / "t.xlsx", sample=sample))
    assert wb.sheetnames[:2] == ["How_To_Use", "GL_Journal_Entries"]
    assert {"Entity_Structure", "Chart_of_Accounts", "Approval_Limits", "Preparer_Roster"} <= set(wb.sheetnames)
    gl = wb["GL_Journal_Entries"]
    assert gl.max_row >= 2 and all(c.value is None for c in gl[2])
    text = " ".join(str(c.value) for ws in wb.worksheets for row in ws.iter_rows() for c in row if c.value)
    assert "Meridian" not in text and "MER-2026" not in text and "bianchi" not in text
