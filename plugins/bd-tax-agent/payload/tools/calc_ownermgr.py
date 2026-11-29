"""Owner-manager planning: salary (or director fee) vs dividend vs retaining profit, and share sale vs asset sale,
for the owner of a Bangladesh private company. See domains/owner_manager_planning.md.

No rates are stored here: company tax comes from calc_corporate (reference/corporate_rates_by_ay.csv), personal
tax from calc_individual / calc_pit / calc_salary (rates_by_assessment_year.json), dividend tax from the s.117 row
of reference/wht_rates_by_section_and_date.csv (same 15% as the Seventh Schedule para 2 rate for individuals),
capital gains from calc_capital_gains.

Law used [V unless marked]:
- A director is an "employee" (ITA s.2(25)(a)) and a directorship is "employment" (s.2(35)(b)): salary, bonus and
  director's fees are all income from employment (s.32), TDS under s.86. For the tax computation salary and a
  director fee are therefore the same alternative.
- Salary is deductible for the company if paid by bank transfer (s.55, salary not by bank inadmissible) and,
  for perquisites, up to the s.55 per-employee cap; cash salary is assumed to be bank-paid here.
- Dividends are paid from post-tax profit (not deductible); individuals pay 15% (Seventh Sch. para 2 as substituted
  by FA 2026; TDS s.117) - start year for AY 2026-27 [verify], see dividends_listed_securities.md.
- The retained-earnings tax (s.22) applies only to listed companies, so a private company may retain profit
  without a charge; a loan or advance to a shareholder out of accumulated profits is a deemed dividend
  (s.2(81)(g)).
Not modelled: net-wealth surcharge, the investment rebate (pass eligible_investment through calc_individual if
needed), turnover-tax governs cases beyond the comparison (the company result is reported as computed).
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

import calc_capital_gains as cg
from calc_common import ay_start, norm_ay, round2
from calc_corporate import company_tax
from calc_individual import individual_tax
from calc_withholding import wht_rate


def dividend_rate_individual(ay):
    """Personal tax rate on a resident individual's dividend for the assessment year (from the s.117 CSV row in
    force on 1 July of the assessment year: 15% for AY 2026-27 onward)."""
    ay = norm_ay(ay)
    return wht_rate("dividend_resident_individual", on=date(ay_start(ay), 7, 1))


def _personal(ay, salary, other_income, eligible_investment):
    sal = {"basic": salary} if salary > 0 else None
    r = individual_tax(ay, salary=sal, other_slab=other_income, eligible_investment=eligible_investment)
    return r["total_tax"]


def extraction_option(ay, profit_before_owner_pay, turnover, salary, dividend, *, category="non_listed_company",
                      bank_transfer_compliant=True, other_personal_income=0.0, eligible_investment=0.0):
    """One way of paying the owner: `salary` (deductible) and `dividend` (from post-tax profit) in the year.
    profit_before_owner_pay: company taxable profit before any owner salary.
    Returns company tax, personal tax, total tax, cash to the owner and cash left in the company."""
    ay = norm_ay(ay)
    if salary < 0 or dividend < 0:
        raise ValueError("salary and dividend cannot be negative")
    taxable = round2(profit_before_owner_pay - salary)
    corp = company_tax(category, ay, taxable, turnover, bank_transfer_compliant)
    post_tax = round2(taxable - corp["liability"])
    if dividend > max(post_tax, 0.0) + 0.005:
        raise ValueError("dividend %s exceeds this year's post-tax profit %s; it needs accumulated profits [verify reserves]"
                         % (format(dividend, ",.2f"), format(post_tax, ",.2f")))
    personal_ex_div = _personal(ay, salary, other_personal_income, eligible_investment)
    personal_base = _personal(ay, 0.0, other_personal_income, eligible_investment)
    div_tax = round2(dividend * dividend_rate_individual(ay))
    personal_on_extraction = round2(personal_ex_div - personal_base + div_tax)
    total = round2(corp["liability"] + personal_on_extraction)
    return {
        "assessment_year": ay, "salary": round2(salary), "dividend": round2(dividend),
        "company_taxable_income": taxable, "company_tax": corp["liability"],
        "turnover_tax_governs": corp["turnover_tax_governs"],
        "personal_tax_on_salary": round2(personal_ex_div - personal_base), "dividend_tax": div_tax,
        "personal_tax_on_extraction": personal_on_extraction, "total_tax": total,
        "cash_to_owner_after_tax": round2(salary + dividend - personal_on_extraction),
        "retained_in_company": round2(post_tax - dividend),
    }


def compare_extraction(ay, profit_before_owner_pay, turnover, owner_cash_need, *, category="non_listed_company",
                       bank_transfer_compliant=True, other_personal_income=0.0, eligible_investment=0.0, step=100_000):
    """Compare ways of giving the owner `owner_cash_need` (gross, before personal tax):
    all salary, all dividend, and the best salary/dividend mix (searched in `step` increments).
    Every option draws the same gross amount, so total tax is comparable. Ranked by total tax."""
    kw = dict(category=category, bank_transfer_compliant=bank_transfer_compliant,
              other_personal_income=other_personal_income, eligible_investment=eligible_investment)
    opts = {"all_salary": extraction_option(ay, profit_before_owner_pay, turnover, owner_cash_need, 0.0, **kw)}
    try:
        opts["all_dividend"] = extraction_option(ay, profit_before_owner_pay, turnover, 0.0, owner_cash_need, **kw)
    except ValueError:
        pass
    best = None
    s = 0.0
    while s <= owner_cash_need + 0.005:
        try:
            o = extraction_option(ay, profit_before_owner_pay, turnover, s, owner_cash_need - s, **kw)
            if best is None or o["total_tax"] < best["total_tax"] - 0.005:
                best = o
        except ValueError:
            pass
        s += step
    if best is not None:
        opts["best_mix"] = best
    ranked = sorted(opts.items(), key=lambda kv: kv[1]["total_tax"])
    return {"options": opts, "ranking": [k for k, _ in ranked], "cheapest": ranked[0][0],
            "note": "Personal side excludes net-wealth surcharge; salary assumed bank-paid; dividend rate start year "
                    "for AY 2026-27 [verify]."}


def share_vs_asset_sale(ay, *, share_price, share_cost, share_face_value, holding_years,
                        asset_price, asset_tax_base, category="non_listed_company"):
    """Owner (resident individual, 100%) selling a private company.
    Share sale: capital gain on non-listed shares (held > 5 years 15%, otherwise slab rates via calc_individual);
      s.134: the transferor pays 15% of (fair value - face value) before RJSC registers the transfer [V text,
      FA 2024]; it is treated here as a payment on account of the gain tax [verify credit].
    Asset sale: the company pays 15% on the capital gain (Seventh Sch. para 1, companies) [V], then distributes the
      net proceeds as a dividend taxed at the individual dividend rate (or on liquidation, s.2(81)(c) - also a
      dividend to the extent of accumulated profits). Balancing charges on depreciable assets and VAT are not
      modelled [verify]."""
    ay = norm_ay(ay)
    g = cg.gain(share_price, share_cost)
    r = cg.capital_gains_tax("individual", "other", g, holding_years)
    if r["add_to_total_income"]:
        share_tax = round2(individual_tax(ay, other_slab=r["add_to_total_income"])["total_tax"])
    else:
        share_tax = r["separate_tax"]
    s134 = round2(max(share_price - share_face_value, 0.0) * 0.15)
    share_net = round2(share_price - max(share_tax, s134))
    company_gain = cg.gain(asset_price, asset_tax_base)
    company_cgt = cg.capital_gains_tax("company", "other", company_gain)["separate_tax"]
    distributable = round2(asset_price - company_cgt)
    div_tax = round2(distributable * dividend_rate_individual(ay))
    return {
        "assessment_year": ay,
        "share_sale": {"gain": round2(g), "capital_gains_tax": round2(share_tax), "s134_collection": s134,
                       "tax_borne": round2(max(share_tax, s134)), "net_to_owner": share_net, "rule": r["rule"]},
        "asset_sale": {"company_gain": round2(company_gain), "company_tax": company_cgt,
                       "distributed": distributable, "dividend_tax": div_tax,
                       "net_to_owner": round2(distributable - div_tax)},
        "better": "share_sale" if share_net >= distributable - div_tax else "asset_sale",
        "note": "Distribution of the whole proceeds as dividend assumed (upper bound: return of paid-up capital is not "
                "a dividend, s.2(81)(d)); s.134 credit treatment, stamp duty and VAT not modelled [verify].",
    }
