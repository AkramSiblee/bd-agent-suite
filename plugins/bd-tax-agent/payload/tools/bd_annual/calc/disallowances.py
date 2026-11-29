"""Automatic s.55 inadmissible amounts (ITA 2023; limits by AY in reference/deduction_limits_by_ay.json).

Intake block "expenses" (all optional; leave out what the client did not give):
  entertainment, promotion (other than advertising), overseas_travel, royalty_technical_fees,
  perquisites_by_employee (list of amounts per employee),
  payments_total_excl_salary_rent_raw_materials, payments_non_bank (part of that total).
Each computed disallowance is an add-back. Do not also add the same amount back by hand in "add_backs".
"""
from calc_common import round2

from .limits import limits_for


def _fmt(x):
    return format(x, ",.2f")


def compute_disallowances(expenses, ay, turnover, profit_before_items):
    """profit_before_items: accounting profit + manual add-backs - manual deductions (before these caps)."""
    e = expenses or {}
    lim = limits_for(ay)
    items, flags = [], []

    def add(code, label, claimed, cap, rule):
        items.append({"code": code, "label": label, "claimed": round2(claimed), "allowed": round2(min(claimed, cap)),
                      "disallowed": round2(max(claimed - cap, 0.0)), "rule": rule})

    if e.get("entertainment"):
        ent = float(e["entertainment"])
        base = max(profit_before_items + ent, 0.0)
        add("s55_entertainment", "Entertainment", ent, base * lim["entertainment_pct_of_income"],
            "s.55: allowed up to %.0f%% of business income before entertainment [V]" % (lim["entertainment_pct_of_income"] * 100))
        flags.append("Entertainment cap base taken as accounting profit after manual adjustments plus the entertainment expense [verify].")
    if e.get("promotion"):
        add("s55_promotion", "Promotional expense (not advertising)", float(e["promotion"]),
            turnover * lim["promotion_pct_of_turnover"],
            "s.55: allowed up to %s%% of turnover [V]" % format(lim["promotion_pct_of_turnover"] * 100, "g"))
    if e.get("overseas_travel"):
        add("s55_overseas_travel", "Overseas travel", float(e["overseas_travel"]),
            turnover * lim["overseas_travel_pct_of_turnover"],
            "s.55: allowed up to %s%% of turnover; the exceptions are not modelled [V]" % format(lim["overseas_travel_pct_of_turnover"] * 100, "g"))
    if e.get("royalty_technical_fees"):
        roy = float(e["royalty_technical_fees"])
        np_base = max(profit_before_items + roy, 0.0)
        cap = min(turnover * lim["royalty_pct_of_turnover"], np_base * lim["royalty_pct_of_net_profit"])
        add("s55_royalty", "Royalty, technical and licence fees", roy, cap,
            "s.55: lower of %.0f%% of turnover or %.0f%% of net profit before the fees (Act 89 of 2026 text) [verify current wording]"
            % (lim["royalty_pct_of_turnover"] * 100, lim["royalty_pct_of_net_profit"] * 100))
    perqs = [float(p) for p in (e.get("perquisites_by_employee") or [])]
    if perqs:
        cap = float(lim["perquisite_cap_per_employee"])
        items.append({"code": "s55_perquisites", "label": "Perquisites above the per-employee cap", "claimed": round2(sum(perqs)),
                      "allowed": round2(sum(min(p, cap) for p in perqs)),
                      "disallowed": round2(sum(max(p - cap, 0.0) for p in perqs)),
                      "rule": "s.55: perquisites above BDT %s per employee; wage-board perquisites excepted [V]" % format(cap, ",.0f")})
    tot, nb = e.get("payments_total_excl_salary_rent_raw_materials"), e.get("payments_non_bank")
    if tot and nb is not None:
        tot, nb = float(tot), float(nb)
        if nb > tot:
            raise ValueError("expenses.payments_non_bank cannot exceed payments_total_excl_salary_rent_raw_materials")
        share = nb / tot
        dis = round2(nb * lim["non_bank_disallow_pct"]) if share > lim["non_bank_payment_share_trigger"] else 0.0
        items.append({"code": "s55_non_bank", "label": "Payments outside banking channels", "claimed": round2(nb),
                      "allowed": round2(nb - dis), "disallowed": dis,
                      "rule": "s.55: if more than %.0f%% of payments (other than salary, rent and raw materials) are not by bank, "
                              "%.0f%% of the non-bank amount is disallowed; share here %.1f%% [V]"
                              % (lim["non_bank_payment_share_trigger"] * 100, lim["non_bank_disallow_pct"] * 100, share * 100)})
    for i in items:
        if i["disallowed"]:
            flags.append("%s: BDT %s added back (%s)." % (i["label"], _fmt(i["disallowed"]), i["rule"]))
    return {"items": items, "total_disallowed": round2(sum(i["disallowed"] for i in items)), "flags": flags,
            "limits_source": lim["source"], "limits_tag": lim["tag"]}
