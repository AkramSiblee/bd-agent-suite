"""Word findings report for external confirmations: summary first, then the detail, next to the workpaper.

Output/04_Confirmations/Confirmation_Findings_Report.docx is written on every run from the same objects the workpaper
is built from (intake, tracker, exception schedule, reconciliation, chase log). Nothing is recomputed here, and every
exception keeps its schedule wording: a variance requiring investigation, never a conclusion.
"""
from __future__ import annotations

from collections import Counter
from datetime import date
from pathlib import Path

from audit_suite.core.report_docx import Report, register_basis

from . import rules
from . import tracking as trk
from .exception_schedule import PRIOR_YEAR_PREFIX

REPORT_NAME = "Confirmation_Findings_Report.docx"

TYPES = [("Bank", lambda x: x.confirmation_type == "bank"),
         ("AR - positive", lambda x: x.confirmation_type == "ar" and not x.is_negative),
         ("AR - negative", lambda x: x.confirmation_type == "ar" and x.is_negative),
         ("Legal", lambda x: x.confirmation_type == "legal"),
         ("Legal - bring-down", lambda x: x.confirmation_type == "legal-bring-down"),
         ("Intercompany", lambda x: x.confirmation_type == "intercompany")]
RECEIVED = {trk.RECEIVED_CLEAN, trk.RECEIVED_EXCEPTION, trk.NEGATIVE_DISAGREEMENT, trk.RECEIVED_PENDING}


def _tier_label(tier: str) -> str:
    return tier.split(" — ")[0] if " — " in tier else tier


