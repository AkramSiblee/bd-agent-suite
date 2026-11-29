"""Firms, AOPs, HUFs, trusts, funds and NGOs: entity-level tax, partner share allocation, partner average-rate
relief, trust and NGO computations, audit/return requirements.

Law (Income Tax Act 2023, NBR Authentic English Text current to FA 2024, unless stated) [V]:
  - s.187: a firm/AOP is assessed on its total income first; the after-tax income is then distributed
    proportionately among the partners/members.
  - s.31(1)(a): a partner's/member's share in the income of the firm/AOP is included in their total income.
  - s.80: no tax at the average rate on that share: T = A x (B / C), where A = tax on total income (including
    the share), B = share of income from the firm/AOP, C = total income including the share.
  - Rates: reference/corporate_rates_by_ay.csv row trust_aop_firm (FA 2026 Sch.2: 27.5%, no bank-transfer
    reduction, AY 2026-27 to 2030-31) [V]; AY 2025-26 (FA 2024 Sch.3): trusts/funds/AOPs 27.5% / 25% with
    bank transfers, partnership FIRMS and HUFs on the individual slab table [V].
  - HUF: individual slab table (FA 2026 Sch.2 Part 1) [V]; Sixth Schedule Part 1 para 16: sums received by a
    member out of family income are excluded [V].
  - Trusts: s.2(38) definition; Sixth Schedule Part 1 para 11 (house property held under charitable/religious
    trust), para 12 (donations to approved religious/charitable institutions spent on their purposes), para 15
    (a beneficiary's share of trust/fund income already taxed in the trust) [V].
  - NGOs: ITA s.2(31) as substituted by FA 2026 treats NGOs registered with the NGO Affairs Bureau or the MRA
    as a "company" [V]; Sixth Schedule para 12 (donations spent) and para 13 (MRA microcredit service charge
    revolved in microcredit, conditions as replaced by Act 89 of 2026) [V].
  - s.73 audit/certification thresholds: see audit_requirement().
Arithmetic only; the entity's total income is taken as given (compute business income with the other tools).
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

from calc_common import ay_start, norm_ay, round2
import calc_pit as pit
from calc_corporate import company_rate, rate_row

ENTITY_TYPES = ("firm", "aop", "trust", "fund", "ajp", "huf")


def _fmt(x):
    return format(x, ",.2f")


def entity_tax(entity_type, ay, total_income, bank_transfer_compliant=False):
    """Tax on the total income of a firm, AOP, trust, fund, artificial juridical person or HUF.
    Returns {"tax", "rate" (None for slab), "basis", "tag", "flags"}."""
    ay = norm_ay(ay)
    if entity_type not in ENTITY_TYPES:
        raise ValueError("entity_type must be one of %s" % ", ".join(ENTITY_TYPES))
    ti = max(float(total_income), 0.0)
    flags = []
    slab = entity_type == "huf" or (entity_type == "firm" and ay_start(ay) <= 2025)
    if slab:
        tax = pit.slab_tax(ay, ti, "general")
        basis = "individual slab table (%s)" % ("HUF" if entity_type == "huf" else "partnership firms, AY 2025-26 only")
        flags.append("Slab table with the general tax-free threshold; minimum tax for a %s is not applied here [verify]." % entity_type)
        return {"assessment_year": ay, "entity_type": entity_type, "total_income": round2(ti), "rate": None,
                "tax": tax, "basis": basis, "tag": "[V] slab table; threshold/minimum tax for this entity [verify]",
                "flags": flags}
    row = rate_row("trust_aop_firm", ay)
    rate = company_rate("trust_aop_firm", ay, bank_transfer_compliant)
    if bank_transfer_compliant and float(row["rate_bank_transfer"]) == float(row["rate_standard"]):
        flags.append("No bank-transfer reduction for firms, AOPs or trusts in AY %s (FA 2026 Sch.2) [V]." % ay)
    return {"assessment_year": ay, "entity_type": entity_type, "total_income": round2(ti), "rate": rate,
            "tax": round2(ti * rate), "basis": "flat rate, row trust_aop_firm (%s)" % row["source"], "tag": row["tag"],
            "flags": flags}


def allocate_after_tax_income(total_income, tax, shares):
    """s.187(b): distribute the after-tax income proportionately. shares = {partner: ratio} (any scale).
    Returns {partner: amount}; the last partner takes the rounding difference."""
    if not shares:
        raise ValueError("shares must name at least one partner/member")
    tot = float(sum(shares.values()))
    if tot <= 0 or any(v < 0 for v in shares.values()):
        raise ValueError("share ratios must be positive")
    after_tax = round2(float(total_income) - float(tax))
    out, run = {}, 0.0
    names = list(shares)
    for n in names[:-1]:
        out[n] = round2(after_tax * shares[n] / tot)
        run += out[n]
    out[names[-1]] = round2(after_tax - run)
    return out


def partner_tax_with_average_rate_relief(ay, other_income, share_of_firm_income, category="general",
                                         eligible_investment=0.0, location="elsewhere"):
    """s.80 average-rate relief for a partner/member (individual). A = tax on total income C (after the
    investment rebate and minimum tax, via calc_pit.income_tax); T = A x B / C is not payable.
    Convention [verify]: B is the share as allocated under s.187(b) (after-tax share); surcharge and the
    filing window are left to calc_individual."""
    ay = norm_ay(ay)
    b = max(float(share_of_firm_income), 0.0)
    c = round2(float(other_income) + b)
    a = pit.income_tax(ay, c, category, eligible_investment=eligible_investment, location=location)["income_tax"]
    relief = round2(a * b / c) if c > 0 else 0.0
    return {"assessment_year": ay, "total_income_C": c, "share_B": round2(b), "tax_on_total_A": a,
            "average_rate": round2(a / c * 100) / 100 if c else 0.0, "average_rate_relief_T": relief,
            "tax_payable": round2(a - relief),
            "tag": "[V] s.31(1)(a), s.80 formula; B = after-tax share and minimum-tax interaction [verify]"}


def firm_computation(ay, total_income, shares, entity_type="firm", bank_transfer_compliant=False, partner_other_income=None):
    """One call: entity tax, after-tax allocation and, if partner_other_income {partner: other income} is
    given, each individual partner's tax with s.80 relief."""
    et = entity_tax(entity_type, ay, total_income, bank_transfer_compliant)
    alloc = allocate_after_tax_income(et["total_income"], et["tax"], shares)
    partners = {}
    for p, amt in alloc.items():
        row = {"share_after_tax": amt}
        if partner_other_income is not None and p in partner_other_income:
            row["personal"] = partner_tax_with_average_rate_relief(ay, partner_other_income[p], amt)
        partners[p] = row
    return {"entity": et, "allocation": alloc, "partners": partners,
            "combined_tax": round2(et["tax"] + sum(r["personal"]["tax_payable"] for r in partners.values() if "personal" in r))}


