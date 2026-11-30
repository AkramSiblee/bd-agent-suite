"""Shared by the memo and deck builders: load model.json and format figures identically in both, so the
Phase 8 cross-document check compares like with like."""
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
PROJECT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))  # project root
sys.path.insert(0, os.path.join(PROJECT, "scripts"))
sys.path.insert(0, os.path.join(PROJECT, "scripts", "report"))
import brlib  # noqa: E402,F401
from stamp import firm_profile, reporting_stamp, stamp  # noqa: E402,F401

m = json.load(open(os.path.join(HERE, "model.json"), encoding="utf-8"))
META, P, Q, MON = m["meta"], m["periods"], m["quarters"], m["mon"]
FYN, KPI, PL, BS, CF = m["fyn"], m["kpi"], m["con_pl"], m["con_bs"], m["cf"]
CUR = META["currency"]
DEC, JAN = P[-1], P[0]
FYL = f"FY{META['fy']}"
ENG = META["period_label"]
ENG_ROOT = brlib.engagement_dir(ENG, create=True)          # <outputs>/<period>/ (design spec 4.1)
REVIEW_DIR = brlib.engagement_dir(ENG, "Review", create=True)
WORKBOOK = f"{ENG}_Review_Model_{CUR}.xlsx"
PROFILE = firm_profile()
REVIEW_STAMP = stamp("Review", ENG, META["generated"])
REPORT_STAMP = reporting_stamp("Review", ENG, META["generated"])
ORDER = ["S1", "S2", "S3", "S4", "S5"]


def n(v):
    """1,234,567 / -1,234,567 -- the one number format used in memo and deck. Anything that rounds to zero prints
    '0', never '-0' (a zero one-time-items quarter shown as a negative)."""
    return "0" if round(v) == 0 else f"{v:,.0f}"


def usd(v):
    return f"{n(v)} {CUR}"


def result_phrase(v):
    """'net loss of 460,133 USD' / 'net income of 1,234 USD' -- the word carries the sign, never 'loss of -460,133'."""
    return f"net loss of {usd(-v)}" if round(v) < 0 else f"net income of {usd(v)}"


def musd(v):
    return f"{v / 1e6:,.2f}m {CUR}"


def pct(v, dp=1):
    return f"{v * 100:.{dp}f}%"


def qsum(metric, qn):
    return sum(PL[p][metric] for p in Q[qn])


def gm_ex_hw(ps):
    rev = sum(PL[p]["revenue"] - PL[p]["rev_hw"] for p in ps)
    gp = sum(PL[p]["gross_profit"] - (PL[p]["rev_hw"] - PL[p]["cogs_hw"]) for p in ps)
    return gp / rev


def lfl(cat):
    a, b = m["bud_fy"]["LFL"][cat]
    return a, b, a / b - 1


# Headline figures: the exact strings final_qa.py --expect checks in both memo and deck.
HEADLINES = {
    "Revenue": n(FYN["revenue"]),
    "Net income": n(FYN["net_income"]),
    "Adjusted EBITDA": n(FYN["adj_ebitda"]),
    "Ending cash": n(BS[DEC]["cash"]),
    "Unrestricted cash": n(BS[DEC]["unrestricted_cash"]),
}