def build_report(intake_result, tracking, exceptions, recon, chase_batch, drafting_batch, out_path: Path, *,
                 as_of: date, dispatch_date: date) -> Path:
    eng = intake_result.engagement
    rows = tracking.rows
    tiers = Counter(_tier_label(e.tier) for e in exceptions)
    reg_date, reg_next, reg_status = register_basis("ISA 505")

    rep = Report("External Confirmations — Findings Report",
                 f"{eng.get('Client Name', '')} · {eng.get('Engagement Code', '')} · period end "
                 f"{eng.get('Period-End Date', '')} · status at {as_of.isoformat()}",
                 "DRAFT for engagement-team review. Every exception below is a variance or open point requiring "
                 "investigation — not a conclusion. No request has been sent by the product; letters are drafts.")

    # ---- 1. summary
    rep.heading("1. Summary")
    sent = [x for x in rows if x.status != trk.NOT_SENT]
    received = [x for x in rows if x.status in RECEIVED]
    rep.para(
        f"{len(rows)} confirmation requests are on the tracker: {len(sent)} drafted for sending (treated as sent on "
        f"{dispatch_date.isoformat()}) and {sum(x.status == trk.NOT_SENT for x in rows)} blocked until an input is "
        f"fixed. {len(received)} replies have been logged, {sum(x.status == trk.RECEIVED_CLEAN for x in rows)} of them "
        f"agreeing with the GL within tolerance. The exception schedule holds {len(exceptions)} items: "
        f"{tiers.get('Tier 0', 0)} for immediate escalation (Tier 0), {tiers.get('Tier 1', 0)} structural (Tier 1) "
        f"and {tiers.get('Tier 2', 0)} graduated (Tier 2).")
    table = []
    for label, pred in TYPES:
        sub = [x for x in rows if pred(x)]
        if not sub:
            continue
        s = sum(x.status != trk.NOT_SENT for x in sub)
        resp = sum(x.status in RECEIVED for x in sub)
        table.append((label, len(sub), sum(x.status == trk.NOT_SENT for x in sub), s, resp,
                      sum(x.status == trk.RECEIVED_CLEAN for x in sub),
                      sum(x.status in (trk.RECEIVED_EXCEPTION, trk.NEGATIVE_DISAGREEMENT) for x in sub),
                      sum(x.status == trk.SUSPENSE for x in sub),
                      "n/a" if label == "AR - negative" else (f"{resp / s:.0%}" if s else "-")))
    rep.table(["Type", "Requests", "Blocked", "Sent", "Replies", "Clean", "Exception", "Suspense", "Response rate"],
              table, [3.2, 1.6, 1.5, 1.4, 1.5, 1.4, 1.8, 1.7, 2.4])

    rep.heading("Key messages", 2)
    for e in [e for e in exceptions if e.tier == rules.TIER_0_ESCALATE]:
        rep.bullet(f" {e.reference}: {e.description}", bold_prefix="Escalate now —")
    for e in [e for e in exceptions if e.description.startswith(PRIOR_YEAR_PREFIX + " (still open")]:
        rep.bullet(f" {e.reference}: {e.description}", bold_prefix="Recurring from prior year —")
    beyond = [r for r in recon.results if r.within_tolerance is False]
    if beyond:
        rep.bullet(f" {len(beyond)} bank/AR item(s) differ from the GL beyond tolerance (section 4).",
                   bold_prefix="Balances:")
    ic = [i for i in recon.intercompany if i.within_tolerance is False]
    if ic:
        rep.bullet(f" {len(ic)} intercompany pair(s) do not agree within tolerance (section 4).", bold_prefix="Intercompany:")
    if drafting_batch.blocked:
        rep.bullet(f" {len(drafting_batch.blocked)} request(s) could not be drafted (section 5).", bold_prefix="Not drafted:")

    # ---- 2. Tier 0 / 1 in full
    rep.heading("2. Items requiring escalation or input (Tier 0 and Tier 1)")
    urgent = [e for e in exceptions if e.tier in (rules.TIER_0_ESCALATE, rules.TIER_1_STRUCTURAL)]
    rep.table(["Tier", "Reference", "Entity", "What was found", "Standard"],
              [(_tier_label(e.tier), e.reference, e.entity, e.description, e.standard_reference) for e in urgent]
              or [("-", "None", "", "", "")], [1.4, 3.6, 2.6, 7.4, 2.0])

    # ---- 3. Tier 2
    rep.heading("3. Graduated items for review (Tier 2)")
    rep.table(["Reference", "Entity", "What was found", "Standard"],
              [(e.reference, e.entity, e.description, e.standard_reference)
               for e in exceptions if e.tier == rules.TIER_2_GRADUATED] or [("None", "", "", "")],
              [3.8, 2.8, 8.4, 2.0])

    # ---- 4. reconciliation
    rep.heading("4. Differences from the GL")
    rep.para("Local currency first, at the confirmation date. 'Request' means the amount in the letter differed from "
             "the GL; 'Reply' means the confirmed balance did.", size=9)
    recon_rows = []
    for r in beyond:
        basis = "Reply" if r.confirmed_variance is not None and abs(r.confirmed_variance) > (r.tolerance_amount or 0) else "Request"
        recon_rows.append((r.record_reference, r.currency, f"{r.gl_confirmation_date:,.2f}" if r.gl_confirmation_date is not None else "-",
                           f"{(r.confirmed_balance if basis == 'Reply' else r.population_balance) or 0:,.2f}",
                           f"{r.local_currency_variance:,.2f}" if r.local_currency_variance is not None else "-",
                           f"{r.tolerance_amount:,.2f}" if r.tolerance_amount is not None else "-", basis))
    for i in ic:
        recon_rows.append((i.record_reference, eng.get("Group Reporting Currency", ""), "-", "-",
                           f"{i.variance:,.2f}" if i.variance is not None else "-", "-", "Intercompany"))
    rep.table(["Item", "Ccy", "GL", "Request / reply", "Difference", "Tolerance", "Basis"],
              recon_rows or [("None beyond tolerance", "", "", "", "", "", "")], [4.6, 1.2, 2.4, 2.6, 2.4, 2.2, 1.8])

    # ---- 5. not drafted
    rep.heading("5. Requests not drafted")
    rep.table(["Population", "Reference", "Why"],
              [(s, r, why) for s, r, why in drafting_batch.blocked] or [("-", "None", "")], [3.4, 4.2, 9.2])

    # ---- 6. next steps
    rep.heading("6. Next steps for the engagement team")
    rep.bullet(" Review and send the drafts in Confirmation_Letters (on the client's letterhead, signed, replies "
               "direct to the audit team). Record the actual send date if it differs from the date above.")
    escalate = [e for e in (chase_batch.log if chase_batch else []) if e.tier == "escalate"]
    reminders = [e for e in (chase_batch.log if chase_batch else []) if e.tier in ("first", "second")]
    if reminders:
        rep.bullet(f" Send the {len(reminders)} reminder(s) in Confirmation_Reminders.")
    if escalate:
        rep.bullet(f" {len(escalate)} request(s) are past the final chase step: escalate to the engagement manager and "
                   "plan alternative procedures (" + ", ".join(sorted({e.record_reference for e in escalate})[:12])
                   + (" ..." if len(escalate) > 12 else "") + ").")
    rep.bullet(" Resolve or accept every Tier 1 item and acknowledge every Tier 0 item (named reviewer) before relying "
               "on the confirmations.")

    # ---- 7. basis
    rep.heading("7. Basis, scope and limitations")
    for text in (
        f"Standards: ISA 505 / AU-C 505 / CAS 505 (external confirmations), ISA 501 / AU-C 501 (legal), ISA 550 / "
        f"AU-C 550 (related parties), by each component's framework. Register status for ISA 505: {reg_status}. "
        f"Knowledge register reviewed {reg_date}" + (f" (next review due {reg_next})" if reg_next else "") + ".",
        "Draft-only: the product never sends email. Replies are taken from the team's Response Log and the "
        "e-confirmation platform export; only written replies received by the audit team are relied on.",
        "Every translated figure cites the source of the rate used; no rate is assumed. Tolerances and chase cadences "
        "are those in Engagement Setup.",
        "The workbook <Engagement>_Confirmation_Workpaper.xlsx holds the trackers, reconciliation detail, exception "
        "schedule, chase log and changelog behind this report.",
    ):
        rep.bullet(" " + text)
    rep.signoff()
    return rep.save(out_path)
