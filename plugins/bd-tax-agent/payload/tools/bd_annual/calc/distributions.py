"""Listed-company distribution taxes (ITA 2023 ss.22-23 as substituted by FA 2026) [V].
Not for banks, insurers, leasing or finance companies (their categories are excluded).
  s.22: cash dividend below 30% of post-tax net profit -> 10% of (30% x post-tax profit - dividend distributed).
  s.23: stock dividend above the cash dividend, or only a stock dividend -> 10% of the stock dividend.
Applied from AY 2026-27 (the FA 2026 version) [verify start year]."""
from calc_common import ay_start, round2

LISTED = ("listed_ge10pct_float", "listed_lt10pct_float")


def _fmt(x):
    return format(x, ",.2f")


def compute_distribution_taxes(category, ay, dividends):
    d = dividends or {}
    out = {"retained_earnings_tax": 0.0, "stock_dividend_tax": 0.0, "flags": []}
    if category not in LISTED or not d:
        return out
    if ay_start(ay) < 2026:
        out["flags"].append("ss.22-23 before AY 2026-27 used the Act 89 version (10% on transfers above 70% of post-tax profit "
                            "to reserves); not modelled [verify].")
        return out
    ptp = float(d.get("post_tax_profit") or 0.0)
    cash = float(d.get("cash_dividend") or 0.0)
    stock = float(d.get("stock_dividend") or 0.0)
    need = 0.30 * max(ptp, 0.0)
    if cash < need:
        out["retained_earnings_tax"] = round2(0.10 * (need - cash))
        out["flags"].append("Cash dividend BDT %s is below 30%% of post-tax profit (BDT %s): s.22 tax at 10%% of the shortfall = BDT %s [V]."
                            % (_fmt(cash), _fmt(need), _fmt(out["retained_earnings_tax"])))
    if stock > 0 and stock > cash:
        out["stock_dividend_tax"] = round2(0.10 * stock)
        out["flags"].append("Stock dividend BDT %s exceeds the cash dividend: s.23 tax at 10%% of the stock dividend = BDT %s [V]."
                            % (_fmt(stock), _fmt(out["stock_dividend_tax"])))
    return out
