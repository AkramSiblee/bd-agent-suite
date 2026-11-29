"""Personal income tax: slabs, category thresholds, rebate, minimum tax, surcharge, filing window.

Source tags: see reference/rates_by_assessment_year.json. AY 2026-27 to 2030-31 slabs, thresholds,
minimum tax and surcharge are [V] (Finance Act 2026 Sch.2, gazette 30 Jun 2026); rebate parameters [S].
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
            bd_licence.require("bd-tax-agent")
            return
    _s.stderr.write("LICENCE: the BD Agent Suite licence check is missing. Reinstall the agent.\n")
    raise SystemExit(3)


_bd_licence_check()
del _bd_licence_check
# --- end of licence check ---

from datetime import date

from calc_common import load_rates, norm_ay, round2

CATEGORIES = ("general", "woman_or_age65", "disabled_or_third_gender", "war_wounded_ff")


def _block(ay):
    ay = norm_ay(ay)
    blk = load_rates()["individual"].get("AY" + ay)
    if blk is None or blk.get("slabs") is None:
        raise ValueError("No verified individual rate block for AY %s [verify]; add it from the Act first" % ay)
    return ay, blk


def threshold(ay, category="general", parent_of_disabled_child=False):
    ay, blk = _block(ay)
    t = blk["thresholds"][category]
    if parent_of_disabled_child:
        t += blk.get("parent_of_disabled_child_addon", 0)
    return t


def slab_tax(ay, taxable_income, category="general", parent_of_disabled_child=False):
    """Tax on taxable income from the slab table after the nil band (threshold)."""
    ay, blk = _block(ay)
    left = max(taxable_income - threshold(ay, category, parent_of_disabled_child), 0.0)
    tax = 0.0
    for width, rate in blk["slabs"]:
        if left <= 0:
            break
        part = left if width is None else min(left, width)
        tax += part * rate
        left -= part
    return round2(tax)


def investment_rebate(ay, taxable_income, eligible_investment, gross_tax):
    ay, blk = _block(ay)
    r = blk["rebate"]
    amt = min(r["pct_taxable_income"] * taxable_income,
              r["pct_investment"] * eligible_investment,
              r["cap"])
    return round2(min(max(amt, 0.0), gross_tax))


def surcharge_rate(net_wealth, extra_trigger=False):
    """Net-wealth surcharge rate on tax [V]: Finance Act 2026 Sch.2 Part 2 (AY2026-27 to 2030-31).
    extra_trigger = more than one motor car in own name, or a house over 8,000 sq ft: these
    attract the 10% rate even when net wealth is BDT 4 crore or less."""
    blk = load_rates()["surcharge_net_wealth"]
    for s in blk["slabs"]:
        if net_wealth > s["over"] and (s["up_to"] is None or net_wealth <= s["up_to"]):
            return s["rate_on_tax"]
    return blk.get("other_triggers_rate", 0.10) if extra_trigger else 0.0


def environmental_surcharge(engine_cc_list):
    """Environmental surcharge for an individual owning more than one car [V] (Sch.2 Part 3).
    The car with the lowest charge is exempt; every other car pays by engine cc."""
    table = load_rates()["environmental_surcharge_cars"]["bdt_per_car"]

    def charge(cc):
        for row in table:
            if row["cc_up_to"] is None or cc <= row["cc_up_to"]:
                return row["bdt"]
    charges = sorted(charge(cc) for cc in engine_cc_list)
    return sum(charges[1:]) if len(charges) > 1 else 0


def filing_adjustment(tax, filing_date):
    """Return (kind, amount). Windows from 1 July of the assessment year [S]."""
    if tax <= 0 or filing_date is None:
        return "none", 0.0
    wins = load_rates()["filing_windows_individual"]["windows"]
    key = "%02d-%02d" % (filing_date.month, filing_date.day)
    for w in wins:
        if w["from"] <= key <= w["to"]:
            if w["type"] == "rebate":
                return "rebate", -round2(min(tax * w["pct"], w["cap"]))
            if w["type"] == "additional":
                return "additional", round2(max(tax * w["pct"], w.get("min", 0)))
            return "neutral", 0.0
    return "none", 0.0


def income_tax(ay, taxable_income, category="general", parent_of_disabled_child=False,
               eligible_investment=0.0, new_taxpayer=False, net_wealth=0.0,
               filing_date=None, location="elsewhere"):
    """Full individual computation. Assumptions [verify]: minimum tax applies when taxable
    income exceeds the threshold and tax after rebate is lower; surcharge is a percentage of
    income tax payable; the filing-window percentage applies to income tax after rebate and
    minimum tax, before surcharge."""
    ay, blk = _block(ay)
    thr = threshold(ay, category, parent_of_disabled_child)
    gross = slab_tax(ay, taxable_income, category, parent_of_disabled_child)
    rebate = investment_rebate(ay, taxable_income, eligible_investment, gross)
    after_rebate = round2(gross - rebate)
    mt = blk["minimum_tax"]
    # AY 2025-26 minimum tax varies by location (FA 2024 Sch.3): dhaka_ctg_city_corp / other_city_corp / elsewhere
    if new_taxpayer and "new_taxpayer" in mt:
        min_tax = mt["new_taxpayer"]
    else:
        min_tax = mt.get("standard", mt.get(location, mt.get("elsewhere")))
    minimum_applied = taxable_income > thr and after_rebate < min_tax
    tax = round2(min_tax if minimum_applied else after_rebate)
    kind, adj = filing_adjustment(tax, filing_date)
    tax_after_filing = round2(tax + adj)
    rate = surcharge_rate(net_wealth)
    surcharge = round2(tax_after_filing * rate) if rate else 0.0
    return {
        "assessment_year": ay, "threshold": thr, "gross_slab_tax": gross, "rebate": rebate,
        "tax_after_rebate": after_rebate, "minimum_tax_applied": minimum_applied,
        "income_tax": tax, "filing_adjustment_kind": kind, "filing_adjustment": adj,
        "surcharge_rate": rate or 0.0, "surcharge": surcharge,
        "total_payable": round2(tax_after_filing + surcharge),
        "tag": blk["tag"],
    }


def marginal_rate(ay, taxable_income, category="general", parent_of_disabled_child=False):
    ay, blk = _block(ay)
    left = taxable_income - threshold(ay, category, parent_of_disabled_child)
    if left <= 0:
        return 0.0
    for width, rate in blk["slabs"]:
        if width is None or left <= width:
            return rate
        left -= width
    return blk["slabs"][-1][1]
