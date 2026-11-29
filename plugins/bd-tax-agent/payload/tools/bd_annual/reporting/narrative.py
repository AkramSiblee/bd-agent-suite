"""The recommendations number-check. Claude writes recommendations.md after reading the engine's results; the
prose never computes a number. Every BDT figure in it must be one of allowed_figures(), which come straight from
the engine results. check_recommendations() returns the untraceable figures; the report is not built while any
remain (CLI exit code 2): fix the prose, never the number."""
import re

FIG_KEYS = ["turnover", "accounting_profit", "add_backs", "deductions", "accounting_depreciation", "tax_depreciation",
            "s55_disallowed", "income_before_losses", "losses_set_off", "taxable_income", "normal_tax", "turnover_tax",
            "liability", "turnover_tax_bf_used", "income_tax", "tobacco_surcharge", "retained_earnings_tax",
            "stock_dividend_tax", "total_tax", "excess_turnover_tax_carried_forward", "turnover_tax_cf", "credits",
            "filing_adjustment", "balance_payable", "refund_or_carry_forward", "bank_transfer_saving_vs_standard",
            "potential_bank_transfer_saving", "losses_carried_forward", "advance_tax_next_year"]

LABELS = {"turnover": "Gross receipts (turnover)", "accounting_profit": "Accounting profit",
          "add_backs": "Manual add-backs", "deductions": "Manual deductions",
          "accounting_depreciation": "Accounting depreciation added back", "tax_depreciation": "Tax depreciation (Third Schedule)",
          "s55_disallowed": "s.55 inadmissible expenses added back", "income_before_losses": "Income before loss set-off",
          "losses_set_off": "Brought-forward losses set off (s.70)", "taxable_income": "Taxable income",
          "normal_tax": "Tax at the company rate", "turnover_tax": "Turnover tax (s.163(6))",
          "liability": "Higher of the two", "turnover_tax_bf_used": "Excess turnover tax brought forward, used",
          "income_tax": "Income tax", "tobacco_surcharge": "Tobacco surcharge (2.5%)",
          "retained_earnings_tax": "s.22 retained-earnings tax", "stock_dividend_tax": "s.23 stock-dividend tax",
          "total_tax": "Total tax", "excess_turnover_tax_carried_forward": "Excess turnover tax this year",
          "turnover_tax_cf": "Excess turnover tax to carry forward", "credits": "Credits: source tax + advance tax",
          "filing_adjustment": "Filing-window rebate (-) / charge (+)", "balance_payable": "Balance payable",
          "refund_or_carry_forward": "Refund or carry-forward", "bank_transfer_saving_vs_standard": "Bank-transfer rate saving (applied)",
          "potential_bank_transfer_saving": "Bank-transfer rate saving (if the test were met)",
          "losses_carried_forward": "Losses carried forward", "advance_tax_next_year": "Advance tax estimate, next income year"}

COMPUTATION_KEYS = ["accounting_profit", "add_backs", "deductions", "accounting_depreciation", "tax_depreciation",
                    "s55_disallowed", "income_before_losses", "losses_set_off", "taxable_income", "normal_tax",
                    "turnover_tax", "liability", "turnover_tax_bf_used", "income_tax", "tobacco_surcharge",
                    "retained_earnings_tax", "stock_dividend_tax", "total_tax", "credits", "filing_adjustment",
                    "balance_payable", "refund_or_carry_forward"]


def fmt(x):
    return format(x, ",.2f")


def allowed_figures(res):
    """Labelled figures the recommendations may quote, plus schedule rows and instalments."""
    out = [(LABELS.get(k, k), res.get(k, 0.0)) for k in FIG_KEYS]
    for r in res.get("depreciation_schedule", []):
        out += [(r["description"] + " allowance", r["allowance"]), (r["description"] + " closing WDV", r["closing_wdv"])]
    for r in res.get("disallowance_items", []):
        out += [(r["label"] + " disallowed", r["disallowed"]), (r["label"] + " claimed", r["claimed"])]
    for r in res.get("loss_schedule", []):
        out += [("Loss AY %s brought forward" % r["assessment_year"], r["brought_forward"]),
                ("Loss AY %s carried forward" % r["assessment_year"], r["carried_forward"])]
    for i in (res.get("advance_tax_plan") or {}).get("instalments", []):
        out.append(("Advance-tax instalment due %s" % i["due"], i["amount"]))
    return out


def allowed_numbers(res):
    vals = set()
    for _, v in allowed_figures(res):
        vals |= {round(v or 0.0, 2), round(abs(v or 0.0), 2)}
    vals |= {round(res["rate"] * 100, 1), round(res.get("turnover_rate", 0) * 100, 1)}
    return vals


def check_recommendations(text, res):
    ok = allowed_numbers(res)
    bad = []
    for m in re.finditer(r"(?<![\w.])(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d{4,}(?:\.\d+)?)(?![\w])", text):
        v = float(m.group(1).replace(",", ""))
        if round(v, 2) not in ok and not (2000 <= v <= 2100):
            bad.append(m.group(1))
    return bad


def figures_markdown(res):
    lines = ["# Figures allowed in recommendations (BDT)", "",
             "Company: %s | Assessment year %s (income year %s) | Rate %.1f%% %s" % (
                 res["company_name"], res["assessment_year"], res["income_year"], res["rate"] * 100, res["rate_tag"]), ""]
    lines += ["- %s: %s" % (label, fmt(v or 0.0)) for label, v in allowed_figures(res)]
    if res.get("due_date"):
        lines += ["", "Return due date: %s" % res["due_date"]]
    lines += ["", "Flags:"] + ["- " + x for x in res["flags"]]
    return "\n".join(lines) + "\n"
