"""Shared by the memo, deck and sign-off builders: load model.json and format figures identically in all of them, so
the Phase 8 cross-document check compares like with like. Bangladesh conventions: BDT stated as the ISO code (with
"Tk" in prose where helpful), international digit grouping (Tk 12,500,000), crore only as a reading aid, dates as
"30 Jun 2026", the fiscal year as FY2026 = income year 2025-26 (1 Jul 2025 - 30 Jun 2026)."""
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

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common_paths import PROJECT  # noqa: E402
sys.path.insert(0, os.path.join(PROJECT, "scripts"))
sys.path.insert(0, os.path.join(PROJECT, "scripts", "report"))
import brlib  # noqa: E402,F401
from stamp import firm_profile, reporting_stamp, stamp  # noqa: E402,F401

m = json.load(open(os.path.join(HERE, "model.json"), encoding="utf-8"))
META, P, Q, MON = m["meta"], m["periods"], m["quarters"], m["mon"]
FYN, KPI, PL, BS, CF = m["fyn"], m["kpi"], m["con_pl"], m["con_bs"], m["cf"]
CUR = META["currency"]
LAST, FIRST = P[-1], P[0]
FYL = f"FY{META['fy']}"                       # FY2026
IY = META["income_year"]                      # 2025-26
ENG = META["period_label"]                    # 2026-FY
ENG_ROOT = brlib.engagement_dir(ENG, create=True)
REVIEW_DIR = brlib.engagement_dir(ENG, "Review", create=True)
WORKBOOK = f"{ENG}_Review_Model_{CUR}.xlsx"
PROFILE = firm_profile()
REVIEW_STAMP = stamp("Review", ENG, META["generated"])
REPORT_STAMP = reporting_stamp("Review", ENG, META["generated"])
ORDER = ["S1", "S2", "S3", "S4", "S5"]
END_TEXT = META["end_text"]                   # 30 Jun 2026
START_TEXT = META["start_text"]               # 1 Jul 2025
BASIS_SHORT = "IFRS as adopted in Bangladesh"


def n(v):
    """1,234,567 / -1,234,567 -- the one number format used in memo and deck (taka, no decimals). Anything that rounds
    to zero prints '0', never '-0'."""
    return "0" if round(v) == 0 else f"{v:,.0f}"


def tk(v):
    """'12,500,000 BDT' -- every figure in prose carries the ISO code (deliverable-templates.md)."""
    return f"{n(v)} {CUR}"


def cr(v):
    """'Tk 1.25 crore' -- a reading aid next to the full figure, never instead of it."""
    return f"Tk {v / 1e7:,.2f} crore"


def result_phrase(v):
    return f"net loss of {tk(-v)}" if round(v) < 0 else f"net profit of {tk(v)}"


def pct(v, dp=1):
    return f"{v * 100:.{dp}f}%"


def qsum(metric, qn):
    return sum(PL[p][metric] for p in Q[qn])


def lfl(cat):
    a, b = m["bud_fy"]["LFL"][cat]
    return a, b, (a / b - 1) if b else 0.0


def mon_year(p):
    return f"{MON[p]} {p[:4]}"


# Headline figures: the exact strings final_qa.py --expect checks in both memo and deck.
HEADLINES = {
    "Revenue": n(FYN["revenue"]),
    "Net profit": n(FYN["net_income"]),
    "Adjusted EBITDA": n(FYN["adj_ebitda"]),
    "Closing cash": n(BS[LAST]["cash"]),
    "Unrestricted cash": n(BS[LAST]["unrestricted_cash"]),
}
