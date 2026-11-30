#!/usr/bin/env python3
"""
Plain-English executive summary PDF for a portfolio review — one page per
contract with concrete findings in business language, not accounting
jargon, plus a portfolio comparison. This is a companion to
render_outputs.py's per-contract memo PDF (which is audit-file-ready and
technical); this one is for a non-technical reader who wants "what did you
actually find, good or bad" without opening the full memo.

Usage:
    python -m audit_suite.revenue.render_executive_summary <engagement>/Output/06_Revenue_Contracts/portfolio-rollup.json \
        <engagement>/Output/06_Revenue_Contracts/package-a-helix-cloud-saas.json <engagement>/Output/06_Revenue_Contracts/package-b-atlas-epc.json \
        -o <engagement>/Output/06_Revenue_Contracts/portfolio-executive-summary.pdf
"""

import argparse
import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    ListFlowable, ListItem, PageBreak, HRFlowable,
)

STYLES = getSampleStyleSheet()
STYLES.add(ParagraphStyle(name="ExecTitle", parent=STYLES["Title"], fontSize=22, spaceAfter=4))
STYLES.add(ParagraphStyle(name="ExecSubtitle", parent=STYLES["Normal"], fontSize=11, textColor=colors.HexColor("#4B5563"), spaceAfter=16))
STYLES.add(ParagraphStyle(name="ContractTitle", parent=STYLES["Heading1"], fontSize=16, spaceBefore=0, spaceAfter=2))
STYLES.add(ParagraphStyle(name="Finding", parent=STYLES["BodyText"], spaceAfter=8, leading=14))
STYLES.add(ParagraphStyle(name="BottomLine", parent=STYLES["BodyText"], spaceAfter=8, leading=14, backColor=colors.HexColor("#F3F4F6"), borderPadding=8))
STYLES.add(ParagraphStyle(name="SectionHead", parent=STYLES["Heading2"], fontSize=12, spaceBefore=10, spaceAfter=6))

RISK_COLORS = {
    "High": colors.HexColor("#B91C1C"),
    "Medium": colors.HexColor("#B45309"),
    "Low": colors.HexColor("#15803D"),
}


def risk_badge(label: str):
    color = RISK_COLORS.get(label, colors.HexColor("#374151"))
    t = Table([[Paragraph(f'<font color="white"><b>RISK: {label.upper()}</b></font>', STYLES["BodyText"])]],
              colWidths=[1.8 * inch])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), color),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
    ]))
    return t


def sev_counts(flags):
    from collections import Counter
    return Counter(f.get("severity") for f in flags)


