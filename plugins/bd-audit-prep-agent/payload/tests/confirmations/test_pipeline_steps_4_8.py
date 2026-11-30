"""
Tests for Steps 4-8 (tracking, chase, reconciliation, exception schedule,
workpaper) against the sample engagement and the sample Response Log.

The fixture runs the pipeline once: requests dispatched (dry run) on
2025-12-17, status as of 2026-01-23 — 27 business days later, which puts
bank/AR requests at the 2nd reminder and legal at the 1st.
"""

from __future__ import annotations

from datetime import date

import openpyxl
import pandas as pd
import pytest

from audit_suite.confirmations import chase, config, dispatch, exception_schedule, reconciliation, rules, tracking
from audit_suite.confirmations.intake import ValidationIssue, load_all
from audit_suite.confirmations.templates import draft_all
from audit_suite.confirmations.workpaper import build_workpaper

DISPATCH_DATE = date(2025, 12, 17)
AS_OF = date(2026, 1, 23)


@pytest.fixture(scope="module")
def pipeline():
    intake_result = load_all()
    drafting = draft_all(intake_result)
    dispatched = dispatch.dispatch_all(drafting, intake_result.engagement, drive_folder_id="x", sender="x",
                                       dispatch_date=DISPATCH_DATE, dry_run=True)
    tracked = tracking.build_tracker(intake_result, drafting, dispatched, as_of=AS_OF)
    tracking.apply_econfirmation_export(tracked, intake_result.econfirm)
    tracking.apply_response_log(tracked, tracking.load_response_log(config.SAMPLE_RESPONSE_LOG))
    chased = chase.run_chase(tracked, intake_result.engagement, as_of=AS_OF, drive_folder_id="x", sender="x", dry_run=True)
    recon = reconciliation.reconcile_all(intake_result, tracked)
    tracking.finalize_statuses(tracked, recon.results, as_of=AS_OF)
    exceptions = exception_schedule.consolidate(intake_result.issues, tracked.issues, chased.issues, recon.issues,
                                                intake_result=intake_result)
    return dict(intake=intake_result, drafting=drafting, dispatch=dispatched, tracking=tracked, chase=chased,
                recon=recon, exceptions=exceptions)


def _row(pipeline, reference, currency=None):
    rows = [r for r in pipeline["tracking"].rows if r.record_reference == reference and r.confirmation_type != "legal-bring-down"]
    if currency:
        rows = [r for r in rows if r.currency == currency]
    assert len(rows) == 1, f"{reference}: {len(rows)} rows"
    return rows[0]


# ---------------------------------------------------------------------------
# Step 4 — tracking
# ---------------------------------------------------------------------------


def test_every_population_record_is_on_the_tracker(pipeline):
    r = pipeline["intake"]
    bring_downs = sum(1 for d in pipeline["drafting"].drafted if d.confirmation_type == "legal-bring-down")
    expected = len(r.bank) + len(r.ar) + len(r.legal) + 2 * len(r.intercompany) + bring_downs
    assert len(pipeline["tracking"].rows) == expected


def test_spoofed_sender_domain_is_tier0_and_held_in_suspense(pipeline):
    row = _row(pipeline, "Continental Trust Bank / MM-30215")
    assert row.status == tracking.SUSPENSE
    assert row.confirmed_balance is None, "a held response's balance must never be relied on"
    tier0 = [i for i in pipeline["tracking"].issues if i.tier == rules.TIER_0_ESCALATE]
    assert any("ctbank-verify.com" in i.description for i in tier0)


def test_unmatched_response_goes_to_suspense_not_force_matched(pipeline):
    assert any(s["Reference"] == "Pinnacle Commerce Bank / 55-0192" for s in pipeline["tracking"].suspense)


def test_currency_disambiguates_same_named_customer(pipeline):
    assert _row(pipeline, "Thames Retail Group", "GBP").status == tracking.RECEIVED_CLEAN
    assert _row(pipeline, "Thames Retail Group", "EUR").status == tracking.OUTSTANDING


def test_negative_disagreement_and_no_reply_statuses(pipeline):
    assert _row(pipeline, "Redwood Fabrication Group").status == tracking.NEGATIVE_DISAGREEMENT
    assert _row(pipeline, "Desert Ridge Equipment LLC").status == tracking.NEGATIVE_NO_REPLY
    assert not any(r.is_negative and r.status == tracking.OUTSTANDING for r in pipeline["tracking"].rows)


