"""Capital project appraisal: Python reference engine (Plan module, capex tool).

The Excel workbook written by build_appraisal.py computes the same thing with live formulas; verify_appraisal.py
recalculates it in desktop Excel and compares every key figure with this engine. The engine also re-runs the model for
the tornado, the breakevens and the scenarios (Excel has no clean way to re-run a whole model per shock).

Timeline: t = 1..T, T = construction years (nc) + operating years (N). Year-end convention: every cash flow falls at the
end of its fiscal year (1 July - 30 June) and NPV discounts to the start of construction (start of FY t=1).
Incremental basis: only the cash flows the project adds.

    run(inp, scenario="Base", sens=None) -> dict of series (lists of length T) and metrics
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
            bd_licence.require("bd-business-review-agent")
            return
    _s.stderr.write("LICENCE: the BD Agent Suite licence check is missing. Reinstall the agent.\n")
    raise SystemExit(3)


_bd_licence_check()
del _bd_licence_check
# --- end of licence check ---

DRIVERS = ("price", "volume", "var", "capex", "fixed")


def multipliers(inp, scenario, sens=None):
    f = inp["scenarios"][scenario]
    s = sens or {}
    return {d: f[d] * s.get(d, 1.0) for d in DRIVERS}


def npv(rate, flows):
    return sum(cf / (1 + rate) ** (t + 1) for t, cf in enumerate(flows))


def irr(flows, lo=-0.99, hi=10.0):
    """IRR by bisection on the NPV sign change; None when the flows do not change sign."""
    f_lo, f_hi = npv(lo, flows), npv(hi, flows)
    if f_lo * f_hi > 0:
        return None
    for _ in range(300):
        mid = (lo + hi) / 2
        f_mid = npv(mid, flows)
        if abs(f_mid) < 1e-9:
            break
        if (f_lo < 0) == (f_mid < 0):
            lo, f_lo = mid, f_mid
        else:
            hi = mid
    return (lo + hi) / 2


def mirr(flows, finance_rate, reinvest_rate):
    """Excel MIRR."""
    n = len(flows)
    pos = [c if c > 0 else 0 for c in flows]
    neg = [c if c < 0 else 0 for c in flows]
    pv_neg = npv(finance_rate, neg) * (1 + finance_rate)
    fv_pos = npv(reinvest_rate, pos) * (1 + reinvest_rate) ** n
    if pv_neg == 0 or fv_pos == 0:
        return None
    return (-fv_pos / pv_neg) ** (1 / (n - 1)) - 1


def payback(flows):
    """Years from the start of construction until cumulative cash turns non-negative (linear within the year)."""
    cum = 0.0
    for t, cf in enumerate(flows, start=1):
        prev = cum
        cum += cf
        if prev < 0 <= cum and cf:
            return (t - 1) + (-prev) / cf
    return None


def run(inp, scenario="Base", sens=None):
    m = multipliers(inp, scenario, sens)
    tx = inp["tax"]
    nc, N = inp["nc"], inp["N"]
    T = nc + N
    rng = range(1, T + 1)
    op = {t: t > nc for t in rng}
    oy = {t: t - nc for t in rng}
    S = {}

    def series(key, fn):
        S[key] = [fn(t) for t in rng]
        return S[key]

    def v(key, t):
        return S[key][t - 1] if 1 <= t <= T else 0.0

    # ------------------------------------------------------------- capex
    pk_tot = []
    for j, p in enumerate(inp["packages"]):
        unit = p["amount"] * (1 + inp["contingency"]) * (1 + p["import_share"] * p["duty"]) * m["capex"]
        series(f"pk{j}", lambda t, p=p, u=unit: u * p["phase"][t - 1] if t <= nc else 0.0)
        pk_tot.append(sum(S[f"pk{j}"]))
    series("capex", lambda t: sum(v(f"pk{j}", t) for j in range(len(inp["packages"]))))
    gross = sum(S["capex"])
    esc = lambda rate, t: (1 + rate) ** (oy[t] - 1) if op[t] else 0.0  # noqa: E731
    series("maint", lambda t: inp["maint_pct"] * gross * esc(inp["fixed_esc"], t) if op[t] and oy[t] >= 2 else 0.0)

    # ------------------------------------------------------------- operations
    series("util", lambda t: inp["util"][oy[t] - 1] if op[t] else 0.0)
    for j, p in enumerate(inp["products"]):
        series(f"vol{j}", lambda t, p=p: p["capacity"] * v("util", t) * m["volume"])
        series(f"rev{j}", lambda t, p=p, j=j: v(f"vol{j}", t) * p["price"] * esc(inp["price_esc"], t) * m["price"])
        series(f"vc{j}", lambda t, p=p, j=j: v(f"vol{j}", t) * p["var"] * esc(inp["var_esc"], t) * m["var"])
    n_p = len(inp["products"])
    series("rev", lambda t: sum(v(f"rev{j}", t) for j in range(n_p)))
    series("varcost", lambda t: sum(v(f"vc{j}", t) for j in range(n_p)))
    series("contrib", lambda t: v("rev", t) - v("varcost", t))
    base_fixed = inp["staff"] + inp["utilities"] + inp["admin"]
    series("fixed", lambda t: (base_fixed + (inp["rm_pct"] + inp["ins_pct"]) * gross) * esc(inp["fixed_esc"], t) * m["fixed"])
    series("ebitda", lambda t: v("contrib", t) - v("fixed", t))
    d = inp["days"]
    series("nwc", lambda t: (v("rev", t) * inp["ar_days"] + v("varcost", t) * (inp["inv_days"] - inp["ap_days"])) / d)
    series("dnwc", lambda t: v("nwc", t) - v("nwc", t - 1))
    series("terminal", lambda t: inp["salvage_pct"] * gross + v("nwc", t) if t == T else 0.0)

    # ------------------------------------------------------------- financing
    series("draw", lambda t: inp["debt_share"] * v("capex", t))
    loan = sum(S["draw"])
    g, n_rep = inp["grace"], inp["repay_years"]
    series("principal", lambda t: loan / n_rep if op[t] and g < oy[t] <= g + n_rep else 0.0)
    bo, bc, it = [], [], []
    bal = 0.0
    for t in rng:
        bo.append(bal)
        it.append(inp["tl_rate"] * (bal + 0.5 * v("draw", t)))
        bal = bal + v("draw", t) - v("principal", t)
        bc.append(bal)
    S["bal_open"], S["interest"], S["bal_close"] = bo, it, bc
    series("idc", lambda t: v("interest", t) if not op[t] else 0.0)
    series("int_op", lambda t: v("interest", t) if op[t] else 0.0)
    series("fee", lambda t: inp["fee"] * loan if t == 1 else 0.0)
    fin_cap = sum(S["idc"]) + sum(S["fee"])
    series("cc", lambda t: inp["cc_share"] * max(0.0, v("nwc", t)) if op[t] else 0.0)
    series("dcc", lambda t: v("cc", t) - v("cc", t - 1))
    series("cc_int", lambda t: inp["cc_rate"] * v("cc", t))
    series("cc_repay", lambda t: v("cc", t) if t == T else 0.0)
    series("equity_in", lambda t: v("capex", t) - v("draw", t) + v("idc", t) + v("fee", t) if not op[t] else 0.0)

    # ------------------------------------------------------------- book depreciation
    series("bdep_pk", lambda t: sum(pk_tot[j] / p["life"] for j, p in enumerate(inp["packages"])
                                    if op[t] and oy[t] <= p["life"]))
    cum_m = 0.0
    bm = []
    for t in rng:
        cum_m += v("maint", t)
        bm.append(cum_m / inp["maint_life"] if op[t] else 0.0)
    S["bdep_maint"] = bm
    series("bdep_fin", lambda t: fin_cap / inp["fin_life"] if op[t] and oy[t] <= inp["fin_life"] else 0.0)

    # ------------------------------------------------------------- tax depreciation (Third Schedule)
    classes = sorted({p["cls"] for p in inp["packages"]} | {"PM"})
    tdep_tot = [0.0] * T
    for c in classes:
        rate, method = tx["dep"][c]
        add = [(sum(pk_tot[j] for j, p in enumerate(inp["packages"]) if p["cls"] == c) if t == nc + 1 else 0.0)
               + (v("maint", t) if c == "PM" else 0.0) for t in rng]
        wdv, cum, dep = 0.0, 0.0, []
        for i, t in enumerate(rng):
            cum += add[i]
            if not op[t]:
                dep.append(0.0)
                continue
            if c == "PM" and inp["accelerated"]:
                x = tx["acc1"] * add[i] + tx["acc2"] * (add[i - 1] if i else 0.0)
            elif method == "SL":
                x = min(rate * cum, wdv + add[i])
            else:
                x = rate * (wdv + add[i])
            wdv = wdv + add[i] - x
            dep.append(x)
        S[f"tdep_{c}"], S[f"tadd_{c}"] = dep, add
        tdep_tot = [a + b for a, b in zip(tdep_tot, dep)]
    S["tdep"] = tdep_tot
    S["tdep_fin"] = list(S["bdep_fin"])  # capitalised interest and fees: straight line over fin_life (tax = book)

    # ------------------------------------------------------------- tax: unlevered and levered
    hol = lambda t: inp["holiday"][oy[t] - 1] if op[t] else 0.0  # noqa: E731

    def tax_block(pre, taxable_key, rev_key="rev"):
        if inp["tax_mode"] == "group":
            series(pre + "tax", lambda t: tx["corp"] * (1 - hol(t)) * v(taxable_key, t) if op[t] else 0.0)
            return
        pool, credit = 0.0, 0.0
        tax, pools, binds = [], [], []
        for t in rng:
            ti = v(taxable_key, t)
            used = min(pool, max(0.0, ti))
            pool = pool - used + max(0.0, -ti)
            reg = tx["corp"] * (1 - hol(t)) * (max(0.0, ti) - used)
            tt = tx["tt"] * (1 - hol(t)) * v(rev_key, t)
            cur = max(tt, reg - credit) if op[t] else 0.0
            new_credit = credit - max(0.0, min(credit, reg - tt)) + max(0.0, tt - reg) if op[t] else credit
            binds.append(1 if op[t] and tt > reg - credit else 0)
            credit = new_credit
            tax.append(cur)
            pools.append(pool)
        S[pre + "tax"], S[pre + "pool"], S[pre + "tt_binds"] = tax, pools, binds

    w = tx["wppf"] if inp["wppf"] else 0.0
    series("ebit_u", lambda t: v("ebitda", t) - v("bdep_pk", t) - v("bdep_maint", t))
    series("u_wppf", lambda t: w * max(0.0, v("ebit_u", t)))
    series("taxable_u", lambda t: v("ebitda", t) - v("u_wppf", t) - v("tdep", t) if op[t] else 0.0)
    tax_block("u_", "taxable_u")
    series("pbw_l", lambda t: v("ebit_u", t) - v("bdep_fin", t) - v("int_op", t) - v("cc_int", t))
    series("l_wppf", lambda t: w * max(0.0, v("pbw_l", t)))
    series("taxable_l", lambda t: (v("ebitda", t) - v("l_wppf", t) - v("tdep", t) - v("tdep_fin", t) - v("int_op", t)
                                   - v("cc_int", t)) if op[t] else 0.0)
    tax_block("l_", "taxable_l")
    series("pat", lambda t: v("pbw_l", t) - v("l_wppf", t) - v("l_tax", t))

    # ------------------------------------------------------------- cash flows
    series("fcf", lambda t: v("ebitda", t) - v("u_wppf", t) - v("u_tax", t) - v("capex", t) - v("maint", t)
           - v("dnwc", t) + v("terminal", t))
    series("cfads", lambda t: (v("ebitda", t) - v("l_wppf", t) - v("l_tax", t) - v("maint", t) - v("dnwc", t)
                               + v("dcc", t) - v("cc_int", t)) if op[t] else 0.0)
    series("ds", lambda t: v("int_op", t) + v("principal", t))
    series("dscr", lambda t: v("cfads", t) / v("ds", t) if v("ds", t) > 0 else None)
    series("fcfe", lambda t: v("ebitda", t) - v("l_wppf", t) - v("l_tax", t) - v("capex", t) - v("maint", t)
           - v("dnwc", t) + v("dcc", t) - v("cc_int", t) - v("interest", t) - v("principal", t) - v("fee", t)
           + v("draw", t) + v("terminal", t) - v("cc_repay", t))

    # ------------------------------------------------------------- metrics
    M = {}
    wacc, ke = inp["wacc"], inp["ke"]
    fcf, fcfe = S["fcf"], S["fcfe"]
    M["gross_capex"], M["loan"], M["idc"], M["fee"] = gross, loan, sum(S["idc"]), sum(S["fee"])
    M["project_cost"] = gross + M["idc"] + M["fee"]
    M["equity"] = sum(S["equity_in"])
    M["debt_equity"] = loan / M["equity"] if M["equity"] else None
    M["npv"] = npv(wacc, fcf)
    M["irr"] = irr(fcf)
    M["mirr"] = mirr(fcf, wacc, wacc)
    pv_inv = -npv(wacc, fcf[:nc])
    M["pi"] = 1 + M["npv"] / pv_inv if pv_inv else None
    M["payback"] = payback(fcf)
    M["disc_payback"] = payback([cf / (1 + wacc) ** (t + 1) for t, cf in enumerate(fcf)])
    M["eq_npv"] = npv(ke, fcfe)
    M["eq_irr"] = irr(fcfe)
    ds_years = [x for x in S["dscr"] if x is not None]
    M["dscr_min"] = min(ds_years) if ds_years else None
    M["dscr_avg"] = sum(ds_years) / len(ds_years) if ds_years else None
    life = [S["cfads"][nc + k - 1] for k in range(1, min(g + n_rep, N) + 1)]
    bal_cod = S["bal_close"][nc - 1]
    M["llcr"] = npv(inp["tl_rate"], life) / bal_cod if bal_cod else None
    umax = max(S["util"])
    t_norm = next(t for t in rng if op[t] and v("util", t) == umax)
    M["normal_year"] = t_norm - nc
    fixed_all = (v("fixed", t_norm) + v("bdep_pk", t_norm) + v("bdep_maint", t_norm) + v("bdep_fin", t_norm)
                 + v("int_op", t_norm) + v("cc_int", t_norm))
    cash_fixed = v("fixed", t_norm) + v("int_op", t_norm) + v("cc_int", t_norm)
    cm = v("contrib", t_norm)
    M["bep"] = fixed_all / cm * umax if cm > 0 else None
    M["cash_bep"] = cash_fixed / cm * umax if cm > 0 else None
    M["roi"] = sum(S["pat"][nc:]) / N / M["project_cost"]
    M["loan_repaid"] = abs(S["bal_close"][-1]) < 1e-6
    M["peak_equity"] = -min(_cum(fcfe))
    if inp["tax_mode"] != "group":
        late = [S["l_pool"][nc + k - 1] for k in range(tx["loss_years"] + 1, N + 1)]
        M["loss_pool_after_limit"] = max(late) if late else 0.0
    return {"series": S, "metrics": M, "T": T, "classes": classes, "mult": m}


def _cum(xs):
    out, c = [], 0.0
    for x in xs:
        c += x
        out.append(c)
    return out


def solve(inp, driver, target_fn, lo, hi, scenario="Base"):
    """Multiplier on one driver at which target_fn(run) = 0 (bisection); None if no sign change in [lo, hi]."""
    f = lambda x: target_fn(run(inp, scenario, {driver: x}))  # noqa: E731
    a, b = f(lo), f(hi)
    if a is None or b is None or a * b > 0:
        return None
    for _ in range(80):
        mid = (lo + hi) / 2
        fm = f(mid)
        if (a < 0) == (fm < 0):
            lo, a = mid, fm
        else:
            hi = mid
    return (lo + hi) / 2


def sensitivities(inp, scenario="Base", step=0.10):
    base = run(inp, scenario)["metrics"]
    tornado = []
    for d in DRIVERS:
        lo = run(inp, scenario, {d: 1 - step})["metrics"]
        hi = run(inp, scenario, {d: 1 + step})["metrics"]
        tornado.append({"driver": d, "low_mult": 1 - step, "high_mult": 1 + step,
                        "npv_low": lo["npv"], "npv_high": hi["npv"], "irr_low": lo["irr"], "irr_high": hi["irr"],
                        "dscr_min_low": lo["dscr_min"], "dscr_min_high": hi["dscr_min"],
                        "swing": abs(hi["npv"] - lo["npv"])})
    tornado.sort(key=lambda r: -r["swing"])
    npv0 = lambda r: r["metrics"]["npv"]  # noqa: E731
    dscr1 = lambda r: (r["metrics"]["dscr_min"] - 1.0) if r["metrics"]["dscr_min"] is not None else None  # noqa: E731
    be = {
        "price_npv0": solve(inp, "price", npv0, 0.3, 1.0, scenario),
        "volume_npv0": solve(inp, "volume", npv0, 0.05, 1.0, scenario),
        "var_npv0": solve(inp, "var", npv0, 1.0, 3.0, scenario),
        "capex_npv0": solve(inp, "capex", npv0, 1.0, 5.0, scenario),
        "price_dscr1": solve(inp, "price", dscr1, 0.3, 1.0, scenario),
        "volume_dscr1": solve(inp, "volume", dscr1, 0.05, 1.0, scenario),
    }
    return {"base": base, "tornado": tornado, "breakeven": be}
