#!/usr/bin/env python3
"""
Compares a pipeline run's output against the QA answer key (tests/je_testing/fixtures/JE_Testing_Answer_Key.xlsx)
tab. Operationalizes the QA protocol in Skill Spec Section 10.

    python -m audit_suite.je_testing.score_against_answer_key \
        --flagged data/output/flagged_entries.json \
        --answer-key tests/je_testing/fixtures/JE_Testing_Answer_Key.xlsx
"""
from __future__ import annotations

import argparse
import json

import pandas as pd


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--flagged", required=True, help="Path to flagged_entries.json")
    parser.add_argument("--answer-key", required=True,
                         help="Path to the QA answer key xlsx (reads its Answer_Key sheet); kept in tests/je_testing/fixtures, never in Input")
    args = parser.parse_args()

    with open(args.flagged) as f:
        result = json.load(f)
    flagged_by_id = {e["JE_ID"]: e for e in result["flagged_entries"]}
    validation_issues = result.get("validation_issues", [])
    codes_by_je = {}
    for issue in validation_issues:
        if issue["je_id"]:
            codes_by_je.setdefault(str(issue["je_id"]), set()).add(issue["error_code"])

    answer_key = pd.read_excel(args.answer_key, sheet_name="Answer_Key")

    tp, fp, fn, tn = 0, 0, 0, 0
    mismatches = []
    soft_notes = []
    entity_wide_notes = []

    for _, row in answer_key.iterrows():
        doc_number = str(row["Document_Number"])
        should_flag = str(row["Should_Be_Flagged"]).strip().lower()
        category = str(row["Category"])

        if doc_number.upper().startswith("ALL "):
            entity_wide_notes.append((row["Case_Tag"], row["Expected_Data_Quality_Codes"],
                                       row["Auditor_Rationale"][:100]))
            continue

        # Data-quality rows (E002/E003/etc.) are caught at Stage 2 validation,
        # not by the rule engine -- check validation_issues, not flagged_entries.
        if "Data Quality Issue" in category and pd.notna(row["Expected_Data_Quality_Codes"]) \
                and row["Expected_Data_Quality_Codes"] != "-":
            expected_code = str(row["Expected_Data_Quality_Codes"])
            found = expected_code in codes_by_je.get(doc_number, set())
            if found:
                tp += 1
            else:
                fn += 1
                mismatches.append(("FALSE NEGATIVE (validation)", row["Case_Tag"], doc_number,
                                    f"expected {expected_code} in validation_issues"))
            continue

        was_flagged = doc_number in flagged_by_id
        expected_yes = should_flag.startswith("yes")
        expected_no = should_flag.startswith("no")
        # Rows such as "No new finding for R06 ... Yes, this entry WILL still show up in flagged output via R07,
        # which is correct and expected": the key expects a flag from the named rule(s) only. Pass when the entry
        # is flagged by nothing but those rules; anything else is a false positive for the suppressed rule.
        import re as _re
        still_via = _re.search(r"will still show up[^.]*?\bvia\s+((?:r\d{2}[,/ and]*)+)", should_flag)
        if still_via:
            allowed = {r.upper() for r in _re.findall(r"r\d{2}", still_via.group(1))}
            got = {r.strip() for r in str(flagged_by_id.get(doc_number, {}).get("Rules_Triggered", "")).split(",") if r.strip()}
            if was_flagged and got <= allowed:
                tp += 1
            else:
                fp += 1
                mismatches.append(("FALSE POSITIVE (suppressed rule fired)" if was_flagged else
                                   "FALSE NEGATIVE (expected flag via " + ", ".join(sorted(allowed)) + ")",
                                   row["Case_Tag"], doc_number, ", ".join(sorted(got)) or "not flagged"))
            continue
        # Some trap rows explicitly allow a low-severity flag as acceptable
        # (e.g. "No (or Low if flagged)") -- treat that as a soft pass, not
        # a hard false positive, since the answer key itself allows it.
        allows_low_severity_flag = "or low if flagged" in should_flag

        if expected_yes and was_flagged:
            tp += 1
        elif expected_yes and not was_flagged:
            fn += 1
            mismatches.append(("FALSE NEGATIVE", row["Case_Tag"], doc_number,
                                row["Expected_Rules_Triggered"]))
        elif expected_no and was_flagged:
            if allows_low_severity_flag and flagged_by_id[doc_number]["Severity_Band"] == "Low":
                soft_notes.append((row["Case_Tag"], doc_number,
                                    "flagged at Low severity -- answer key allows this"))
                tn += 1
            else:
                fp += 1
                mismatches.append(("FALSE POSITIVE (trap fired)", row["Case_Tag"], doc_number,
                                    flagged_by_id[doc_number]["Rules_Triggered"]))
        elif expected_no and not was_flagged:
            tn += 1

    precision = tp / (tp + fp) if (tp + fp) else float("nan")
    recall = tp / (tp + fn) if (tp + fn) else float("nan")

    print("=" * 70)
    print("ANSWER KEY SCORING RESULTS")
    print("=" * 70)
    print(f"True Positives:  {tp}")
    print(f"False Positives: {fp}  (traps that incorrectly fired)")
    print(f"False Negatives: {fn}  (real anomalies the engine missed)")
    print(f"True Negatives:  {tn}")
    print(f"Precision: {precision:.2%}" if precision == precision else "Precision: n/a")
    print(f"Recall:    {recall:.2%}" if recall == recall else "Recall: n/a")
    print()

    if mismatches:
        print("-" * 70)
        print("MISMATCHES (investigate these first):")
        for kind, tag, doc, detail in mismatches:
            print(f"  [{kind}] {tag} ({doc}) -- expected/got rules: {detail}")
    else:
        print("No per-entry mismatches. Nice.")

    if soft_notes:
        print()
        print("-" * 70)
        print("SOFT PASSES (answer key explicitly allows a low-severity flag here):")
        for tag, doc, note in soft_notes:
            print(f"  {tag} ({doc}) -- {note}")

    print()
    print("-" * 70)
    print("ENTITY-WIDE DATA-QUALITY CHECKS (verify manually in Population_Summary):")
    for tag, code, rationale in entity_wide_notes:
        present = any(str(code) in n for n in result["population_summary"].get(
            "data_completeness_notes", []))
        status = "FOUND" if present else "MISSING -- CHECK THIS"
        print(f"  [{status}] {tag} (expects {code} disclosed) -- {rationale}...")


if __name__ == "__main__":
    main()