def build_contract_section(story, data: dict, plain_findings: list[str], bottom_line: str, risk_label: str):
    story.append(Paragraph(data.get("contract_id", "Contract"), STYLES["ContractTitle"]))
    parties = data.get("parties", {}) or {}
    if parties.get("customer") or parties.get("entity"):
        story.append(Paragraph(f"{parties.get('entity', '')} &amp; {parties.get('customer', '')}", STYLES["ExecSubtitle"]))
    story.append(risk_badge(risk_label))
    story.append(Spacer(1, 10))

    counts = sev_counts(data.get("red_flags", []) or [])
    story.append(Paragraph(
        f"<b>{counts.get('Significant', 0)}</b> serious issues &nbsp;|&nbsp; "
        f"<b>{counts.get('Material', 0)}</b> moderate issues &nbsp;|&nbsp; "
        f"<b>{counts.get('Informational', 0)}</b> minor/for-the-record items",
        STYLES["Finding"],
    ))
    story.append(Spacer(1, 6))

    story.append(Paragraph("What we found:", STYLES["SectionHead"]))
    story.append(ListFlowable(
        [ListItem(Paragraph(f, STYLES["Finding"]), bulletColor=colors.HexColor("#B91C1C")) for f in plain_findings],
        bulletType="bullet",
    ))
    story.append(Spacer(1, 10))
    story.append(Paragraph("<b>Bottom line:</b> " + bottom_line, STYLES["BottomLine"]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("rollup_json")
    parser.add_argument("contract_jsons", nargs="+")
    parser.add_argument("-o", "--output", required=True)
    args = parser.parse_args()

    rollup = json.loads(Path(args.rollup_json).read_text(encoding="utf-8"))
    contracts = {}
    for p in args.contract_jsons:
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        contracts[d.get("contract_id")] = d

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(out_path), pagesize=letter,
        topMargin=0.7 * inch, bottomMargin=0.7 * inch,
        leftMargin=0.7 * inch, rightMargin=0.7 * inch,
    )

    story = []
    story.append(Paragraph("Revenue Contract Review — Executive Summary", STYLES["ExecTitle"]))
    story.append(Paragraph(
        f"{rollup.get('contracts_reviewed', len(contracts))} contracts reviewed against ASC 606 / IFRS 15 revenue recognition rules. "
        "Plain-language findings below — see the full memo for each contract for the technical accounting analysis and citations.",
        STYLES["ExecSubtitle"],
    ))
    story.append(HRFlowable(width="100%", color=colors.HexColor("#D1D5DB")))
    story.append(Spacer(1, 14))

    # --- Contract A: Helix ---
    helix = contracts.get("package-a-helix-cloud-saas")
    if helix:
        build_contract_section(
            story, helix,
            plain_findings=[
                'A side letter buried in the paperwork says its existence "shall not be disclosed to any third party, '
                'including auditors or regulators" — a serious warning sign on its own, regardless of dollar amount.',
                "That same side letter promises the customer a $75,000 payment for marketing participation, "
                "while the main contract explicitly says no such payment is due. The two signed documents contradict each other.",
                "A required project document (defining what implementation work was actually delivered) was referenced "
                "but never provided, so parts of the review couldn't be fully confirmed.",
                "Two sections of the contract describe the renewal terms differently — one says annual renewal, "
                "another describes a 36-month renewal — and nothing reconciles the two.",
                "A renewal discount right and a no-interest deferred payment were both identified as needing special "
                "accounting treatment, but there isn't enough data provided yet to put a final number on either.",
                "A separate reseller side-deal was reviewed and found to be fine — no revenue recognition issue there.",
            ],
            bottom_line="The dollar exposure we can currently quantify is modest ($75,000), but the undisclosed side letter "
                        "and its conflict with the main contract are the real issue — this needs a human (and likely legal) "
                        "review before anyone relies on this contract's numbers.",
            risk_label="High",
        )

    story.append(PageBreak())

    # --- Contract B: Atlas ---
    atlas = contracts.get("package-b-atlas-epc")
    if atlas:
        build_contract_section(
            story, atlas,
            plain_findings=[
                "The contractor built and billed for $3.6M of pumps that are finished but not yet installed "
                "(a \"bill-and-hold\" arrangement) — profit on those pumps shouldn't be counted until they're actually installed.",
                "The contract contradicts itself on the warranty period: one section says 1 year, another says 2 years. "
                "The documents don't say which one is correct.",
                'This is "Change Order No. 3," which implies two earlier change orders exist — neither was provided, '
                "so the $44.85M contract price used here may be incomplete.",
                'Internal references inside the contract point to the wrong sections (e.g., pointing to "Article 12" '
                "in a contract that only has 9 articles) — suggesting either a drafting error or missing pages.",
                "Penalty and bonus clauses exist for late or early completion, but there's no data provided to estimate "
                "what they will actually cost or pay out.",
            ],
            bottom_line="Less a case of hidden dealing, more a case of an incomplete or inconsistent contract package. "
                        "The single biggest dollar risk is the missing change orders and unestimated penalty/bonus clauses — "
                        "get the missing documents and completion-schedule data before finalizing.",
            risk_label="High",
        )

    story.append(PageBreak())

    # --- Comparison ---
    story.append(Paragraph("Portfolio Comparison", STYLES["ContractTitle"]))
    story.append(Spacer(1, 6))
    risk_list = rollup.get("risk_stratified_list", []) or []
    rows = [["Rank", "Contract", "Risk Score", "Status"]]
    for i, r in enumerate(risk_list, start=1):
        rows.append([str(i), r.get("contract_id", ""), str(r.get("risk_score", "")), "High risk — needs review"])
    t = Table(rows, colWidths=[0.6 * inch, 3.2 * inch, 1.2 * inch, 2 * inch])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F2937")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F3F4F6")]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(t)
    story.append(Spacer(1, 12))
    story.append(Paragraph(
        f"<b>Total quantifiable revenue at risk across the portfolio: "
        f"${rollup.get('total_variable_consideration_exposure', 0):,.0f}.</b> "
        "This is a floor, not a full estimate — several flagged amounts (usage fees, "
        "late-completion penalties, early-completion bonus) couldn't be quantified because "
        "the required backup data wasn't provided. That gap is itself part of the finding.",
        STYLES["Finding"],
    ))
    story.append(Spacer(1, 10))
    story.append(Paragraph(
        "Both contracts in this portfolio carry High risk ratings. This should be treated as a priority "
        "review set, not one clean contract and one flagged one.",
        STYLES["BottomLine"],
    ))

    doc.build(story)
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
