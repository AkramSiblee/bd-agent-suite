"""Word findings summary across every reviewed revenue contract package (summary first, then the detail).

    python -m audit_suite.revenue.report_doc [--working <Working/06>] [--out-dir <Output/06>]

Reads the reviewer's structured reviews (`<package>.json`, ContractMemo) and the optional `portfolio-rollup.json`
from Working/06 and writes Output/06_Revenue_Contracts/Revenue_Findings_Summary.docx. Each contract still has its
own full memo (<package>-memo.docx); this report is the engagement-level view a partner reads first. Nothing is
re-judged here: every conclusion, citation and confidence level is the reviewer's, quoted from the JSON.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from audit_suite.core.paths import output_dir, working_dir
from audit_suite.core.report_docx import Report, register_basis

REPORT_NAME = "Revenue_Findings_Summary.docx"
SEVERITIES = ("Significant", "Material", "Informational")


def load_reviews(wd: Path) -> dict[str, dict]:
    out = {}
    for p in sorted(Path(wd).glob("*.json")):
        if p.stem == "portfolio-rollup":
            continue
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if isinstance(data, dict) and "performance_obligations" in data and "red_flags" in data:
            out[data.get("contract_id") or p.stem] = data
    return out


def _money(v) -> str:
    return f"{v:,.0f}" if isinstance(v, (int, float)) else (str(v) if v not in (None, "") else "-")


def _low(memo: dict) -> list[str]:
    """Judgments the reviewer rated Low confidence, wherever they sit."""
    out = []
    for po in memo.get("performance_obligations", []):
        if str(po.get("confidence", "")).lower() == "low":
            out.append(f"{po.get('po_id')}: {po.get('description', '')} — {po.get('rationale', '')}")
    for r in memo.get("recognition", []):
        if str(r.get("confidence", "")).lower() == "low":
            out.append(f"{r.get('po_id')} recognition: {r.get('method', '')} — {r.get('rationale', '')}")
    return out


def build_report(wd: Path, out_dir: Path) -> Path | None:
    reviews = load_reviews(wd)
    if not reviews:
        return None
    rollup = {}
    if (Path(wd) / "portfolio-rollup.json").is_file():
        rollup = json.loads((Path(wd) / "portfolio-rollup.json").read_text(encoding="utf-8"))
    scores = {r["contract_id"]: r.get("risk_score") for r in rollup.get("risk_stratified_list", []) or []}
    reg_date, reg_next, reg_status = register_basis("IFRS 15")

    rep = Report("Revenue Contract Review — Findings Summary",
                 f"IFRS 15 / ASC 606 · {len(reviews)} contract package(s) reviewed",
                 "DRAFT for engagement-team review. Red flags are matters requiring audit attention, not conclusions; "
                 "every judgment below carries the reviewer's clause citation, standard reference and confidence.")

    # ---- 1. summary
    rep.heading("1. Summary")
    sev_all = Counter(f.get("severity") for m in reviews.values() for f in m.get("red_flags", []))
    n_open = sum(len(m.get("open_items", []) or []) for m in reviews.values())
    rep.para(f"{len(reviews)} contract package(s) were reviewed against the five-step model and the cross-industry "
             f"red-flag library. {sum(len(m.get('performance_obligations', [])) for m in reviews.values())} performance "
             f"obligations were identified. Red flags: {sev_all.get('Significant', 0)} Significant, "
             f"{sev_all.get('Material', 0)} Material, {sev_all.get('Informational', 0)} Informational. "
             f"{n_open} open items need documents or answers from the client or the team.")
    rows = []
    for cid, m in reviews.items():
        sev = Counter(f.get("severity") for f in m.get("red_flags", []))
        parties = m.get("parties") or {}
        rows.append((cid, parties.get("entity", "-"), parties.get("customer", "-"),
                     len(m.get("performance_obligations", [])),
                     _money((m.get("transaction_price") or {}).get("fixed")),
                     f"{sev.get('Significant', 0)} / {sev.get('Material', 0)} / {sev.get('Informational', 0)}",
                     len(m.get("open_items", []) or []), scores.get(cid, "-")))
    rep.table(["Contract", "Entity", "Customer", "POs", "Fixed price", "Flags S / M / I", "Open items", "Risk score"],
              rows, [3.2, 3.0, 3.0, 1.0, 2.0, 2.0, 1.5, 1.5])

    rep.heading("Key messages", 2)
    for cid, m in reviews.items():
        for f in m.get("red_flags", []):
            if f.get("severity") == "Significant":
                rep.bullet(f" {f.get('category')} — {f.get('suggested_response', '')} ({f.get('clause_ref', '')})",
                           bold_prefix=f"{cid}, Significant:")
    if rollup.get("total_variable_consideration_exposure"):
        rep.bullet(" " + str(rollup["total_variable_consideration_exposure"]), bold_prefix="Variable consideration:")
    for cid, m in reviews.items():
        low = _low(m)
        if low:
            rep.bullet(f" {len(low)} judgment(s) at Low confidence, escalated for human review (section 2).",
                       bold_prefix=f"{cid}:")

    # ---- 2. per contract
    rep.heading("2. Contract by contract")
    for cid, m in reviews.items():
        rep.heading(cid, 2)
        term = m.get("term") or {}
        if term:
            rep.para(f"Term: from {term.get('start', '-')}"
                     + (f" to {term.get('end')}" if term.get("end") else "") + ". "
                     + str(term.get("renewal_terms", "")), size=9)
        rep.table(["PO", "Description", "Distinct", "Confidence"],
                  [(p.get("po_id"), p.get("description"), "material right" if p.get("material_right") else
                    ("yes" if p.get("distinct") else "no"), p.get("confidence"))
                   for p in m.get("performance_obligations", [])], [1.4, 11.0, 2.4, 2.2])
        rep.table(["PO", "Pattern", "Method", "Confidence"],
                  [(r.get("po_id"), r.get("pattern", "-"), r.get("method", "-"), r.get("confidence", "-"))
                   for r in m.get("recognition", [])], [1.4, 2.4, 10.8, 2.4])
        tp = m.get("transaction_price") or {}
        rep.para(f"Transaction price: fixed {_money(tp.get('fixed'))}; variable components below "
                 "(amounts as recorded by the reviewer).", size=9)
        if tp.get("variable_components"):
            rep.table(["Component", "Method", "Amount", "Constrained?"],
                      [(v.get("type"), v.get("estimation_method"), _money(v.get("amount")),
                        "yes" if v.get("constraint_applied") else "no") for v in tp["variable_components"]],
                      [8.6, 3.0, 2.8, 2.6])
        pa = m.get("principal_agent") or {}
        if pa.get("applicable"):
            rep.para(f"Principal or agent: {pa.get('conclusion', '-')}.", size=9)
        rep.heading("Red flags", 3)
        order = {s: i for i, s in enumerate(SEVERITIES)}
        rep.table(["Severity", "Category", "Clause", "Suggested audit response"],
                  [(f.get("severity"), f.get("category"), f.get("clause_ref"), f.get("suggested_response"))
                   for f in sorted(m.get("red_flags", []), key=lambda f: order.get(f.get("severity"), 9))],
                  [2.0, 4.0, 3.4, 7.6])
        low = _low(m)
        if low:
            rep.heading("Escalated for human review (Low confidence)", 3)
            for text in low:
                rep.bullet(" " + text)
        if m.get("open_items"):
            rep.heading("Open items", 3)
            for oi in m["open_items"]:
                rep.bullet(f" {oi.get('description', '')} (referenced in {oi.get('referenced_in', '-')})")

    # ---- 3. portfolio
    if rollup.get("red_flag_heatmap"):
        rep.heading("3. Red flags across the portfolio")
        rep.table(["Category", "Count"], list(rollup["red_flag_heatmap"].items()), [13.5, 3.5])

    # ---- 4. basis
    rep.heading("4. Basis, scope and limitations")
    for text in (
        f"Standards: IFRS 15 and ASC 606 Revenue from Contracts with Customers; register status: {reg_status}. "
        f"Knowledge register reviewed {reg_date}" + (f" (next review due {reg_next})" if reg_next else "")
        + ". Where ASC 606 updates are shown as Unverified, run /update-knowledge before relying on them.",
        "Method: each package was read in full by the revenue-contract-reviewer (five-step model, cross-industry "
        "red-flag library, industry playbook where one applies) with a self-check that every referenced document "
        "was provided. Genuine ambiguities are escalated, not resolved by choosing the more convenient reading.",
        "Risk score = 3 x Significant + 2 x Material + 1 x Informational red flags: a placeholder weighting until the "
        "firm's rating scale is supplied (knowledge register: firm input needed). No materiality was supplied, so "
        "severities are qualitative.",
        "Each contract's full memo (<package>-memo.docx / .pdf) and workbook (<package>-workbook.xlsx) are in this "
        "folder; this summary quotes them and adds no judgment of its own.",
    ):
        rep.bullet(" " + text)
    rep.signoff()
    return rep.save(Path(out_dir) / REPORT_NAME)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Write the revenue findings summary (Word).")
    ap.add_argument("--working", type=Path, default=None)
    ap.add_argument("--out-dir", type=Path, default=None)
    a = ap.parse_args(argv)
    path = build_report(a.working or working_dir("revenue"), a.out_dir or output_dir("revenue"))
    print(f"Wrote {path}" if path else "No reviewed contract packages yet - nothing to summarise.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