def test_legal_response_classification(pipeline):
    assert _row(pipeline, "Whitmore Grayson LLP / Breach of contract claim - former regional distributor termination dispute").status == tracking.RECEIVED_CLEAN
    limited = _row(pipeline, "Hargrove & Whitfield LLP / Product liability claim - forklift attachment failure, plaintiff injury (Case No. 24-CV-3391)")
    assert limited.status == tracking.RECEIVED_EXCEPTION


def test_econfirmation_codes_are_mapped_never_shown_raw(pipeline):
    statuses = {r.status for r in pipeline["tracking"].rows}
    assert not {"RESP-RECV", "PEND-BANK"} & statuses
    pending = _row(pipeline, "HSBC UK / GB77-HBUK-4012-5555-0099-02")
    assert pending.platform_managed and pending.status == tracking.OUTSTANDING


def test_intercompany_requests_without_recipient_are_tier1(pipeline):
    ic_issues = [i for i in pipeline["tracking"].issues if i.sheet == config.SHEET_INTERCOMPANY and i.tier == rules.TIER_1_STRUCTURAL]
    assert len(ic_issues) == 6


def test_response_to_unsent_request_is_tier0():
    row = tracking.TrackerRow(record_reference="Bank X / 1", confirmation_type="bank", status=tracking.NOT_SENT)
    outcome = tracking.ingest_response({"Record Reference": "Bank X / 1", "Response Received Date": "2026-01-05",
                                        "Response Channel": "Email", "Sender Email": "a@bankx.com"}, [row])
    assert outcome.issues[0].tier == rules.TIER_0_ESCALATE
    assert row.status == tracking.SUSPENSE


# ---------------------------------------------------------------------------
# Step 5 — chase
# ---------------------------------------------------------------------------


def test_negative_confirmations_never_chased(pipeline):
    negative_refs = {r.record_reference for r in pipeline["tracking"].rows if r.is_negative}
    assert not negative_refs & {e.record_reference for e in pipeline["chase"].log}
    assert all(r.days_outstanding is None for r in pipeline["tracking"].rows if r.is_negative)


def test_chase_tiers_follow_engagement_cadence(pipeline):
    assert chase.business_days_between(DISPATCH_DATE, AS_OF) == 27
    tiers = {e.record_reference: e.tier for e in pipeline["chase"].log}
    assert "Harborview Industrial Parts LLC" not in tiers  # responded — not chased
    assert tiers["First National Bank / 004-91177"] == "second"
    assert tiers["Delgado Cruz LLP / Unasserted potential claim - whistleblower complaint re: safety reporting, may escalate to OSHA"] == "first"


def test_platform_managed_request_gets_no_email(pipeline):
    entry = next(e for e in pipeline["chase"].log if e.record_reference == "HSBC UK / GB77-HBUK-4012-5555-0099-02")
    assert entry.gmail_draft_id is None and "platform" in entry.note


def test_bring_down_not_chased_before_cutoff(pipeline):
    assert all(r.chase_stage == "" for r in pipeline["tracking"].rows if r.confirmation_type == "legal-bring-down")


def test_parse_cadence_reads_engagement_text():
    cadence, assumptions = chase.parse_cadence({
        "Chase Cadence — Bank/AR (business days)": "1st: 7 / 2nd: 14 / Escalate: 21",
        "Chase Cadence — Legal (business days)": "1st: 30 / Escalate: 45",
    })
    assert (cadence.bank_ar_first, cadence.bank_ar_second, cadence.bank_ar_escalate) == (7, 14, 21)
    assert (cadence.legal_first, cadence.legal_escalate) == (30, 45)
    assert assumptions == []


# ---------------------------------------------------------------------------
# Step 7 — reconciliation
# ---------------------------------------------------------------------------


def _recon(pipeline, reference):
    return next(r for r in pipeline["recon"].results if r.record_reference == reference)


def test_parse_tolerance():
    assert reconciliation.parse_tolerance("$500 or 0.5%, whichever is greater", 1, 1) == (500.0, 0.005, "greater", False)
    assert reconciliation.parse_tolerance("", 250, 0.01)[3] is True


def test_confirmed_variance_beyond_tolerance(pipeline):
    r = _recon(pipeline, "Continental Trust Bank / TL-55290")
    assert r.confirmed_variance == pytest.approx(18500)
    assert r.tolerance_amount == pytest.approx(12250)  # 0.5% of 2,450,000 > $500
    assert r.within_tolerance is False
    assert _row(pipeline, "Continental Trust Bank / TL-55290").status == tracking.RECEIVED_EXCEPTION


