"""VAT: output/input, proportionate input tax credit, turnover tax, regime selector.
All rates [S] (PwC). Standard rate 15%; turnover tax 4% in the BDT 3m-5m band; registration above BDT 5m."""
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

from calc_common import load_rates, round2


def vat_on(amount, rate=None):
    r = load_rates()["vat"]["standard_rate"] if rate is None else rate
    return round2(amount * r)


def regime_for_turnover(annual_turnover):
    v = load_rates()["vat"]
    if annual_turnover > v["registration_threshold"]:
        return "standard_vat_registration"
    if annual_turnover > v["enlistment_threshold"]:
        return "turnover_tax"
    return "below_enlistment_threshold"


def proportionate_itc(input_vat, taxable_sales, exempt_sales):
    """Input VAT attributable to taxable supplies where inputs are common to taxable and
    exempt supplies (VAT & SD Act 2012 s.46(1)-type apportionment [S, verify])."""
    total = taxable_sales + exempt_sales
    if total <= 0:
        return 0.0
    return round2(input_vat * taxable_sales / total)


def net_vat(taxable_sales, input_vat, exempt_sales=0.0, vds_credit=0.0, rate=None):
    out = vat_on(taxable_sales, rate)
    itc = proportionate_itc(input_vat, taxable_sales, exempt_sales)
    net = round2(out - itc - vds_credit)
    return {"output_vat": out, "itc_allowed": itc, "itc_disallowed": round2(input_vat - itc),
            "vds_credit": vds_credit, "net_vat_payable": net if net > 0 else 0.0,
            "carry_forward": round2(-net) if net < 0 else 0.0}


def turnover_tax_payable(turnover, rate=None):
    r = load_rates()["vat"]["turnover_tax_rate"] if rate is None else rate
    return round2(turnover * r)


def compare_vat_vs_turnover(taxable_sales, input_vat):
    """Quick alternatives table for a business in the band where both are arguable."""
    return {"standard_vat": net_vat(taxable_sales, input_vat)["net_vat_payable"],
            "turnover_tax": turnover_tax_payable(taxable_sales)}


# --- VAT deducted at source (VDS) – Rules 2025 (SRO 182/2025) as amended by SRO 140/2026 [V] ---
VDS_EXCLUSIONS = {
    "manufacturer_6_3": "rule 5(ka): manufacturer supplies goods at 15%/reduced/specific rate on Mushak 6.3",
    "trader_6_3_15pct": "rule 5(kha): trader supplies goods on 6.3 stating 15% (with return-filing certificate)",
    "unlisted_service_6_3": "rule 5(ga): service not in the rule 3(1) table, supplied on 6.3",
    "utility_bill": "rule 5(gha): fuel oil, gas, WASA water, electricity, telephone, mobile bills",
    "first_schedule_exempt": "rule 5(uma): First Schedule exempt supply",
    "zero_rated": "rule 5(cha): zero-rated supply under s.21",
    "efd_sdc_pos_invoice": "rule 5(jha): EFD/SDC/PKI/POS fiscal receipt showing recipient name and BIN",
    "local_medicine_from_trader": "rule 5(ña): domestic medicine bought from a trader",
    "registered_startup": "rule 5(ṭa) (SRO 140/2026, from 1 Jul 2026) and SRO 147/2026 para 4",
}


def vds_rate(service_code, condition=None, on_date="2026-07-01"):
    """VDS rate (%) for a rule 3(1) service code. condition picks a sub-row (substring match) where a code
    has several rows. Returns None if the code is not in the table (then rule 5(ga) may apply)."""
    from calc_common import load_csv
    rows = [r for r in load_csv("vds_rates_2025.csv")
            if r["service_code"] == service_code and r["effective_from"] <= on_date]
    if not rows:
        return None
    if len(rows) > 1:
        if condition is None:
            raise ValueError(f"{service_code} has several rows; pass condition: "
                             + "; ".join(r["service"] + " " + r["condition"] for r in rows))
        rows = [r for r in rows if condition.lower() in (r["service"] + " " + r["condition"]).lower()]
        if len(rows) != 1:
            raise ValueError("condition did not select exactly one row")
    return float(rows[0]["vds_rate_pct"])


def vds_amount(vat_inclusive_or_value, service_code, condition=None, on_date="2026-07-01", exclusion=None):
    """VDS on a payment (applied to the value as stated on the invoice). exclusion: a VDS_EXCLUSIONS key."""
    if exclusion:
        if exclusion not in VDS_EXCLUSIONS:
            raise ValueError("unknown exclusion")
        return {"vds": 0.0, "rule": VDS_EXCLUSIONS[exclusion]}
    rate = vds_rate(service_code, condition, on_date)
    if rate is None:
        return {"vds": 0.0, "rule": "code not in rule 3(1) table – no VDS if supplied on Mushak 6.3 (rule 5(ga))"}
    return {"vds": round2(vat_inclusive_or_value * rate / 100.0), "rate_pct": rate, "rule": "VDS Rules 2025 rule 3(1)"}


def trader_stage_vat(sales_value, goods="general"):
    """Reduced VAT at the trader stage – VAT & SD Act Third Schedule para 3 as amended by Act 77 of 2026
    (from 9 Jan 2025) [V]: general goods 7.5%; medicines 3%; diesel, kerosene, octane, petrol, furnace oil 2%.
    (Registered traders may instead charge 15% with input credit.)"""
    rates = {"general": 0.075, "medicine": 0.03, "fuel": 0.02}
    if goods not in rates:
        raise ValueError("goods must be general, medicine or fuel")
    return round2(sales_value * rates[goods])
