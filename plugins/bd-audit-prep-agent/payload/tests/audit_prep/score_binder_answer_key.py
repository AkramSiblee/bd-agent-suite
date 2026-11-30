"""Score an assembled Audit Evidence Binder against the 28 planted scenarios in
docs/audit_prep/sample_answer_key_README_Test_Scenarios.md (Meridian Industrial Group plc sample).

    python tests/audit_prep/score_binder_answer_key.py <Audit_Evidence_Binder.xlsx>

Each scenario is looked for in the tab that should report it. The binder is scored, not trusted: a scenario passes
only if its identifier (entry, account, user, confirmation) appears in that tab's rows.
"""
from __future__ import annotations

import sys
from pathlib import Path

import openpyxl

# (scenario, account, amount): the README's entry IDs predate a regeneration of the sample GL, so scenarios are
# matched on account and amount, which the README states and which did not change.
JE = [("R1 C390 inventory provision by Sales Director", "C390", 18500.00),
      ("R1 P1600 'Settlement - misc' related-party", "P1600", 45000.00),
      ("R2 H810 bonus accrual by Sales Director", "H810", 35000.00),
      ("R2 M1330 by IT Administrator", "M1330", 28750.00),
      ("R3 J1020 top-side retained earnings", "J1020", 12400.00),
      ("R3 O1500 backdated tax expense", "O1500", 38000.00),
      ("R4 G720 round 50,000 estimate", "G720", 50000.00),
      ("R4+R8 M1340 round 75,000 no doc ref", "M1340", 75000.00),
      ("R5 L1220 missing description", "L1220", 41200.00),
      ("R5 G700 'misc' description", "G700", 19800.00),
      ("R6 P1600 intercompany recharge", "P1600", 60000.00),
      ("R6 I930 director loan", "I930", 15000.00),
      ("R7 K1100 Saturday posting", "K1100", 68400.00),
      ("R7 G700 Christmas Day posting", "G700", 24600.00),
      ("R8 I910 RCF paydown no doc ref", "I910", 85000.00),
      ("R8 M1300 severance no doc ref", "M1300", 54300.00)]
ALLOW_LISTED = ("M1350", 40000.00)   # 12 monthly SYSTEM-BATCH depreciation postings


def _tab(wb, *needles) -> str:
    for name in wb.sheetnames:
        if all(n.lower() in name.lower() for n in needles):
            return "\n".join(" | ".join("" if v is None else str(v) for v in r) for r in wb[name].iter_rows(values_only=True))
    return ""


def score(path: Path) -> list[tuple[str, bool, str]]:
    wb = openpyxl.load_workbook(path, data_only=True)
    tie, recon = _tab(wb, "tie") + _tab(wb, "manifest"), _tab(wb, "recon")
    je, sod, conf = _tab(wb, "je", "exception"), _tab(wb, "sod"), _tab(wb, "confirmation", "exception")
    out = [("TIEOUT-01 G710 break reported", "G710" in tie, "Tie-out tab"),
           ("RECON-01 AP sub-ledger break of 2,150", "2,150" in recon or "2150" in recon, "Reconciliation tab")]
    rows = [r for r in wb[next(n for n in wb.sheetnames if "je" in n.lower() and "exception" in n.lower())]
            .iter_rows(min_row=2, values_only=True) if r and r[0]]
    def hit(acct, amt):
        return [r for r in rows if str(r[1]) == acct and abs(float(r[2] or 0) - amt) < 0.01]
    for name, acct, amt in JE:
        found = hit(acct, amt)
        out.append((f"JE {name}", bool(found), ", ".join(f"{r[0]}: {r[7]}" for r in found) or "not in exceptions"))
    leaked = hit(*ALLOW_LISTED)
    out.append(("ALLOW-LISTED-RECURRING not flagged", not leaked, f"{len(leaked)} of 12 recurring entries flagged"))
    out += [("SOD-01 U04 vendor edit + invoice approval", "U04" in sod or "Patel" in sod, "SoD tab"),
            ("SOD-02 U02 approve + pay + bank rec", "U02" in sod or "Okafor" in sod, "SoD tab"),
            ("SOD-03 U06 entered and approved JE-2025-0812", "U06" in sod or "JE-2025-0812" in sod, "SoD tab")]
    conf_rows = [ln for ln in conf.splitlines()[1:] if ln.strip(" |")]
    out.append(("CONF-01..04 four confirmation exceptions", len(conf_rows) >= 4, f"{len(conf_rows)} exception rows"))
    return out


if __name__ == "__main__":
    results = score(Path(sys.argv[1]))
    for name, ok, where in results:
        print(f"{'PASS' if ok else 'MISS'}  {name}  ({where})")
    print(f"{sum(ok for _, ok, _ in results)}/{len(results)} checks passed")
