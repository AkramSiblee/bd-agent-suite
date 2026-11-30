"""Word report written when the binder halts at Module 1 (fail-closed tie-out check).

The halt is the right outcome for an untied ledger, but a team that only receives a one-tab "manifest-only" workbook
learns little. Output/08_Audit_Prep_Binder/Binder_Halt_Report.docx says which accounts failed and by how much, what
did not run because of it, and the two documented ways forward: correct the data, or record an approval (account,
accepted difference, reason, authoriser) in the tie-out overrides file. It never suggests loosening the check.
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

from audit_suite.core.report_docx import Report, register_basis

REPORT_NAME = "Binder_Halt_Report.docx"


def write_halt_report(out_dir: Path, engagement_id: str, failed_accounts, module_status: dict,
                      overrides=None) -> Path:
    reg_date, reg_next, reg_status = register_basis("ISA 500")
    rep = Report("Audit Evidence Binder — Halted at the Tie-out Check",
                 f"{engagement_id} · run {date.today().isoformat()}",
                 "The binder was not assembled. The general ledger detail does not agree with the trial balance for "
                 "the account(s) below, and the product stops rather than build workpapers on unreconciled data.")

    rep.heading("1. What failed")
    rep.para(f"{len(failed_accounts)} account(s) did not tie: the net movement in the GL detail differs from the movement "
             "the trial balance requires (closing less opening balance).")
    rep.table(["Account", "Name", "Required movement (TB)", "GL detail movement", "Difference"],
              [(r.account_number, r.account_name, f"{r.required_net_movement:,.2f}", f"{r.gl_detail_net_movement:,.2f}",
                f"{r.difference:,.2f}") for r in failed_accounts] or [("-", "", "", "", "")],
              [2.2, 5.6, 3.2, 3.2, 2.8])

    rep.heading("2. What did not run")
    rep.para("Lead schedules, reconciliations, JE testing, sampling, confirmations, segregation-of-duties testing, "
             "variance narratives and the evidence binder all depend on a tied ledger, so none of them were "
             "produced in this run.")
    if overrides:
        rep.heading("Approvals already on file (they do not cover every failing account)", 2)
        rep.table(["Account", "Reason", "Authorised by"],
                  [(o.account_number, o.reason, o.authorized_by) for o in overrides], [2.6, 10.0, 4.4])

    rep.heading("3. How to proceed")
    rep.bullet(" find the cause (an unposted credit note, a cut-off item, an incomplete export), obtain the "
               "corrected GL or TB from the client and re-run. This is the preferred route.",
               bold_prefix="Correct the data:")
    rep.bullet(" if the engagement team accepts the difference, record it in Working/08_Audit_Prep_Binder/ in the "
               "tie-out overrides file: account, the exact difference accepted, the reason and the name of the person "
               "authorising it. An approval lapses automatically if the difference changes. The product never writes "
               "an approval without a reason and an authoriser supplied by the team.",
               bold_prefix="Or approve the difference:")
    rep.bullet(" the settings switch that continues past every untied account at once is a manual, blanket decision "
               "for the engagement partner; it is not recommended and is never set by the product.",
               bold_prefix="Not recommended:")

    rep.heading("4. Run status")
    rep.table(["Module", "Status"], list(module_status.items()), [4.5, 12.5])

    rep.heading("5. Basis")
    rep.bullet(" ISA 500 / AU-C 500 (relevance and reliability of information produced by the entity) and ISA 230 "
               f"(documentation). Register status: {reg_status}. Knowledge register reviewed {reg_date}"
               + (f" (next review due {reg_next})" if reg_next else "") + ".")
    rep.bullet(" Fail-closed by design: a difference is a variance to investigate, not a conclusion about the "
               "ledger.")
    rep.signoff()
    return rep.save(Path(out_dir) / REPORT_NAME)
