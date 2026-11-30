"""The blank Fraud Brainstorming input workbook (templates/02_Fraud_Brainstorming/) must be read by
the real ingestion exactly as the sample package is: a filled-in copy ingests every field, an
empty copy ingests to nothing without error, and the shipped file matches its build script."""
import openpyxl
from docx import Document

from audit_suite.core.paths import input_dir
from audit_suite.fraud_risk.build_input_template import DEFAULT_OUT, METADATA, build
from audit_suite.fraud_risk.ingestion import ingest


def _fill(path):
    wb = openpyxl.load_workbook(path)
    md = wb["Engagement Metadata"]
    values = {"client_name": "Acme Holdings Inc.", "primary_framework": "ISA", "industry": "Distribution",
              "fiscal_year_end": "December 31, 2026", "complexity_tier": "group", "public_interest_entity": "FALSE",
              "engagement_year": "first-year", "cyber_exposure_flag": "TRUE", "going_concern_indicator": "FALSE",
              "prior_year_findings": "None"}
    for row in md.iter_rows(min_row=4):
        if row[1].value in values:
            row[2].value = values[row[1].value]
    team = wb["Team & Components"]
    team["A6"], team["B6"] = "A. Partner", "Engagement Partner"
    team["A7"], team["B7"] = "B. Manager", "Manager"
    team["A23"], team["B23"], team["C23"], team["D23"] = "Acme Sub Ltd", "other-firm - audited by X LLP", "~40% of revenue", "Significant"
    log = wb["Session Log"]
    for col, v in zip("ABCDEF", ["S1", "planning", None, "2026-11-03", "A. Partner (Partner), B. Manager (Manager)", "Acme_Planning.docx"]):
        log[f"{col}6"] = v
    for col, v in zip("ABCDEF", ["Acme Sub Ltd", "other-firm", "2026-12-01", "Received", "Acme_Sub.docx", "pending"]):
        log[f"{col}23"] = v
    inc = wb["Known-Suspected Fraud Log"]
    for col, v in zip("ABCDE", ["INC-01", "Duplicate vendor payment", "2026-10-02", "management", "resolved"]):
        inc[f"{col}6"] = v
    hot = wb["Whistleblower Hotline Log"]
    for col, v in zip("ABC", ["2026-09-15", "Expense claims concern", "Investigated, unfounded"]):
        hot[f"{col}6"] = v
    wb["Prior-Year Memo Excerpt"]["A4"] = '"The team discussed manual journal entries at year end."'
    wb.save(path)


def _docx(path, text):
    d = Document()
    d.add_paragraph(text)
    d.save(path)


def test_a_filled_template_ingests_every_field(tmp_path):
    inp = tmp_path / "input"
    _fill(build(inp / "Acme_FraudBrainstorming_InputPackage.xlsx"))
    _docx(inp / "Acme_Planning.docx", "Planning discussion: management override and revenue recognition were discussed.")
    _docx(inp / "Acme_Sub.docx", "Component fraud discussion summary.")
    pkg = ingest(str(inp), str(tmp_path / "ingested.json"))
    md = pkg.metadata
    assert (md.client_name, md.primary_framework, md.complexity_tier, md.engagement_year) == \
           ("Acme Holdings Inc.", "ISA", "group", "first-year")
    assert md.cyber_exposure_flag is True and md.public_interest_entity is False
    assert [m.name for m in md.team_members] == ["A. Partner", "B. Manager"]
    assert md.components[0].relationship == "other-firm"
    s = pkg.sessions[0]
    assert (s.session_id, s.session_type, s.discussion_date) == ("S1", "planning", "2026-11-03")
    assert "management override" in s.raw_notes and len(s.attendees) == 2
    ci = pkg.component_inputs[0]
    assert ci.received and ci.adequacy_review_status == "pending"
    assert pkg.incidents[0].source == "management" and pkg.hotline_entries[0].disposition.startswith("Investigated")
    assert pkg.prior_year_excerpts[0].topic_id == "D1"


def test_an_empty_template_ingests_to_nothing_without_error(tmp_path):
    inp = tmp_path / "input"
    build(inp / "Blank_FraudBrainstorming_InputPackage.xlsx")
    pkg = ingest(str(inp), str(tmp_path / "ingested.json"))
    assert pkg.sessions == [] and pkg.incidents == [] and pkg.metadata.team_members == []
    assert pkg.metadata.client_name == "" and pkg.prior_year_excerpts == []


def test_template_keeps_every_tab_and_header_the_sample_uses(tmp_path):
    ours = openpyxl.load_workbook(build(tmp_path / "t.xlsx"))
    sample = openpyxl.load_workbook(next(input_dir("fraud_risk").glob("*.xlsx")))
    assert set(sample.sheetnames) <= set(ours.sheetnames)
    keys = {row[1].value for row in ours["Engagement Metadata"].iter_rows(min_row=4)}
    assert {k for _, k, *_ in METADATA} <= keys


def test_shipped_template_is_the_one_the_script_builds(tmp_path):
    fresh = openpyxl.load_workbook(build(tmp_path / "t.xlsx"))
    shipped = openpyxl.load_workbook(DEFAULT_OUT)
    assert fresh.sheetnames == shipped.sheetnames
    for name in fresh.sheetnames:
        assert [[c.value for c in r] for r in fresh[name].iter_rows()] == \
               [[c.value for c in r] for r in shipped[name].iter_rows()], name