def test_request_vs_gl_tie_out_flags_planted_variances(pipeline):
    assert _recon(pipeline, "Continental Trust Bank / MM-30215").population_variance == pytest.approx(3800)
    assert _recon(pipeline, "Harborview Industrial Parts LLC").population_variance == pytest.approx(2550)
    descriptions = [i.description for i in pipeline["recon"].issues if i.reference == "Harborview Industrial Parts LLC"]
    assert any("confirmation request" in d for d in descriptions)


def test_bank_rollforward_uses_both_gl_columns(pipeline):
    r = _recon(pipeline, "Barclays Bank UK / GB29-NWBK-6016-1331-9268-19")
    assert r.rollforward_required and r.rollforward_movement == pytest.approx(355100 - 340200)
    assert r.rate_period_end == pytest.approx(1.27)


def test_missing_fx_rate_is_tier1_not_assumed(pipeline):
    intake_result = pipeline["intake"]
    stripped = type(intake_result)(**{**intake_result.__dict__, "fx_rates": pd.DataFrame(), "issues": []})
    batch = reconciliation.reconcile_all(stripped, pipeline["tracking"])
    gbp = next(r for r in batch.results if r.currency == "GBP")
    assert gbp.translated_variance is None
    assert any(i.tier == rules.TIER_1_STRUCTURAL and "No FX rate" in i.description for i in batch.issues)


def test_intercompany_matching(pipeline):
    by_ref = {ic.record_reference: ic for ic in pipeline["recon"].intercompany}
    loan = by_ref["Meridian Supply Co. / Meridian Supply Canada Inc."]
    fee = by_ref["Meridian Supply Co. / Meridian Supply UK Ltd."]
    shipment = by_ref["Meridian Supply Canada Inc. / Meridian Supply UK Ltd."]
    assert loan.variance == pytest.approx(1800) and loan.within_tolerance is False
    assert fee.variance == pytest.approx(142000 - 108500 * 1.27) and fee.within_tolerance is False
    assert shipment.within_tolerance is True
    assert "proposed" in loan.likely_cause


# ---------------------------------------------------------------------------
# Step 6 — exception schedule
# ---------------------------------------------------------------------------


def test_exceptions_sorted_tier0_first_with_standards(pipeline):
    ex = pipeline["exceptions"]
    assert ex[0].tier == rules.TIER_0_ESCALATE
    assert all(e.standard_reference for e in ex)
    uk_legal = next(e for e in ex if e.reference.startswith("Ashcombe Legal Partners / Employment"))
    assert uk_legal.standard_reference == "ISA (UK) 501"


def test_conclusion_wording_is_rejected():
    bad = ValidationIssue(tier=rules.TIER_2_GRADUATED, sheet="x", reference="y", description="This is a misstatement")
    with pytest.raises(ValueError):
        exception_schedule.consolidate([bad])


def test_no_conclusion_words_anywhere(pipeline):
    for e in pipeline["exceptions"]:
        assert not exception_schedule._CONCLUSION_WORDS.search(e.description)


# ---------------------------------------------------------------------------
# Step 8 — workpaper
# ---------------------------------------------------------------------------


def test_workpaper_tabs_formulas_and_fx_comments(pipeline, tmp_path):
    p = pipeline
    path = build_workpaper(p["intake"], p["tracking"], p["exceptions"], p["recon"], tmp_path / "wp.xlsx",
                           chase_batch=p["chase"], assumptions=[("test assumption", "", "all")], as_of=AS_OF, recalc=False)
    wb = openpyxl.load_workbook(path)
    assert wb.sheetnames == ["Cover", "Bank Tracker", "AR Tracker", "Legal Tracker", "Intercompany Matching",
                             "Exception Schedule", "Reconciliation Detail", "Unconfirmed-Alt Procedures", "Chase Log", "Changelog"]
    recon_ws = wb["Reconciliation Detail"]
    assert str(recon_ws["J4"].value).startswith("=")  # variance tested is a formula
    foreign_rows = [r for r in range(4, recon_ws.max_row + 1) if recon_ws.cell(r, 4).value in ("GBP", "CAD", "EUR")]
    assert foreign_rows and all(recon_ws.cell(r, 22).comment is not None for r in foreign_rows)
    assert str(wb["Intercompany Matching"]["K4"].value).startswith("=")
    ar_statuses = [c.value for c in wb["AR Tracker"]["G"] if c.value]
    assert "Outstanding" in ar_statuses and tracking.NEGATIVE_NO_REPLY in ar_statuses
    # Negative rows carry no chase columns.
    for row in wb["AR Tracker"].iter_rows(min_row=4):
        if row[6].value == tracking.NEGATIVE_NO_REPLY:
            assert row[9].value is None and row[10].value is None
