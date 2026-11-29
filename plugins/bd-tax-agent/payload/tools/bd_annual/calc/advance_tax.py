"""Advance-tax instalments for the NEXT income year (ITA 2023 ss.154-155) [V].

Payable when total income of the latest income year exceeds BDT 10 lakh. Amount = tax on last year's total
income at the current rates, less TDS/TCS and advance tax paid; 4 equal instalments on 15 September,
15 December, 15 March and 15 June (next working day if a holiday). The estimate here uses this year's tax
liability less this year's source-tax credit as the proxy for next year's TDS [verify convention]; a lower
estimate may be filed with the DCT (s.155(5)).
"""
from datetime import date

from calc_common import round2

THRESHOLD = 1_000_000


def instalment_plan(total_income, tax, source_tax_credit, income_year_end):
    if total_income <= THRESHOLD:
        return {"required": False, "estimate": 0.0, "instalments": []}
    est = round2(max(tax - source_tax_credit, 0.0))
    y = income_year_end.year  # the next income year starts on the day after this one ends
    dates = [date(y, 9, 15), date(y, 12, 15), date(y + 1, 3, 15), date(y + 1, 6, 15)]
    each = round2(est / 4)
    inst = [{"due": d.isoformat(), "amount": each} for d in dates]
    inst[-1]["amount"] = round2(est - each * 3)
    return {"required": True, "estimate": est, "instalments": inst}