def trust_tax(ay, gross_income, charitable_house_property_applied=0.0, donations_spent_by_approved_institution=0.0,
              bank_transfer_compliant=False):
    """Trust/fund: exclude Sixth Schedule para 11 and para 12 amounts (conditions must be met), tax the rest
    at the trust_aop_firm rate. Beneficiaries exclude their share of taxed trust income (para 15)."""
    excl = round2(float(charitable_house_property_applied) + float(donations_spent_by_approved_institution))
    taxable = round2(max(float(gross_income) - excl, 0.0))
    et = entity_tax("trust", ay, taxable, bank_transfer_compliant)
    et.update({"gross_income": round2(float(gross_income)), "excluded_sixth_schedule": excl, "taxable_income": taxable})
    et["flags"].append("Para 11 needs the property held wholly for charitable/religious purposes and the income applied "
                       "(or accumulated up to 10 years in Government securities etc.); para 12 needs approval and spending "
                       "on the purpose [V]. A beneficiary's share of this taxed income is excluded (para 15) [V].")
    return et


def ngo_tax(ay, total_income, donations_spent=0.0, microcredit_service_charge_revolved=0.0, bank_transfer_compliant=False):
    """NGO registered with the NGO Affairs Bureau or MRA: taxed as a "company" (s.2(31) as substituted by FA 2026)
    at the "any other company" rate, after the Sixth Schedule para 12 and para 13 exclusions [V]. Before AY 2026-27
    the NGO is treated as an AOP/trust at the trust_aop_firm rate [verify]."""
    ay = norm_ay(ay)
    excl = round2(float(donations_spent) + float(microcredit_service_charge_revolved))
    taxable = round2(max(float(total_income) - excl, 0.0))
    flags = []
    if ay_start(ay) >= 2026:
        cat = "non_listed_company"
        flags.append("FA 2026 s.2(31): an NGO registered with the NGO Affairs Bureau or MRA is a 'company' [V]; whether the 25% "
                     "bank-transfer rate is open to it is [verify].")
    else:
        cat = "trust_aop_firm"
        flags.append("Before the FA 2026 'company' definition the NGO is treated here as an AOP/trust [verify].")
    rate = company_rate(cat, ay, bank_transfer_compliant)
    flags.append("Turnover tax (s.163) on an NGO's gross receipts is not computed here [verify].")
    return {"assessment_year": ay, "category": cat, "total_income": round2(float(total_income)),
            "excluded_sixth_schedule": excl, "taxable_income": taxable, "rate": rate,
            "tax": round2(taxable * rate), "flags": flags,
            "tag": "[V] rates and Sixth Schedule paras 12-13; category before AY 2026-27 [verify]"}


def audit_requirement(ay, entity_type, turnover, capital=0.0, long_term_contracts=False):
    """s.73: what must accompany the return of a non-individual other than a company.
    AY 2026-27 onward (FA 2026 substitution, start year [verify]): audited statements for firms/AOP/HUF/AJP with
    turnover over BDT 10 crore or capital over BDT 5 crore, or with long-term contract income; a computation
    sheet certified by a CA, CMA or income tax practitioner for all firms/AOP/HUF/AJP otherwise [V].
    AY 2025-26 (FA 2024 / Act 89 text): audited statements for all non-individuals except firms, trusts, AOPs,
    foundations, societies and cooperatives with gross receipts up to BDT 5 crore [V]."""
    ay = norm_ay(ay)
    if ay_start(ay) >= 2026:
        audited = long_term_contracts or turnover > 100_000_000 or capital > 50_000_000
        need = "audited financial statements (ISA, by a chartered accountant)" if audited else \
            "income computation sheet certified by a CA, CMA or income tax practitioner"
        rule = "s.73 as substituted by FA 2026 [V text; start year verify]"
        if entity_type in ("trust", "fund"):
            rule += "; trusts and funds read as artificial juridical persons (s.2(69)) [verify]"
    else:
        small = entity_type in ("firm", "trust", "aop") and turnover <= 50_000_000
        need = "no audit requirement (gross receipts up to BDT 5 crore)" if small else "audited financial statements"
        rule = "s.73 proviso (FA 2024 text, Act 89 version) [V]"
    return {"assessment_year": ay, "entity_type": entity_type, "requirement": need, "rule": rule,
            "return_form": "IT-11CHA (2023) for firms, AOPs, trusts and other non-company taxpayers [V]"}
