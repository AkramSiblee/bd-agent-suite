"""One jurisdiction per engagement: the risk-assessment workbook is checked against
Engagement_Settings.xlsx, and a disagreement becomes a team decision, never a silent pick."""
from pathlib import Path

import openpyxl
import yaml

from audit_suite.audit_prep.engagement_settings import write_settings_workbook
from audit_suite.core.jurisdiction import _first, AUDITING, COUNTRIES, check
from audit_suite.core.manifest import write_template, load_manifest
from audit_suite.core.paths import input_dir
from audit_suite.core.registry import REGISTRY
from audit_suite.risk_memo.build_input_template import build

FIXTURE = Path(__file__).parents[1] / "audit_prep" / "fixtures" / "engagement_config.yaml"


def _engagement(tmp_path, *, country="CA", framework="Local-GAAP", local="CAS", client="Acme Holdings Inc.",
                risk_juris="Canada - CAS 315", risk_framework="ASPE", settings=True):
    home = tmp_path / "eng"
    raw = yaml.safe_load(FIXTURE.read_text(encoding="utf-8"))
    raw.update(jurisdiction_country=country, accounting_framework=framework, standards_framework="ISA-National-Variant",
               local_standards_variant=local, client_name=client)
    if settings:
        write_settings_workbook(raw, input_dir("audit_prep", home) / "Engagement_Settings.xlsx")
    book = build(input_dir("risk_memo", home) / "Acme_Risk_Assessment_Input_Package.xlsx")
    wb = openpyxl.load_workbook(book)
    ws = wb["Engagement Info"]
    values = {"Client legal name": client, "Group auditor jurisdiction": risk_juris, "Reporting framework": risk_framework}
    for row in ws.iter_rows(min_row=2):
        if row[0].value in values:
            row[1].value = values[row[0].value]
    wb.save(book)
    return home


def test_matching_jurisdiction_passes(tmp_path):
    res = check(_engagement(tmp_path))
    assert res["status"] == "match" and not res["differences"]
    assert any("ASPE" in n for n in res["notes"])          # local framework named, to confirm


def test_different_country_and_framework_are_reported(tmp_path):
    res = check(_engagement(tmp_path, country="GB", framework="IFRS"))
    assert res["status"] == "mismatch"
    assert any(d.startswith("Country") for d in res["differences"])
    assert any(d.startswith("Reporting framework") for d in res["differences"])


def test_no_settings_is_reported_not_guessed(tmp_path):
    res = check(_engagement(tmp_path, settings=False))
    assert res["status"] == "settings_missing" and res["notes"]


def test_names_match_whole_words_only():
    assert _first("Cascade Diversified - ISA 315", AUDITING) == "ISA"      # 'cas' is not found in 'Cascade'
    assert _first("Canada - CAS 315", AUDITING) == "CAS"
    assert _first("United States", COUNTRIES) == "US"


def test_a_mismatch_stops_the_risk_module_for_a_team_decision(tmp_path):
    home = _engagement(tmp_path, country="GB", framework="IFRS")
    write_template(home, "Acme")
    m = load_manifest(home)
    plan = REGISTRY["risk_memo"].plan(home, dict(m.modules["risk_memo"]), m)
    assert plan.next_action["kind"] == "decision"
    assert "Jurisdiction differs" in plan.awaiting
    assert plan.steps and "audit_suite.core.jurisdiction" in plan.steps[0].argv


def test_a_match_goes_straight_to_drafting(tmp_path):
    home = _engagement(tmp_path)
    write_template(home, "Acme")
    m = load_manifest(home)
    plan = REGISTRY["risk_memo"].plan(home, dict(m.modules["risk_memo"]), m)
    assert plan.next_action["name"] == "/generate-risk-memo"
