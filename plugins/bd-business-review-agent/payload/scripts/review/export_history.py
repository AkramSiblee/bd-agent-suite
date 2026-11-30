"""Review module (2): write the history hand-off (_handoff/history.json) that the Plan module builds on.

Deterministic, for a single-entity / single-currency client whose input follows the standard contract
(01_GL_TrialBalance with Account Type). Multi-entity or multi-currency groups need consolidation judgment, so their
cycle model writes history.json itself, in the same schema (see design spec section 5).

Monthly P&L by Review category (Revenue, COGS, S&M, R&D, G&A with depreciation split out) and month-end balance
sheet lines mapped to the Plan engine's opening-balance lines. Pre-close trial balances (current-year earnings not
yet closed to retained earnings) are detected and closed for the closing balance sheet.

    python scripts/review/export_history.py --input <review input.xlsx> --period 2025-FY [--client X] [--outputs DIR]
Exit 0 = written, 1 = written with a LOW item (unmapped balance or BS does not balance), 2 = not supported.
"""
# --- BD Agent Suite licence check: part of the licence terms, do not remove ---
def _bd_licence_check():
    import pathlib as _p, sys as _s
    _here = _p.Path(__file__).resolve().parent
    for _d in [_here, *_here.parents]:
        if (_d / "bd_licence.py").is_file():
            _s.path.insert(0, str(_d))
            try:
                import bd_licence
            finally:
                _s.path.pop(0)
            bd_licence.require("bd-business-review-agent")
            return
    _s.stderr.write("LICENCE: the BD Agent Suite licence check is missing. Reinstall the agent.\n")
    raise SystemExit(3)


_bd_licence_check()
del _bd_licence_check
# --- end of licence check ---

import argparse
import json
import os
import re
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import brlib  # noqa: E402

MODULE = "Review"
PNL = {"Revenue": "revenue", "COGS": "cogs", "OpEx-S&M": "sm", "OpEx-R&D": "rd", "OpEx-G&A": "ga",
       "Other Income": "other_income", "Other Expense": "other_expense"}
DA_RE = re.compile(r"depreciation|amortization|amortisation", re.I)
BS_RULES = [  # (plan line, account type, name regex) -- first match wins
    ("acc_dep", "Asset", r"accumulated|accum\.? dep"),
    ("cash", "Asset", r"\bcash\b|bank|equivalents"),
    ("ar", "Asset", r"receivable"),
    ("inventory", "Asset", r"inventor|stock on hand"),
    ("prepaid", "Asset", r"prepaid|deposit|other current asset"),
    ("ppe_cost", "Asset", r"equipment|fixture|furniture|leasehold|computer|vehicle|property|plant|building|hardware"),
    ("tax_payable", "Liability", r"income tax|tax payable|taxes payable"),
    ("revolver", "Liability", r"revolv|line of credit|operating line|credit facility"),
    ("term_loan", "Liability", r"term loan|long[- ]term debt|loan payable|bank loan|\bloan\b"),
    ("ap", "Liability", r"payable|accrued|accrual"),
    ("share_capital", "Equity", r"share capital|common share|capital stock|contributed"),
    ("retained_earnings", "Equity", r"retained|deficit"),
]


