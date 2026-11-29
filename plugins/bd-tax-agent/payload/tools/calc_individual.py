"""Combined individual income tax computation – all heads in one place [V rules, combination conventions noted].

Builds on the existing calculators so rates live in one place:
- employment income: calc_salary.employment_income (exempt cap, car benefit by year);
- capital gains: calc_capital_gains.capital_gains_tax (separate 15%/5% rates, listed-share exemption,
  gains on assets held <= 5 years added to slab income);
- slab tax, investment rebate, minimum tax, filing-window adjustment: calc_pit.income_tax;
- net-wealth surcharge: calc_pit.surcharge_rate; environmental surcharge on extra cars:
  calc_pit.environmental_surcharge.

Conventions [verify where tagged]:
- Slab income = taxable employment income + house property + business + agricultural (after the Sixth
  Schedule exemption, which the caller applies) + other slab income + capital gains taxed at slab rates.
- The investment rebate's 3% test uses slab income only – confirmed: the rebate base excludes exempt income,
  income at reduced rates, firm/AOP share income and final-tax income (NBR Nirdeshika 2026-27 p.58) [V].
- Separately taxed capital gains are added after the slab computation; the net-wealth surcharge is
  applied to slab tax only – confirmed: it is charged on the amount computed at the Finance Act 2026
  Sch.2 Anuchhed ka/kha/ga rates, excluding environmental surcharge (Nirdeshika 2026-27 p.71) [V];
  surcharge_on_separate_tax=True is kept only for comparison.
- The filing-window rebate/charge applies to slab tax (calc_pit) [verify whether s.173(2) tax payable
  includes separate-rate tax].
- Final-tax sources are NOT added to slab income: pass them in final_tax_income/final_tax_paid. From tax
  year 2026-27 (new s.163) only ss.138-139 and non-filers are final: savings-certificate and bank interest
  go into slab income with the TDS as a credit (Nirdeshika 2026-27 example 18) [V]. Under Act 89 (tax year
  2025-26) s.105 savings-certificate profit was final for individuals.
- Official worked examples reproduced in tests/test_nirdeshika_examples.py.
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

from calc_common import round2
import calc_capital_gains as cg
import calc_pit as pit
import calc_salary as sal


def individual_tax(ay, *, salary=None, house_property=0.0, business=0.0, agricultural=0.0, other_slab=0.0,
                   capital_gains=(), eligible_investment=0.0, category="general",
                   parent_of_disabled_child=False, new_taxpayer=False, location="elsewhere",
                   net_wealth=0.0, wealth_surcharge_trigger=False, cars_cc=(), filing_date=None,
                   tds_paid=0.0, advance_tax_paid=0.0, final_tax_income=0.0, final_tax_paid=0.0,
                   surcharge_on_separate_tax=False):
    """salary: dict of calc_salary.employment_income kwargs (basic, allowances, bonus, cars_cc, ...).
    capital_gains: iterable of dicts {asset: listed_security|personal_gold|other, gain, holding_years,
    sponsor_shares}. cars_cc: engine sizes of all cars owned (environmental surcharge).
    Returns a step-by-step dict."""
    steps = {}
    emp = sal.employment_income(ay, **salary) if salary else None
    emp_taxable = emp["taxable_employment_income"] if emp else 0.0
    steps["employment"] = emp

    cg_rows, cg_separate, cg_to_slab, cg_exempt = [], 0.0, 0.0, 0.0
    for item in capital_gains:
        r = cg.capital_gains_tax("individual", item["asset"], item["gain"], item.get("holding_years"),
                                 item.get("sponsor_shares", False))
        cg_rows.append(r)
        cg_separate += r["separate_tax"]
        cg_to_slab += r["add_to_total_income"]
        cg_exempt += r["exempt"]
    steps["capital_gains"] = cg_rows

    slab_income = round2(emp_taxable + house_property + business + agricultural + other_slab + cg_to_slab)
    base = pit.income_tax(ay, slab_income, category, parent_of_disabled_child, eligible_investment,
                          new_taxpayer, 0.0, filing_date, location)
    steps["slab"] = base
    slab_tax_after_filing = round2(base["income_tax"] + base["filing_adjustment"])

    rate = pit.surcharge_rate(net_wealth, wealth_surcharge_trigger)
    surcharge_base = slab_tax_after_filing + (cg_separate if surcharge_on_separate_tax else 0.0)
    surcharge = round2(surcharge_base * rate) if rate else 0.0
    env = pit.environmental_surcharge(cars_cc) if len(cars_cc) > 1 else 0

    total = round2(slab_tax_after_filing + cg_separate + surcharge + env)
    credits = round2(tds_paid + advance_tax_paid)
    return {
        "assessment_year": base["assessment_year"],
        "slab_income": slab_income,
        "capital_gains_exempt": round2(cg_exempt),
        "slab_tax_after_rebate_and_minimum": base["income_tax"],
        "rebate": base["rebate"],
        "minimum_tax_applied": base["minimum_tax_applied"],
        "filing_adjustment": base["filing_adjustment"],
        "capital_gains_separate_tax": round2(cg_separate),
        "net_wealth_surcharge_rate": rate,
        "net_wealth_surcharge": surcharge,
        "environmental_surcharge": env,
        "total_tax": total,
        "credits_tds_and_advance": credits,
        "balance_payable": round2(max(total - credits, 0.0)),
        "refundable_or_carry_forward": round2(max(credits - total, 0.0)),
        "final_tax_income_not_in_slab": round2(final_tax_income),
        "final_tax_already_paid": round2(final_tax_paid),
        "steps": steps,
        "tag": "[V] rates and conventions (NBR Nirdeshika 2026-27); filing adjustment on slab tax only [verify]",
    }