def num(v):
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", required=True)
    ap.add_argument("--period", required=True, help="Review engagement id, e.g. 2025-FY")
    ap.add_argument("--client")
    ap.add_argument("--outputs", help="Override the engagement root (folder that gets _handoff/)")
    a = ap.parse_args(argv)

    data = defaultdict(list)
    for label, tab, headers, rows, meta in brlib.load_tables(a.input):
        cat, conf, cov, colmap = brlib.classify(tab, headers)
        if cat:
            data[cat] += [{c: r.get(h) for c, h in colmap.items()} for r in rows]
    gl, cfg = data["01_GL_TrialBalance"], data["00_Company_Config"]
    entities = sorted({r["Entity Code"] for r in gl if r.get("Entity Code")})
    currencies = sorted({r["Currency"] for r in gl if r.get("Currency")})
    if len(entities) != 1 or len(currencies) != 1:
        print(f"[{MODULE}] Not supported here: {len(entities)} entities / {len(currencies)} currencies. A consolidated "
              "group's history.json is written by its cycle model (design spec section 5).")
        return 2
    ent, ccy = entities[0], currencies[0]
    c0 = next((r for r in cfg if r.get("Entity Code") == ent), {})
    periods = sorted({brlib.to_period(r["Period"]) for r in gl} - {None})

    pnl = {k: defaultdict(float) for k in list(PNL.values()) + ["da"]}
    bs = defaultdict(lambda: defaultdict(float))
    unmapped = defaultdict(float)
    accounts = []
    for r in gl:
        p, t, name = brlib.to_period(r["Period"]), str(r.get("Account Type") or "").strip(), str(r.get("Account Name") or "")
        dr_cr = num(r.get("Debit")) - num(r.get("Credit"))
        if t in PNL:
            line = PNL[t]
            amt = -dr_cr if line in ("revenue", "other_income") else dr_cr
            pnl[line][p] += amt
            if line in ("ga", "sm", "rd", "cogs") and DA_RE.search(name):
                pnl["da"][p] += amt
            continue
        sign = 1 if t == "Asset" else -1
        hit = next((ln for ln, at, rx in BS_RULES if at == t and re.search(rx, name, re.I)), None)
        if hit:
            bs[hit][p] += sign * dr_cr
            accounts.append((r.get("Account Code"), name, t, hit))
        else:
            unmapped[(t, name)] += sign * dr_cr if p == periods[-1] else 0.0

    months = []
    for p in periods:
        ni = (pnl["revenue"][p] - pnl["cogs"][p] - pnl["sm"][p] - pnl["rd"][p] - pnl["ga"][p]
              + pnl["other_income"][p] - pnl["other_expense"][p])
        months.append({"period": p, "revenue": pnl["revenue"][p], "cogs": pnl["cogs"][p], "sm": pnl["sm"][p],
                       "rd": pnl["rd"][p], "ga": pnl["ga"][p], "da": pnl["da"][p], "ga_ex_da": pnl["ga"][p] - pnl["da"][p],
                       "other_income": pnl["other_income"][p], "other_expense": pnl["other_expense"][p], "net_income": ni})
    last = periods[-1]
    close = {k: bs[k][last] for k in [x[0] for x in BS_RULES]}
    close["ppe_net"] = close["ppe_cost"] + close["acc_dep"]  # accumulated depreciation is a negative asset
    monthly_bs = [{"period": p, **{k: bs[k][p] for k in [x[0] for x in BS_RULES]},
                   "ppe_net": bs["ppe_cost"][p] + bs["acc_dep"][p]} for p in periods]
    ytd_ni = sum(m["net_income"] for m in months)
    assets = close["cash"] + close["ar"] + close["inventory"] + close["prepaid"] + close["ppe_net"]
    liab = close["ap"] + close["tax_payable"] + close["term_loan"] + close["revolver"]
    diff_pre = assets - liab - close["share_capital"] - close["retained_earnings"]
    pre_close = abs(diff_pre - ytd_ni) < 0.5 and abs(diff_pre) > 0.5
    if pre_close:
        close["retained_earnings"] += ytd_ni
    diff = assets - liab - close["share_capital"] - close["retained_earnings"]
    problems = []
    if abs(diff) > 0.5:
        problems.append(("LOW", f"Closing balance sheet does not balance after mapping (difference {diff:,.2f})"))
    for (t, name), v in unmapped.items():
        if abs(v) > 0.5:
            problems.append(("LOW", f"Unmapped {t} account '{name}' closing {v:,.2f}: map it before planning"))

    eng_root = a.outputs or brlib.engagement_dir(a.period, client=a.client, create=True)
    out = {"module": MODULE, "version": "1.0", "engagement": a.period, "entity": ent,
           "entity_name": c0.get("Entity Name") or ent, "currency": ccy,
           "framework": c0.get("Accounting Standard") or "not stated", "country": c0.get("Country"),
           "periods": periods, "monthly": months,
           "closing_balance_sheet": {"period": last, **close, "pre_close_tb_closed": pre_close},
           "monthly_balance_sheet": monthly_bs,
           "account_map": [{"code": c, "name": n, "type": t, "plan_line": h} for c, n, t, h in sorted(set(accounts), key=str)],
           "problems": [{"level": lv, "message": m} for lv, m in problems],
           "source": os.path.basename(a.input)}
    path = os.path.join(eng_root, "_handoff", "history.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    brlib.safe_save(lambda p: json.dump(out, open(p, "w", encoding="utf-8"), indent=1, default=str), path)
    brlib.append_manifest(eng_root, {"module": MODULE, "version": "1.0", "step": "export_history",
                                     "inputs": [os.path.basename(a.input)], "outputs": ["_handoff/history.json"],
                                     "result": "LOW ITEMS" if problems else "PASS", "type": "⚙ Script"})
    print(f"[{MODULE}] history.json: {ent} {ccy} {periods[0]}..{last}, revenue {sum(m['revenue'] for m in months):,.0f}, "
          f"net income {ytd_ni:,.0f}; closing BS {'balances' if not problems else 'see problems'}"
          f"{' (pre-close TB closed to retained earnings)' if pre_close else ''}")
    for lv, m in problems:
        print(f"[{MODULE}] {lv}: {m}")
    print(f"[{MODULE}] -> {path}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
