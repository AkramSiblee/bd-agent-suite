"""Financing options for a capital project: bank term loan vs private-placement bond vs public bond vs sukuk vs green
bond (Plan module, capex tool).

    python scripts/capex/financing.py --make-template <Financing_Options.xlsx> <engagement root>
    python scripts/capex/financing.py <engagement root> --input <Financing_Options.xlsx> [--as-of YYYY-MM-DD]

Reads the verified capex appraisal (_handoff/capex_appraisal.json; verify_appraisal.py must have PASSED) and the
options file. Every option raises the same amount (default: the appraisal's term loan) for the same capital cost, on
the appraisal's timeline (t = 0 start of construction; year-end flows; t = 1..nc construction, then operations).

For each option:
  * drawdown: with the capital spend (bank; interest on opening balance + half the year's draw, as in the appraisal)
    or upfront at t = 0 (bond / sukuk; the unspent proceeds earn the deposit rate until spent: "negative carry")
  * repayment after the grace period from the start of operations: equal principal, annuity or bullet
  * costs: upfront % and fixed (arranger / issue manager, underwriting, legal, initial rating, BSEC application and
    consent fees added automatically from config/bsec-debt-rules.json), annual % of the outstanding and fixed (trustee,
    surveillance rating)
  * all-in cost: IRR of the issuer's financing cash flows (pre-tax, and after tax with interest, fees and carry income
    taxed at the corporate rate in the same year)
  * debt service cover on the appraisal's CFADS (Base), adjusted for the tax effect of the different interest and fees;
    for a bullet, cover excluding the final redemption, plus the refinancing / sinking-fund need
  * equity needed during construction (capital cost not debt-funded + net interest during construction + upfront costs)
  * BSEC eligibility (Debt Securities Rules 2021 as amended 2026) from the issuer facts
Writes 3_Plan/<eng>_Financing_Options_<CCY>.xlsx and _handoff/financing_options.json.

The workbook is formula-driven: typed numbers only on the input tabs (Inputs = verified appraisal series, tax rate
and BSEC parameters; Issuer; Options); everything else is a formula. Each build recalculates it in desktop Excel and
compares every result with this engine (excel_check in the hand-off; FAIL on any mismatch or hard-coded number).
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

import argparse
import datetime as dt
import json
import os
import sys

import openpyxl
from openpyxl.styles import Alignment

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
ROOT = os.path.dirname(SCRIPTS)
for p in (SCRIPTS, os.path.join(SCRIPTS, "model5y"), os.path.join(SCRIPTS, "qa"), os.path.join(SCRIPTS, "report"), HERE):
    sys.path.insert(0, p)
import brlib  # noqa: E402
import tax_tables  # noqa: E402
from stamp import stamp  # noqa: E402

RULES_PATH = os.path.join(ROOT, "config", "bsec-debt-rules.json")
TYPES = ("bank_loan", "bond_private", "bond_public", "sukuk_private", "green_bond_private")
TYPE_LABEL = {"bank_loan": "Bank term loan", "bond_private": "Bond, private offer", "bond_public": "Bond, public issue",
              "sukuk_private": "Sukuk, private offer", "green_bond_private": "Green bond, private offer"}
ISSUER = [("credit_rating", "Expected credit rating of the issue (local scale, e.g. AA-, A+, BBB)", ""),
          ("sme", "SME recognised by the SME Foundation (yes / no)", "no"),
          ("public_limited", "Public limited company (yes / no)", "no"),
          ("listed", "Listed on DSE / CSE (yes / no)", "no"),
          ("shareholders_equity", "Shareholders' equity excluding revaluation reserve, Tk", ""),
          ("existing_debt", "Existing total debt incl. redeemable preference shares, Tk", ""),
          ("tangible_assets", "Existing total tangible assets, Tk", ""),
          ("cib_clean", "Company, directors, sponsors and CEO unclassified in CIB (yes / no)", ""),
          ("ifrs_audited", "Financial statements under IFRS, audited under ISA (yes / no)", "yes"),
          ("panel_auditor", "Latest statements audited by a BSEC panel auditor (yes / no)", ""),
          ("subsidiary", "Issuer is a subsidiary (parent guarantee needed for a public issue) (yes / no)", "no"),
          ("prior_funds_used", "Share of funds raised previously already used (%)", "100"),
          ("sustainable_eligible", "Project qualifies as green / sustainable under Schedule E, with an external reviewer (yes / no)", "no"),
          ("shariah_board", "Shari'ah supervisory board pronouncement available (sukuk) (yes / no)", "no"),
          ("deposit_rate", "Rate earned on unspent bond proceeds (FDR / SND), before tax", "0.09")]
OPT_COLS = ["Option", "Type", "Amount (blank = appraisal loan)", "Rate / coupon", "Tenor from start of operations (years)",
            "Grace (years)", "Repayment (equal_principal / annuity / bullet)", "Drawdown (with_capex / upfront)",
            "Upfront cost % (arranger, issue manager, underwriting, legal)", "Upfront fixed Tk (rating, legal, trustee set-up)",
            "Annual cost % of outstanding", "Annual fixed Tk (trustee, surveillance rating)", "Source / evidence"]


def yes(v):
    return str(v or "").strip().lower() in ("yes", "y", "true", "1")


def num(v, default=None):
    try:
        if v in (None, ""):
            return default
        s = str(v).replace(",", "").strip()
        return float(s[:-1]) / 100 if s.endswith("%") else float(s)
    except ValueError:
        return default


# ---------------------------------------------------------------------------------------------------------- template
def make_template(path, meta):
    sys.path.insert(0, os.path.join(SCRIPTS, "model5y"))
    from xl import FILL_INPUT, F_INPUT, MUTED, font, header_band, setup_sheet
    t = meta["terms"]
    loan = meta["metrics"]["Base"]["loan"]
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Issuer"
    setup_sheet(ws, "Issuer facts for BSEC eligibility", "Blue on yellow = input. From the latest audited statements and "
                "the rating agency's indicative rating.", meta.get("client_name") or "", widths={"A": 2, "B": 78, "C": 22, "D": 40})
    header_band(ws, 5, ["Item", "Answer", "Guidance"])
    for i, (k, lab, d) in enumerate(ISSUER):
        r = 6 + i
        ws.cell(r, 1, k).font = font(MUTED, size=7)
        ws.cell(r, 2, lab).font = font()
        c = ws.cell(r, 3, d or None)
        c.font, c.fill = font(F_INPUT), FILL_INPUT
    ws.column_dimensions["A"].hidden = True
    ws = wb.create_sheet("Options")
    setup_sheet(ws, "Financing options", "One row per option. Every option raises the same amount for the same project. "
                "Rates and costs need a source (term sheet, arranger's indicative terms, rating agency quote).",
                meta.get("client_name") or "", widths={"A": 2, "B": 30, "C": 20, **{c: 14 for c in "DEFGHIJKLM"}, "N": 50})
    header_band(ws, 5, OPT_COLS, height=58)
    rows = [("Bank term loan (appraisal terms)", "bank_loan", None, t["tl_rate"], t["grace"] + t["repay_years"], t["grace"],
             "equal_principal", "with_capex", t["fee"], 0, 0, 0, "the appraisal's bank terms"),
            ("Private-placement bond, amortising", "bond_private", None, None, None, None, "equal_principal", "upfront",
             None, None, None, None, "arranger's indicative terms"),
            ("Private-placement bond, bullet", "bond_private", None, None, None, 0, "bullet", "upfront", None, None, None, None, ""),
            ("Public bond", "bond_public", None, None, None, None, "equal_principal", "upfront", None, None, None, None, ""),
            ("Sukuk, private offer", "sukuk_private", None, None, None, None, "equal_principal", "upfront", None, None, None,
             None, ""),
            ("Green bond, private offer", "green_bond_private", None, None, None, None, "equal_principal", "upfront", None, None,
             None, None, "")]
    for i, row in enumerate(rows):
        for j, v in enumerate(row):
            c = ws.cell(6 + i, 2 + j, v)
            if j:
                c.font, c.fill = font(F_INPUT), FILL_INPUT
            c.alignment = Alignment(wrap_text=True)
    ws["B14"] = f"Appraisal term loan: Tk {loan:,.0f}. Delete rows that are not options for this client."
    ws["B14"].font = font(MUTED, italic=True)
    wb.save(path)
    return path


def read_input(path):
    wb = openpyxl.load_workbook(path, data_only=True)
    issuer = {}
    for row in wb["Issuer"].iter_rows(min_row=6, values_only=True):
        if row[0]:
            issuer[row[0]] = row[2]
    opts = []
    for row in wb["Options"].iter_rows(min_row=6, values_only=True):
        if not row[1] or row[2] not in TYPES or row[4] in (None, ""):
            continue
        opts.append({"name": row[1], "type": row[2], "amount": num(row[3]), "rate": num(row[4]), "tenor": int(num(row[5], 0)),
                     "grace": int(num(row[6], 0)), "repay": str(row[7] or "equal_principal").strip(),
                     "draw": str(row[8] or "upfront").strip(), "up_pct": num(row[9], 0.0), "up_fixed": num(row[10], 0.0),
                     "ann_pct": num(row[11], 0.0), "ann_fixed": num(row[12], 0.0), "source": row[13] or ""})
    return issuer, opts


# ---------------------------------------------------------------------------------------------------------- engine
def xirr(flows):
    """flows: [(time in years, amount)]; IRR by bisection."""
    def npv(r):
        return sum(a / (1 + r) ** t for t, a in flows)
    lo, hi = -0.9, 2.0
    flo, fhi = npv(lo), npv(hi)
    if flo * fhi > 0:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2
        fm = npv(mid)
        if (flo < 0) == (fm < 0):
            lo, flo = mid, fm
        else:
            hi = mid
    return (lo + hi) / 2


def schedule(opt, meta, rules, corp, deposit_rate, sme):
    nc, N = meta["nc"], meta["N"]
    T = nc + N
    S = meta["series"]["Base"]
    capex = S["capex"]
    debt_share = meta["terms"]["debt_share"]
    amount = opt["amount"] or meta["metrics"]["Base"]["loan"]
    need = [debt_share * c * amount / meta["metrics"]["Base"]["loan"] for c in capex]   # debt-funded capex by year
    r = opt["rate"]
    g, ten = opt["grace"], opt["tenor"]
    up_pct, up_fixed = opt["up_pct"], opt["up_fixed"]
    if opt["type"] != "bank_loan":
        g_rules = rules["all_issues"]
        up_fixed += g_rules["application_fee_sme_bdt"] if sme else g_rules["application_fee_bdt"]
        cf = g_rules["consent_fee_sustainable"] if opt["type"] == "green_bond_private" else g_rules["consent_fee"]
        up_pct += cf
    upfront = up_pct * amount + up_fixed
    n_rep = ten - g
    ann = r * amount / (1 - (1 + r) ** -n_rep) if opt["repay"] == "annuity" and n_rep > 0 else None
    rows, bal, park = [], 0.0, 0.0
    flows = [(0.0, -upfront)]
    for t in range(1, T + 1):
        op = t > nc
        oy = t - nc
        draw = need[t - 1] if opt["draw"] == "with_capex" else (amount if t == 1 else 0.0)
        opening = bal
        if opt["draw"] == "with_capex":
            interest = r * (opening + 0.5 * draw)
        else:
            interest = r * (opening + draw) if t == 1 else r * opening   # upfront: drawn at t = 0
        bal_after_draw = opening + draw
        principal = 0.0
        if op and g < oy <= ten:
            if opt["repay"] == "equal_principal":
                principal = amount / n_rep
            elif opt["repay"] == "annuity":
                principal = ann - r * opening
            elif opt["repay"] == "bullet" and oy == ten:
                principal = bal_after_draw
        principal = min(principal, bal_after_draw)
        closing = bal_after_draw - principal
        # unspent bond proceeds earn the deposit rate until spent (spend mid-year)
        carry = 0.0
        if opt["draw"] == "upfront":
            park_open = park + (amount if t == 1 else 0.0)
            spend = min(need[t - 1], park_open)
            carry = deposit_rate * (park_open - 0.5 * spend)
            park = park_open - spend
        fees = opt["ann_pct"] * opening + (opt["ann_fixed"] if opening + draw > 0 else 0.0)
        rows.append({"t": t, "fy": meta["first_fy"] + t - 1, "op": op, "opening": opening, "draw": draw, "interest": interest,
                     "principal": principal, "closing": closing, "fees": fees, "carry": carry, "parked": park})
        bal = closing
        if draw:
            flows.append((t - 0.5 if opt["draw"] == "with_capex" else 0.0, draw))
        flows.append((float(t), -interest - principal - fees))
    # (1) cost of the instrument: money raised vs coupon, principal and fees (never below the coupon)
    pre = xirr(flows)
    tax_i = [(0.0, upfront * corp)] + [(float(x["t"]), (x["interest"] + x["fees"]) * corp) for x in rows]
    post = xirr(flows + tax_i)
    # (2) effective cost on the funds actually used: money counted when spent (mid-year), carry income credited;
    #     equal to (1) for a loan drawn with the spend. Options are ranked on this, after tax.
    eff = [(0.0, -upfront)] + [(t - 0.5, need[t - 1]) for t in range(1, nc + 1) if need[t - 1]] + \
          [(float(x["t"]), -x["interest"] - x["principal"] - x["fees"] + x["carry"]) for x in rows]
    eff_pre = xirr(eff)
    tax_e = [(0.0, upfront * corp)] + [(float(x["t"]), (x["interest"] + x["fees"] - x["carry"]) * corp) for x in rows]
    eff_post = xirr(eff + tax_e)
    # debt service cover on the appraisal CFADS, adjusted for the tax effect of different interest and fees
    bank_int = meta["extra_series"]["Base"]["int_op"]
    out_rows = []
    for x in rows:
        i = x["t"] - 1
        if not x["op"]:
            continue
        # the appraisal's CFADS already deducts tax computed with the bank interest: more interest -> less tax
        cfads = S["cfads"][i] + ((x["interest"] + x["fees"]) - bank_int[i]) * corp
        ds = x["interest"] + x["principal"] + x["fees"]
        out_rows.append((x, cfads, ds))
    final_bullet = opt["repay"] == "bullet"
    dscr = [(x["fy"], cf / ds) for x, cf, ds in out_rows if ds > 0 and not (final_bullet and x["principal"] > 0)]
    constr = [x for x in rows if not x["op"]]
    idc_net = sum(x["interest"] + x["fees"] - x["carry"] for x in constr)
    equity = sum(capex[:nc]) - amount + idc_net + upfront
    res = {"name": opt["name"], "type": opt["type"], "label": TYPE_LABEL[opt["type"]], "amount": amount, "rate": r,
           "tenor": ten, "grace": g, "repay": opt["repay"], "draw": opt["draw"], "upfront": upfront,
           "all_in_pre_tax": pre, "all_in_after_tax": post, "effective_pre_tax": eff_pre, "effective_after_tax": eff_post,
           "idc_net": idc_net, "equity_needed": equity,
           "total_interest": sum(x["interest"] for x in rows), "total_fees": upfront + sum(x["fees"] for x in rows),
           "carry_income": sum(x["carry"] for x in rows), "dscr_min": min(v for _, v in dscr) if dscr else None,
           "dscr_avg": sum(v for _, v in dscr) / len(dscr) if dscr else None, "dscr": dscr,
           "repaid_fy": meta["first_fy"] + nc + ten - 1, "within_horizon": ten <= N,
           "bullet": rows[nc + ten - 1]["principal"] if final_bullet and ten <= N else 0.0, "rows": rows,
           "source": opt.get("source", "")}
    if final_bullet and res["bullet"]:
        cf_before = [cf - ds for x, cf, ds in out_rows if x["fy"] < res["repaid_fy"]]
        res["cash_before_redemption"] = sum(max(0.0, c) for c in cf_before)
        res["sinking_fund_per_year"] = res["bullet"] / max(1, len(cf_before))
    return res


def rating_rank(r, order):
    r = str(r or "").strip().upper().replace(" ", "")
    return order.index(r) if r in order else None


def eligibility(opt, issuer, meta, rules):
    """List of (check, result PASS / FAIL / WARN / INFO, detail, rule)."""
    out = []
    if opt["type"] == "bank_loan":
        return [("Bank checks", "INFO", "see the bank project proposal (single-borrower limit, CRM, ESRM)", "BRPD 01/2022; CRM")]
    order = rules["rating_order"]
    sme = yes(issuer.get("sme"))
    rk = rating_rank(issuer.get("credit_rating"), order)
    pub = opt["type"] == "bond_public"
    need = rules["public_issue"]["min_rating_sme_long" if sme else "min_rating_long"] if pub else rules["all_issues"]["min_rating_long"]
    nk = order.index(need) + (1 if sme and not pub else 0)      # SME private: one notch below BBB allowed
    if rk is None:
        out.append(("Credit rating", "WARN", "no indicative rating: obtain one from a BSEC-registered agency", "rule 3(1)(b),(e)"))
    else:
        out.append(("Credit rating", "PASS" if rk <= nk else "FAIL",
                    f"{issuer.get('credit_rating')} vs minimum {order[nk]}" + (" (SME relaxation)" if sme else ""),
                    "rule 3(2)(f)" if pub else "rule 3(1)(e) as amended 2026"))
    for key, lab, rule in (("cib_clean", "CIB: issuer, directors, sponsors, CEO unclassified", "rule 3(1)(j)"),
                           ("ifrs_audited", "IFRS statements audited under ISA", "rule 3(1)(f)")):
        v = issuer.get(key)
        out.append((lab, "PASS" if yes(v) else ("FAIL" if str(v or "").strip().lower() in ("no", "n") else "WARN"),
                    str(v or "not stated"), rule))
    out.append(("Trustee, board approval, charge over assets, IM (Schedule B), trust deed (Schedule C)", "INFO",
                "documents to prepare; trustee must be BSEC-registered and independent of the issuer and issue manager",
                "rules 3(1)(c),(d),(g); 13(3)(e) as amended"))
    if pub:
        p = rules["public_issue"]
        eq = num(issuer.get("shareholders_equity"))
        mineq = p["min_equity_sme_bdt"] if sme else p["min_equity_bdt"]
        if not yes(issuer.get("public_limited")):
            out.append(("Public limited company", "FAIL", "a public issue needs a public limited company (convert first)", "rule 3(2)(a)"))
        out.append(("Minimum equity", "WARN" if eq is None else ("PASS" if eq >= mineq else "FAIL"),
                    f"{'not stated' if eq is None else f'Tk {eq:,.0f}'} vs Tk {mineq:,.0f}", "rule 3(2)(a) as amended"))
        d, ta = num(issuer.get("existing_debt")), num(issuer.get("tangible_assets"))
        if d is None or ta is None:
            out.append(("Debt / tangible assets <= 70% after the issue", "WARN", "existing debt or tangible assets not stated", "rule 3(2)(b)"))
        else:
            ratio = (d + opt_amount(opt, meta)) / (ta + meta["metrics"]["Base"]["gross_capex"])
            out.append(("Debt / tangible assets <= 70% after the issue", "PASS" if ratio <= p["max_debt_to_tangible_assets"] else "FAIL",
                        f"{ratio:.1%} (existing debt + issue) / (tangible assets + project)", "rule 3(2)(b)"))
        pf = num(issuer.get("prior_funds_used"))
        pf = pf / 100 if pf and pf > 1 else pf
        out.append(("90% of funds raised earlier already used", "PASS" if pf is None or pf >= p["prior_funds_used"] else "FAIL",
                    f"{pf:.0%}" if pf is not None else "no earlier issue", "rule 3(2)(c)"))
        out.append(("BSEC panel auditor", "PASS" if yes(issuer.get("panel_auditor")) else "WARN",
                    str(issuer.get("panel_auditor") or "not stated"), "rule 3(2)(e)"))
        if yes(issuer.get("subsidiary")):
            out.append(("Parent guarantee", "INFO", "the parent must guarantee the issue", "rule 3(2)(d)"))
        out.append(("Underwriting and issue management", "INFO", "at least 20% firm underwriting (fee <= 0.10%); issue "
                    "management fee <= 0.50%; cancelled if more than 50% undersubscribed", "rules 5(4), 6(2),(6)"))
    else:
        amt = opt_amount(opt, meta)
        out.append(("Issue manager", "INFO", "optional (trustee reports use of proceeds)" if amt <= rules["private_offer"]["issue_manager_optional_up_to_bdt"]
                    else "required: the private offer is above Tk 100 crore", "rule 5(1) as replaced 2026"))
    if opt["type"] == "sukuk_private":
        out.append(("Shari'ah pronouncement and Investment Sukuk Rules 2019", "PASS" if yes(issuer.get("shariah_board")) else "FAIL",
                    str(issuer.get("shariah_board") or "not stated"), "rule 3(1)(l); Investment Sukuk Rules 2019"))
    if opt["type"] == "green_bond_private":
        out.append(("Eligible green project, framework and external reviewer", "PASS" if yes(issuer.get("sustainable_eligible")) else "FAIL",
                    str(issuer.get("sustainable_eligible") or "not stated") + "; consent fee 0.03% instead of 0.10%",
                    "rules 4(3), 4(3A), Schedule E (2026)"))
    return out


def opt_amount(opt, meta):
    return opt["amount"] or meta["metrics"]["Base"]["loan"]


def build(root, input_path, as_of=None):
    meta = json.load(open(os.path.join(root, "_handoff", "capex_appraisal.json"), encoding="utf-8"))
    rp = os.path.join(root, "_handoff", "capex_appraisal_results.json")
    if not os.path.exists(rp) or json.load(open(rp, encoding="utf-8")).get("result") != "PASS":
        raise SystemExit("[Plan] The capex appraisal has not passed verify_appraisal.py: run it first.")
    rules = json.load(open(RULES_PATH, encoding="utf-8"))
    issuer, opts = read_input(input_path)
    if not opts:
        raise SystemExit("[Plan] No complete options on the Options tab (type, rate and tenor are required).")
    as_of = as_of or dt.date.today().isoformat()
    t = meta["terms"]
    corp = tax_tables.corp_rate(t["company_category"], dt.date(meta["first_fy"] + meta["nc"], 7, 1), table=tax_tables.load(),
                                hold_last=True)["rate"]
    dep = num(issuer.get("deposit_rate"), 0.09)
    sme = yes(issuer.get("sme"))
    results = []
    for o in opts:
        r = schedule(o, meta, rules, corp, dep, sme)
        r["eligibility"] = eligibility(o, issuer, meta, rules)
        r["eligible"] = not any(e[1] == "FAIL" for e in r["eligibility"])
        if not r["within_horizon"]:
            r["eligibility"].append(("Tenor within the appraisal", "FAIL", f"{o['tenor']} years after start of operations "
                                     f"exceeds the {meta['N']} appraised years", ""))
            r["eligible"] = False
        results.append(r)
    ranked = sorted([r for r in results if r["eligible"] and r["effective_after_tax"] is not None],
                    key=lambda r: r["effective_after_tax"])
    for i, r in enumerate(ranked, start=1):
        r["rank"] = i
    eng, ccy = meta["engagement"], meta["currency"]
    recommended = ranked[0]["name"] if ranked else None
    path, cells, extra = write_xlsx(root, meta, results, issuer, corp, dep, as_of, opts, rules)
    check = verify_xlsx(path, cells, extra, results, recommended)
    print(f"[QA] Financing workbook: typed numbers outside the input tabs {len(check['typed_outside_inputs'])}, numeric "
          f"constants in formulas {len(check['literals_in_formulas'])}, Excel vs engine mismatches "
          f"{len(check['mismatches'])}: {check['result']}")
    for m in check["mismatches"][:10] + check["typed_outside_inputs"][:5] + check["literals_in_formulas"][:5]:
        print("   ", m)
    out = {"module": "Plan", "tool": "financing", "engagement": eng, "as_of": as_of, "corp_rate": corp, "deposit_rate": dep,
           "issuer": issuer, "options": [{k: v for k, v in r.items() if k != "rows"} | {"rows": r["rows"]} for r in results],
           "recommended": recommended, "workbook": os.path.basename(path), "excel_check": check,
           "rules_verified_on": rules["_meta"]["verified_on"]}
    json.dump(out, open(os.path.join(root, "_handoff", "financing_options.json"), "w", encoding="utf-8"), indent=1, default=str)
    brlib.append_manifest(root, {"module": "Plan", "version": "1.0", "step": "financing_options",
                                 "inputs": ["_handoff/capex_appraisal.json", os.path.basename(input_path)],
                                 "outputs": [os.path.relpath(path, root)], "as_of": as_of})
    return path, out


# ---------------------------------------------------------------------------------------------------------- workbook
# Formula-driven: typed numbers appear ONLY on the three input tabs (Inputs, Issuer, Options). Every schedule, cost
# of funds, cover ratio, eligibility test and the ranking is an Excel formula on those inputs. The Python engine above
# is the independent check: verify_xlsx() recalculates the workbook in Excel and compares the two.
INPUT_TABS = ("Inputs", "Issuer", "Options")
OPT_ROWS = ["name", "type", "amount", "rate", "tenor", "grace", "repay", "draw", "up_pct", "up_fixed", "ann_pct",
            "ann_fixed", "source"]
YES = 'OR(LOWER(TRIM({c}&""))="yes",LOWER(TRIM({c}&""))="y",LOWER(TRIM({c}&""))="true",TRIM({c}&"")="1")'
NO = 'OR(LOWER(TRIM({c}&""))="no",LOWER(TRIM({c}&""))="n")'


def _sheet_name(name, used):
    base = "".join(ch for ch in name if ch not in '[]:*?/\\')[:28].strip() or "Option"
    n, k = base, 2
    while n in used or n in INPUT_TABS or n == "Comparison":
        n, k = f"{base[:25]} {k}", k + 1
    used.add(n)
    return n


def _q(sheet):
    return "'" + sheet.replace("'", "''") + "'"


def write_xlsx(root, meta, results, issuer, corp, dep, as_of, opts=None, rules=None):
    from openpyxl.workbook.defined_name import DefinedName
    from xl import FILL_INPUT, F_INPUT, MUTED, NAVY, font, header_band, ok_flag_format, setup_sheet, style_value
    from openpyxl.formatting.rule import CellIsRule
    from openpyxl.styles import Font, PatternFill
    rules = rules or json.load(open(RULES_PATH, encoding="utf-8"))
    eng, ccy = meta["engagement"], meta["currency"]
    nc, N = meta["nc"], meta["N"]
    T = nc + N
    S = meta["series"]["Base"]
    bank_int = meta["extra_series"]["Base"]["int_op"]
    st = stamp("Plan", eng, as_of, ["Financing options"])
    client = meta.get("client_name") or ""
    wb = openpyxl.Workbook()
    names = {}

    def name(nm, sheet, ref):
        names[nm] = f"{_q(sheet)}!{ref}"
        dn = DefinedName(nm, attr_text=names[nm])
        wb.defined_names[nm] = dn

    def inp(c, v, fmt):
        c.value = v
        style_value(c, fmt, "input")

    def calc(c, v, fmt, kind=None):
        c.value = v
        style_value(c, fmt, kind or ("link" if isinstance(v, str) and "!" in v else "formula"))

    def note(c, text):
        c.value = text
        c.font = font(MUTED, size=9, italic=True)

    def flags(ws):
        ws.conditional_formatting.add(ws.dimensions, CellIsRule(operator="equal", formula=['"INFO"'],
                                      font=Font(name="Arial", color=MUTED, bold=True)))
        ws.conditional_formatting.add(ws.dimensions, CellIsRule(operator="equal", formula=['"WARN"'],
                                      fill=PatternFill("solid", fgColor="FFF1D6"), font=Font(name="Arial", color="7A4B00", bold=True)))

    # ------------------------------------------------------------------ Comparison first (opens on the answer)
    cmp_ws = wb.active
    cmp_ws.title = "Comparison"

    # ------------------------------------------------------------------ Inputs: verified appraisal, tax, BSEC rules
    ws = wb.create_sheet("Inputs")
    setup_sheet(ws, "Inputs: verified capex appraisal, tax and BSEC rules", "Blue on yellow = input data. Every other "
                "number in this workbook is a formula on these three input tabs (Inputs, Issuer, Options).", client,
                widths={"A": 2, "B": 52, "C": 18, "D": 18, "E": 18, "F": 18, "G": 4, "H": 26, "I": 30, "J": 4, "K": 60})
    pub, allr, priv = rules["public_issue"], rules["all_issues"], rules["private_offer"]
    min_all = allr.get("min_rating_long", "BBB")
    scal = [("FirstFY", "First fiscal year of the appraisal (FY ending June)", meta["first_fy"], "year",
             "verified capex appraisal (_handoff/capex_appraisal.json)"),
            ("ConstrYrs", "Construction years", nc, "count", "verified capex appraisal"),
            ("NYrs", "Operating years appraised", N, "count", "verified capex appraisal"),
            ("DebtShare", "Debt share of capital spend", meta["terms"]["debt_share"], "pct", "verified capex appraisal"),
            ("ApprLoan", "Appraisal term loan (default amount of every option)", meta["metrics"]["Base"]["loan"], "money",
             "verified capex appraisal"),
            ("GrossCapex", "Gross capital cost of the project", meta["metrics"]["Base"]["gross_capex"], "money",
             "verified capex appraisal"),
            ("CorpRate", "Corporate income tax rate (first operating year)", corp, "pct2",
             "config/bangladesh-tax-tables.json via tax_tables.py"),
            ("AppFee", "BSEC application fee, Tk", allr["application_fee_bdt"], "money", "config/bsec-debt-rules.json"),
            ("AppFeeSME", "BSEC application fee (SME), Tk", allr["application_fee_sme_bdt"], "money", "config/bsec-debt-rules.json"),
            ("ConsentFee", "BSEC consent fee, % of issue", allr["consent_fee"], "pct2", "config/bsec-debt-rules.json"),
            ("ConsentFeeSus", "BSEC consent fee, green / sustainable, % of issue", allr["consent_fee_sustainable"], "pct2",
             "config/bsec-debt-rules.json"),
            ("MinRatingAll", "Minimum long-term rating, any issue", min_all, "text", "rule 3(1)(e)"),
            ("MinRatingPub", "Minimum long-term rating, public issue", pub["min_rating_long"], "text", "rule 3(2)(f)"),
            ("MinRatingPubSME", "Minimum long-term rating, public issue by an SME", pub["min_rating_sme_long"], "text", "rule 3(2)(f)"),
            ("MinEquity", "Public issue: minimum shareholders' equity, Tk", pub["min_equity_bdt"], "money", "rule 3(2)(a) as amended"),
            ("MinEquitySME", "Public issue: minimum equity (SME), Tk", pub["min_equity_sme_bdt"], "money", "rule 3(2)(a) as amended"),
            ("MaxDebtTA", "Public issue: maximum debt / tangible assets after the issue", pub["max_debt_to_tangible_assets"],
             "pct", "rule 3(2)(b)"),
            ("PriorFundsMin", "Public issue: share of earlier funds already used", pub["prior_funds_used"], "pct", "rule 3(2)(c)"),
            ("UWMin", "Public issue: minimum firm underwriting", pub["underwriting_firm_min"], "pct", "rule 6(2)"),
            ("UWFeeMax", "Public issue: maximum underwriting fee", pub["underwriting_fee_max"], "pct2", "rule 6(6)"),
            ("IMFeeMax", "Public issue: maximum issue management fee", pub["issue_management_fee_max"], "pct2", "rule 5(4)"),
            ("CancelUnder", "Public issue: cancelled if undersubscribed by more than", pub["cancel_if_undersubscribed_over"],
             "pct", "rule 5(4)"),
            ("IMOptionalUpTo", "Private offer: issue manager optional up to, Tk", priv["issue_manager_optional_up_to_bdt"],
             "money", "rule 5(1) as replaced 2026")]
    header_band(ws, 5, ["Parameter", "Value", "", "", "", "", "", "", "", "Source"])
    for i, (nm, lab, v, fmt, src) in enumerate(scal):
        r = 6 + i
        ws.cell(r, 2, lab).font = font()
        inp(ws.cell(r, 3), v, fmt)
        note(ws.cell(r, 11), src)
        name(nm, "Inputs", f"$C${r}")
    r0 = 6 + len(scal) + 1
    header_band(ws, r0, ["Year (t)", "FY", "Capital spend", "CFADS, Base", "Bank interest, Base", "", "Rating scale",
                         "Option type", "", "Source"], height=30)
    y0 = r0 + 1
    for k in range(T):
        r = y0 + k
        calc(ws.cell(r, 2), f"=ROW()-ROW($B${r0})", "count")
        calc(ws.cell(r, 3), f"=FirstFY+B{r}-1", "year")
        inp(ws.cell(r, 4), S["capex"][k], "money")
        inp(ws.cell(r, 5), S["cfads"][k], "money")
        inp(ws.cell(r, 6), bank_int[k], "money")
    note(ws.cell(y0, 11), "Capital spend, CFADS and bank interest by year: verified capex appraisal, Base scenario. "
         "CFADS already deducts tax computed with the bank interest.")
    yN = y0 + T - 1
    for nm, col in (("YearIdx", "B"), ("FYList", "C"), ("Capex", "D"), ("CFADS", "E"), ("BankInt", "F")):
        name(nm, "Inputs", f"${col}${y0}:${col}${yN}")
    order = rules["rating_order"]
    for k, rt in enumerate(order):
        inp(ws.cell(y0 + k, 8), rt, "text")
    name("RatingOrder", "Inputs", f"$H${y0}:$H${y0 + len(order) - 1}")
    for k, t_ in enumerate(TYPES):
        inp(ws.cell(y0 + k, 9), t_, "text")
        inp(ws.cell(y0 + k, 10), TYPE_LABEL[t_], "text")
    ws.column_dimensions["J"].width = 26
    name("TypeTable", "Inputs", f"$I${y0}:$J${y0 + len(TYPES) - 1}")

    # ------------------------------------------------------------------ Issuer
    ws = wb.create_sheet("Issuer")
    setup_sheet(ws, "Issuer facts for BSEC eligibility", "Input data from the options file (Issuer tab).", client,
                widths={"A": 2, "B": 78, "C": 22, "D": 14})
    header_band(ws, 5, ["Item", "Answer", "Yes?"])
    inames = {"credit_rating": "Rating", "sme": "SMEAns", "public_limited": "PublicLtd", "listed": "Listed",
              "shareholders_equity": "ShEquity", "existing_debt": "ExistDebt", "tangible_assets": "TangAssets",
              "cib_clean": "CIBAns", "ifrs_audited": "IFRS", "panel_auditor": "PanelAud", "subsidiary": "Subsidiary",
              "prior_funds_used": "PriorFunds", "sustainable_eligible": "Sustainable", "shariah_board": "Shariah",
              "deposit_rate": "DepositRate"}
    for i, (k, lab, _) in enumerate(ISSUER):
        r = 6 + i
        ws.cell(r, 2, lab).font = font()
        v = issuer.get(k)
        if k in ("shareholders_equity", "existing_debt", "tangible_assets", "prior_funds_used"):
            v = num(v)
        if k == "deposit_rate":
            v = dep
        inp(ws.cell(r, 3), v, "money" if k in ("shareholders_equity", "existing_debt", "tangible_assets") else
            ("pct2" if k == "deposit_rate" else "text" if not isinstance(v, (int, float)) else "num2"))
        name(inames[k], "Issuer", f"$C${r}")
        if k in ("sme", "public_limited", "listed", "cib_clean", "ifrs_audited", "panel_auditor", "subsidiary",
                 "sustainable_eligible", "shariah_board"):
            calc(ws.cell(r, 4), "=" + YES.format(c=f"C{r}"), "text")
            name("f" + inames[k].replace("Ans", ""), "Issuer", f"$D${r}")
    note(ws.cell(6 + len(ISSUER) + 1, 2), "Prior funds used may be entered as a share (0.9) or a percentage (90).")

    # ------------------------------------------------------------------ Options
    ws = wb.create_sheet("Options")
    setup_sheet(ws, "Financing options: terms", "Input data from the options file (Options tab). Blank amount = the "
                "appraisal term loan.", client, widths={"A": 2, "B": 50, **{chr(67 + j): 22 for j in range(len(results))}})
    header_band(ws, 5, ["Term"] + [f"Option {j + 1}" for j in range(len(results))])
    olab = ["Option", "Type", "Amount (blank = appraisal loan)", "Rate / coupon", "Tenor from start of operations (years)",
            "Grace (years)", "Repayment (equal_principal / annuity / bullet)", "Drawdown (with_capex / upfront)",
            "Upfront cost % (arranger, issue manager, underwriting, legal)", "Upfront fixed Tk (rating, legal, trustee set-up)",
            "Annual cost % of outstanding", "Annual fixed Tk (trustee, surveillance rating)", "Source / evidence"]
    ofmt = ["text", "text", "money", "pct2", "count", "count", "text", "text", "pct2", "money", "pct2", "money", "text"]
    src_opts = opts or [{"name": r["name"], "type": r["type"], "amount": None, "rate": r["rate"], "tenor": r["tenor"],
                         "grace": r["grace"], "repay": r["repay"], "draw": r["draw"], "up_pct": 0, "up_fixed": 0,
                         "ann_pct": 0, "ann_fixed": 0, "source": r.get("source", "")} for r in results]
    for i, (lab, key, fmt) in enumerate(zip(olab, OPT_ROWS, ofmt)):
        r = 6 + i
        ws.cell(r, 2, lab).font = font()
        for j, o in enumerate(src_opts):
            inp(ws.cell(r, 3 + j), o.get(key), fmt)
            ws.cell(r, 3 + j).alignment = Alignment(wrap_text=True, horizontal="right" if fmt != "text" else "left")
    orow = {k: 6 + i for i, k in enumerate(OPT_ROWS)}

    # ------------------------------------------------------------------ one schedule sheet per option
    used, cells = set(), []
    for j, res in enumerate(results):
        sh = _sheet_name(res["name"], used)
        ws = wb.create_sheet(sh)
        setup_sheet(ws, res["name"], "Schedule, costs of funds, cover and eligibility: all formulas on the input tabs (Tk)",
                    client, widths={"A": 2, "B": 44, "C": 16, **{chr(68 + i): 15 for i in range(18)}})
        oc = chr(67 + j)
        P = {}
        header_band(ws, 5, ["Terms (linked to Options)", "Value", "", "Results", "", "Value"])
        prm = [("name", "Option", f"=Options!{oc}{orow['name']}", "text"),
               ("type", "Type", f"=Options!{oc}{orow['type']}", "text"),
               ("amt", "Amount raised", f'=IF(Options!{oc}{orow["amount"]}="",ApprLoan,Options!{oc}{orow["amount"]})', "money"),
               ("r", "Rate / coupon", f"=Options!{oc}{orow['rate']}", "pct2"),
               ("ten", "Tenor from start of operations (years)", f"=Options!{oc}{orow['tenor']}", "count"),
               ("g", "Grace (years)", f"=Options!{oc}{orow['grace']}", "count"),
               ("rep", "Repayment", f"=Options!{oc}{orow['repay']}", "text"),
               ("draw", "Drawdown", f"=Options!{oc}{orow['draw']}", "text"),
               ("nrep", "Years repaying", None, "count"),
               ("uppct", "Upfront % incl. BSEC consent fee", None, "pct2"),
               ("upfix", "Upfront fixed incl. BSEC application fee, Tk", None, "money"),
               ("up", "Upfront costs, Tk", None, "money"),
               ("annpct", "Annual cost % of outstanding", f"=Options!{oc}{orow['ann_pct']}", "pct2"),
               ("annfix", "Annual fixed cost, Tk", f"=Options!{oc}{orow['ann_fixed']}", "money"),
               ("ann", "Annuity payment (annuity repayment only)", None, "money"),
               ("dep", "Rate earned on unspent proceeds", "=DepositRate", "pct2"),
               ("tax", "Corporate tax rate", "=CorpRate", "pct2")]
        for i, (k, lab, f, fmt) in enumerate(prm):
            P[k] = f"$C${6 + i}"
        C = P
        bank, pubf = f'{C["type"]}="bank_loan"', f'{C["type"]}="bond_public"'
        fx = {"nrep": f"={C['ten']}-{C['g']}",
              "uppct": f"=Options!{oc}{orow['up_pct']}+IF({bank},0,IF({C['type']}=\"green_bond_private\",ConsentFeeSus,ConsentFee))",
              "upfix": f"=Options!{oc}{orow['up_fixed']}+IF({bank},0,IF(fSME,AppFeeSME,AppFee))",
              "up": f"={C['uppct']}*{C['amt']}+{C['upfix']}",
              "ann": f'=IF(AND({C["rep"]}="annuity",{C["nrep"]}>0),{C["r"]}*{C["amt"]}/(1-(1+{C["r"]})^-{C["nrep"]}),0)'}
        for i, (k, lab, f, fmt) in enumerate(prm):
            ws.cell(6 + i, 2, lab).font = font()
            calc(ws.cell(6 + i, 3), f or fx[k], fmt)

        # schedule
        h0 = 6 + len(prm) + 2
        header_band(ws, h0, ["t", "FY", "Operating (1)", "Op. year", "Capital spend", "Debt-funded spend", "Opening",
                             "Drawn", "Interest", "Principal", "Closing", "Fees", "Unspent, opening", "Spent",
                             "Carry income", "Unspent, closing", "CFADS (tax adj.)", "Debt service", "DSCR",
                             "Cash after DS"], first_col=2, height=44)
        a = h0 + 1
        z = a + T - 1
        col = dict(zip(["t", "fy", "op", "oy", "capex", "need", "open", "draw", "int", "prin", "close", "fees",
                        "popen", "spend", "carry", "pclose", "cfads", "ds", "dscr", "cash"],
                       [chr(66 + i) for i in range(20)]))
        R = {k: f"${v}${a}:${v}${z}" for k, v in col.items()}
        repaid_ref = "$F$20"   # set below in the results block
        for k in range(T):
            y = a + k
            c = {kk: f"{v}{y}" for kk, v in col.items()}
            pv = {kk: f"{v}{y - 1}" for kk, v in col.items()}
            iy = y0 + k
            f = {"t": f"=Inputs!B{iy}", "fy": f"=Inputs!C{iy}", "op": f"=IF({c['t']}>ConstrYrs,1,0)", "oy": f"={c['t']}-ConstrYrs",
                 "capex": f"=Inputs!D{iy}", "need": f"=DebtShare*{c['capex']}*{C['amt']}/ApprLoan",
                 "open": "=0" if k == 0 else f"={pv['close']}",
                 "draw": f'=IF({C["draw"]}="with_capex",{c["need"]},IF({c["t"]}=1,{C["amt"]},0))',
                 "int": f'=IF({C["draw"]}="with_capex",{C["r"]}*({c["open"]}+0.5*{c["draw"]}),'
                        f'IF({c["t"]}=1,{C["r"]}*({c["open"]}+{c["draw"]}),{C["r"]}*{c["open"]}))',
                 "prin": f'=MIN({c["open"]}+{c["draw"]},IF(AND({c["op"]}=1,{c["oy"]}>{C["g"]},{c["oy"]}<={C["ten"]}),'
                         f'IF({C["rep"]}="equal_principal",{C["amt"]}/{C["nrep"]},IF({C["rep"]}="annuity",'
                         f'{C["ann"]}-{C["r"]}*{c["open"]},IF(AND({C["rep"]}="bullet",{c["oy"]}={C["ten"]}),'
                         f'{c["open"]}+{c["draw"]},0))),0))',
                 "close": f"={c['open']}+{c['draw']}-{c['prin']}",
                 "fees": f"={C['annpct']}*{c['open']}+IF({c['open']}+{c['draw']}>0,{C['annfix']},0)",
                 "popen": f'=IF({C["draw"]}="upfront",' + ("0" if k == 0 else pv["pclose"]) +
                          f'+IF({c["t"]}=1,{C["amt"]},0),0)',
                 "spend": f'=IF({C["draw"]}="upfront",MIN({c["need"]},{c["popen"]}),0)',
                 "carry": f'=IF({C["draw"]}="upfront",{C["dep"]}*({c["popen"]}-0.5*{c["spend"]}),0)',
                 "pclose": f"={c['popen']}-{c['spend']}",
                 "cfads": f"=IF({c['op']}=1,Inputs!E{iy}+({c['int']}+{c['fees']}-Inputs!F{iy})*{C['tax']},0)",
                 "ds": f"=IF({c['op']}=1,{c['int']}+{c['prin']}+{c['fees']},0)",
                 "dscr": f'=IF(AND({c["op"]}=1,{c["ds"]}>0,NOT(AND({C["rep"]}="bullet",{c["prin"]}>0))),{c["cfads"]}/{c["ds"]},"")',
                 "cash": f"=IF(AND({c['op']}=1,{c['fy']}<{repaid_ref}),MAX(0,{c['cfads']}-{c['ds']}),0)"}
            for kk, v in col.items():
                fmt = {"t": "count", "fy": "year", "op": "count", "oy": "count", "dscr": "ratio"}.get(kk, "money")
                calc(ws.cell(y, ord(v) - 64), f[kk], fmt)
        tot = z + 1
        ws.cell(tot, 2, "Total").font = font(bold=True)
        for kk in ("capex", "need", "draw", "int", "prin", "fees", "spend", "carry"):
            calc(ws.cell(tot, ord(col[kk]) - 64), f"=SUM({R[kk]})", "money", "total")

        # half-year cash-flow grid for the cost-of-funds IRRs (t = 0, 0.5, 1, ... : draws mid-year, payments year-end)
        g0 = tot + 2
        header_band(ws, g0, ["Half-year (h)", "Time (years)", "Year (t)", "Instrument, pre-tax", "Tax effect",
                             "Instrument, after tax", "Funds used, pre-tax", "Tax effect", "Funds used, after tax"],
                    first_col=2, height=44)
        ga, gz = g0 + 1, g0 + 1 + 2 * T
        IX = lambda kk, t: f"INDEX({R[kk]},{t})"  # noqa: E731
        for k in range(2 * T + 1):
            y = ga + k
            hh, tt = f"B{y}", f"D{y}"
            calc(ws.cell(y, 2), f"=ROW()-ROW($B${g0})-1", "count")
            calc(ws.cell(y, 3), f"={hh}/2", "num2")
            calc(ws.cell(y, 4), f"=ROUNDUP({hh}/2,0)", "count")
            pay = f"({IX('int', tt)}+{IX('prin', tt)}+{IX('fees', tt)})"
            calc(ws.cell(y, 5), f'=IF({hh}=0,-{C["up"]}+IF({C["draw"]}="upfront",{C["amt"]},0),IF(ISODD({hh}),'
                                f'IF({C["draw"]}="with_capex",{IX("draw", tt)},0),-{pay}))', "money")
            calc(ws.cell(y, 6), f"=IF({hh}=0,{C['up']}*{C['tax']},IF(ISODD({hh}),0,({IX('int', tt)}+{IX('fees', tt)})*{C['tax']}))", "money")
            calc(ws.cell(y, 7), f"=E{y}+F{y}", "money")
            calc(ws.cell(y, 8), f"=IF({hh}=0,-{C['up']},IF(ISODD({hh}),IF({tt}<=ConstrYrs,{IX('need', tt)},0),-{pay}+{IX('carry', tt)}))", "money")
            calc(ws.cell(y, 9), f"=IF({hh}=0,{C['up']}*{C['tax']},IF(ISODD({hh}),0,({IX('int', tt)}+{IX('fees', tt)}-{IX('carry', tt)})*{C['tax']}))", "money")
            calc(ws.cell(y, 10), f"=H{y}+I{y}", "money")
        irr = lambda cl: f'=IFERROR((1+IRR(${cl}${ga}:${cl}${gz}))^2-1,"n/a")'  # noqa: E731

        # eligibility (formulas on Issuer and the BSEC parameters)
        e0 = gz + 2
        header_band(ws, e0, ["Eligibility check", "", "", "Result", "Detail", "", "", "", "", "Rule"], first_col=2, height=18)
        amt, typ = C["amt"], C["type"]
        rk = "MATCH(UPPER(SUBSTITUTE(Rating&\"\",\" \",\"\")),RatingOrder,0)"
        nk = (f"(MATCH(IF({pubf},IF(fSME,MinRatingPubSME,MinRatingPub),MinRatingAll),RatingOrder,0)"
              f"+IF(AND(fSME,NOT({pubf})),1,0))")
        ratio = f"(ExistDebt+{amt})/(TangAssets+GrossCapex)"
        pf = "IF(PriorFunds>1,PriorFunds%,PriorFunds)"
        mineq = "IF(fSME,MinEquitySME,MinEquity)"
        checks = [
            ("Bank checks", f'=IF({bank},"INFO","n/a")',
             '="see the bank project proposal (single-borrower limit, CRM, ESRM)"', "BRPD 01/2022; CRM"),
            ("Credit rating", f'=IF({bank},"n/a",IF(ISNA({rk}),"WARN",IF({rk}<={nk},"OK","FAIL")))',
             f'=IF(ISNA({rk}),"no indicative rating: obtain one from a BSEC-registered agency",Rating&" vs minimum "&'
             f'INDEX(RatingOrder,{nk})&IF(fSME," (SME relaxation)",""))', "rule 3(1)(e) / 3(2)(f)"),
            ("CIB: issuer, directors, sponsors, CEO unclassified",
             f'=IF({bank},"n/a",IF(fCIB,"OK",IF({NO.format(c="CIBAns")},"FAIL","WARN")))', '=IF(CIBAns="","not stated",CIBAns&"")',
             "rule 3(1)(j)"),
            ("IFRS statements audited under ISA", f'=IF({bank},"n/a",IF(fIFRS,"OK",IF({NO.format(c="IFRS")},"FAIL","WARN")))',
             '=IF(IFRS="","not stated",IFRS&"")', "rule 3(1)(f)"),
            ("Trustee, board approval, charge over assets, IM (Schedule B), trust deed (Schedule C)",
             f'=IF({bank},"n/a","INFO")', '="documents to prepare; trustee BSEC-registered and independent"',
             "rules 3(1)(c),(d),(g); 13(3)(e)"),
            ("Public limited company", f'=IF(NOT({pubf}),"n/a",IF(fPublicLtd,"OK","FAIL"))',
             '="a public issue needs a public limited company"', "rule 3(2)(a)"),
            ("Minimum equity", f'=IF(NOT({pubf}),"n/a",IF(ShEquity="","WARN",IF(ShEquity>={mineq},"OK","FAIL")))',
             f'=IF(ShEquity="","not stated","Tk "&TEXT(ShEquity,"#,##0"))&" vs Tk "&TEXT({mineq},"#,##0")',
             "rule 3(2)(a) as amended"),
            ("Debt / tangible assets after the issue",
             f'=IF(NOT({pubf}),"n/a",IF(OR(ExistDebt="",TangAssets=""),"WARN",IF({ratio}<=MaxDebtTA,"OK","FAIL")))',
             f'=IF(OR(ExistDebt="",TangAssets=""),"existing debt or tangible assets not stated",TEXT({ratio},"0.0%")&'
             f'" vs maximum "&TEXT(MaxDebtTA,"0%"))', "rule 3(2)(b)"),
            ("Funds raised earlier already used",
             f'=IF(NOT({pubf}),"n/a",IF(PriorFunds="","OK",IF({pf}>=PriorFundsMin,"OK","FAIL")))',
             f'=IF(PriorFunds="","no earlier issue",TEXT({pf},"0%")&" vs minimum "&TEXT(PriorFundsMin,"0%"))', "rule 3(2)(c)"),
            ("BSEC panel auditor", f'=IF(NOT({pubf}),"n/a",IF(fPanelAud,"OK","WARN"))',
             '=IF(PanelAud="","not stated",PanelAud&"")', "rule 3(2)(e)"),
            ("Parent guarantee", f'=IF(AND({pubf},fSubsidiary),"INFO","n/a")', '="the parent must guarantee the issue"',
             "rule 3(2)(d)"),
            ("Underwriting and issue management", f'=IF({pubf},"INFO","n/a")',
             '="at least "&TEXT(UWMin,"0%")&" firm underwriting (fee <= "&TEXT(UWFeeMax,"0.00%")&"); issue management '
             'fee <= "&TEXT(IMFeeMax,"0.00%")&"; cancelled if more than "&TEXT(CancelUnder,"0%")&" undersubscribed"',
             "rules 5(4), 6(2),(6)"),
            ("Issue manager (private offer)", f'=IF(OR({bank},{pubf}),"n/a","INFO")',
             f'=IF({amt}<=IMOptionalUpTo,"optional (trustee reports use of proceeds)","required: the private offer is '
             f'above Tk "&TEXT(IMOptionalUpTo,"#,##0"))', "rule 5(1) as replaced 2026"),
            ("Shari'ah pronouncement and Investment Sukuk Rules 2019",
             f'=IF({typ}="sukuk_private",IF(fShariah,"OK","FAIL"),"n/a")', '=IF(Shariah="","not stated",Shariah&"")',
             "rule 3(1)(l)"),
            ("Eligible green project, framework and external reviewer",
             f'=IF({typ}="green_bond_private",IF(fSustainable,"OK","FAIL"),"n/a")',
             '=IF(Sustainable="","not stated",Sustainable&"")&"; consent fee "&TEXT(ConsentFeeSus,"0.00%")&" instead of "&TEXT(ConsentFee,"0.00%")',
             "rules 4(3), 4(3A), Schedule E"),
            ("Tenor within the appraisal", f'=IF({C["ten"]}<=NYrs,"OK","FAIL")',
             f'={C["ten"]}&" years after start of operations vs "&NYrs&" appraised years"', "")]
        for i, (lab, res_f, det_f, rule) in enumerate(checks):
            y = e0 + 1 + i
            ws.cell(y, 2, lab).font = font(size=9)
            calc(ws.cell(y, 5), res_f, "text")
            ws.cell(y, 5).font = font(bold=True, size=9)
            calc(ws.cell(y, 6), det_f, "text")
            ws.cell(y, 6).alignment = Alignment(horizontal="left")
            ws.cell(y, 6).font = font(size=9)
            ws.cell(y, 11, rule).font = font(MUTED, size=9)
        er = f"$E${e0 + 1}:$E${e0 + len(checks)}"
        ok_flag_format(ws, er)

        # results block (E..F, beside the terms)
        out = [("up", "Upfront costs incl. BSEC fees", f"={C['up']}", "money"),
               ("all_in_pre_tax", "Cost of the instrument before tax", irr("E"), "pct2"),
               ("all_in_after_tax", "Cost of the instrument after tax", irr("G"), "pct2"),
               ("effective_pre_tax", "Effective cost on funds used, before tax", irr("H"), "pct2"),
               ("effective_after_tax", "Effective cost on funds used, after tax", irr("J"), "pct2"),
               ("idc_net", "Interest during construction net of carry",
                f"=SUMPRODUCT((1-{R['op']})*({R['int']}+{R['fees']}-{R['carry']}))", "money"),
               ("equity_needed", "Equity needed during construction",
                f"=SUMPRODUCT((1-{R['op']})*{R['capex']})-{C['amt']}+$F$11+{C['up']}", "money"),
               ("total_interest", "Total interest", f"=SUM({R['int']})", "money"),
               ("total_fees", "Total fees", f"={C['up']}+SUM({R['fees']})", "money"),
               ("carry_income", "Carry income", f"=SUM({R['carry']})", "money"),
               ("dscr_min", "Minimum DSCR (excl. any bullet)", f'=IF(COUNT({R["dscr"]})=0,"n/a",MIN({R["dscr"]}))', "ratio"),
               ("dscr_avg", "Average DSCR", f'=IF(COUNT({R["dscr"]})=0,"n/a",AVERAGE({R["dscr"]}))', "ratio"),
               ("bullet", "Bullet redemption", f'=IF(AND({C["rep"]}="bullet",{C["ten"]}<=NYrs),INDEX({R["prin"]},ConstrYrs+{C["ten"]}),0)', "money"),
               ("sinking_fund_per_year", "Sinking fund per year before the bullet",
                f'=IF($F$18>0,$F$18/MAX(1,COUNTIFS({R["op"]},1,{R["fy"]},"<"&$F$20)),"n/a")', "money"),
               ("repaid_fy", "Repaid by (FY)", f"=FirstFY+ConstrYrs+{C['ten']}-1", "year"),
               ("eligible", "BSEC / bank eligibility", f'=IF(COUNTIF({er},"FAIL")=0,"OK","FAIL")', "text")]
        for i, (k, lab, f, fmt) in enumerate(out):
            y = 6 + i
            ws.cell(y, 5, lab).font = font(bold=k in ("effective_after_tax", "dscr_min", "eligible"))
            calc(ws.cell(y, 6), f, fmt)
            P["out_" + k] = f"$F${y}"
        assert P["out_idc_net"] == "$F$11" and P["out_bullet"] == "$F$18" and P["out_repaid_fy"] == "$F$20"
        ok_flag_format(ws, P["out_eligible"].replace("$", ""))
        ws.column_dimensions["E"].width = 40
        flags(ws)
        ws.freeze_panes = "C6"
        cells.append((sh, P))

    # ------------------------------------------------------------------ Comparison (links only)
    ws = cmp_ws
    setup_sheet(ws, "Financing options compared", st, client,
                widths={"A": 2, "B": 50, **{chr(67 + i): 18 for i in range(len(results))}})
    header_band(ws, 5, ["Measure"] + [f"=Options!{chr(67 + j)}{orow['name']}" for j in range(len(results))], height=44)
    lines = [("Type", lambda q, P: f"=VLOOKUP({q}!{P['type']},TypeTable,2,FALSE)", "text"),
             ("Amount", lambda q, P: f"={q}!{P['amt']}", "money"),
             ("Rate / coupon", lambda q, P: f"={q}!{P['r']}", "pct2"),
             ("Tenor from start of operations (years)", lambda q, P: f"={q}!{P['ten']}", "count"),
             ("Repayment", lambda q, P: f"={q}!{P['rep']}", "text"),
             ("Drawdown", lambda q, P: f"={q}!{P['draw']}", "text")]
    for k, lab in (("up", "Upfront costs incl. BSEC fees"), ("all_in_pre_tax", "Cost of the instrument before tax (coupon + fees)"),
                   ("all_in_after_tax", "Cost of the instrument after tax"),
                   ("effective_pre_tax", "Effective cost on funds used, before tax (net of carry)"),
                   ("effective_after_tax", "Effective cost on funds used, after tax: ranking basis"),
                   ("idc_net", "Interest during construction net of carry income"),
                   ("equity_needed", "Equity needed during construction"), ("total_interest", "Total interest"),
                   ("total_fees", "Total fees"), ("dscr_min", "Minimum DSCR (excl. any bullet)"), ("dscr_avg", "Average DSCR"),
                   ("bullet", "Bullet redemption")):
        fmt = "pct2" if "tax" in k else "ratio" if "dscr" in k else "money"
        lines.append((lab, (lambda kk: lambda q, P: f"={q}!{P['out_' + kk]}")(k), fmt))
    lines += [("Repaid by", lambda q, P: f'="FY"&{q}!{P["out_repaid_fy"]}', "text"),
              ("BSEC / bank eligibility", lambda q, P: f"={q}!{P['out_eligible']}", "text")]
    last = chr(66 + len(results))
    el_row, eff_row = 6 + len(lines) - 1, 6 + [lab for lab, _, _ in lines].index(
        "Effective cost on funds used, after tax: ranking basis")
    for i, (lab, fn, fmt) in enumerate(lines):
        r = 6 + i
        ws.cell(r, 2, lab).font = font(bold=r in (el_row, eff_row) or lab.startswith("Minimum DSCR"))
        for j, (sh, P) in enumerate(cells):
            calc(ws.cell(r, 3 + j), fn(_q(sh), P), fmt, "link")
    rr = 6 + len(lines)
    ws.cell(rr, 2, "Rank (eligible, by effective after-tax cost)").font = font(bold=True)
    for j in range(len(results)):
        c = chr(67 + j)
        calc(ws.cell(rr, 3 + j), f'=IF(AND({c}{el_row}="OK",ISNUMBER({c}{eff_row})),COUNTIFS($C${el_row}:${last}${el_row},"OK",'
                                 f'$C${eff_row}:${last}${eff_row},"<"&{c}{eff_row})+1,"")', "count")
    rec = rr + 1
    ws.cell(rec, 2, "Recommended (cheapest eligible after tax)").font = font(NAVY, bold=True)
    calc(ws.cell(rec, 3), f'=IFERROR(INDEX($C$5:${last}$5,MATCH(1,$C${rr}:${last}${rr},0)),"none eligible")', "text", "formula")
    ws.cell(rec, 3).alignment = Alignment(horizontal="left")
    ok_flag_format(ws, f"C{el_row}:{last}{el_row}")
    calc(ws.cell(rec + 2, 2), '="Corporate tax rate "&TEXT(CorpRate,"0.0%")&"; unspent proceeds earn "&TEXT(DepositRate,"0.00%")'
                              '&" before tax. Every figure is a formula on the Inputs, Issuer and Options tabs."', "text")
    ws.cell(rec + 2, 2).font = font(MUTED, italic=True, size=9)
    ws.cell(rec + 2, 2).alignment = Alignment(horizontal="left")
    ws.cell(rec + 3, 2, "Checked on every build: Excel recalculation = scripts/capex/financing.py engine "
            "(see _handoff/financing_options.json, excel_check).").font = font(MUTED, italic=True, size=9)
    out_dir = os.path.join(root, brlib.MODULE_DIRS["Plan"])
    os.makedirs(out_dir, exist_ok=True)
    path = brlib.safe_save(wb.save, os.path.join(out_dir, f"{eng}_Financing_Options_{ccy}.xlsx"))
    return path, [(sh, P) for sh, P in cells], {"recommended": f"Comparison!C{rec}", "rank_row": rr}


def hardcode_audit(path):
    sys.path.insert(0, os.path.join(SCRIPTS, "model5y"))
    import verify_model
    verify_model.INPUT_TABS, verify_model.TEXT_TABS = set(INPUT_TABS), set()
    return verify_model.hardcode_audit(path)


def verify_xlsx(path, cells, extra, results, recommended):
    """Recalculate in desktop Excel, compare every result with the Python engine, then save the workbook with the
    calculated values (so viewers that do not recalculate still show the figures)."""
    typed, literals = hardcode_audit(path)
    out = {"typed_outside_inputs": typed[:20], "literals_in_formulas": literals[:20], "mismatches": []}
    try:
        import win32com.client as win32
        xl = win32.DispatchEx("Excel.Application")
    except Exception as ex:  # noqa: BLE001
        out["result"] = "NOT RUN (desktop Excel not available: %s)" % ex
        return out
    xl.Visible, xl.DisplayAlerts = False, False
    try:
        wb = xl.Workbooks.Open(os.path.abspath(path))
        xl.CalculateFull()
        keys = [("upfront", "up", 0.5), ("all_in_pre_tax", "all_in_pre_tax", 1e-6), ("all_in_after_tax", "all_in_after_tax", 1e-6),
                ("effective_pre_tax", "effective_pre_tax", 1e-6), ("effective_after_tax", "effective_after_tax", 1e-6),
                ("idc_net", "idc_net", 0.5), ("equity_needed", "equity_needed", 0.5), ("total_interest", "total_interest", 0.5),
                ("total_fees", "total_fees", 0.5), ("carry_income", "carry_income", 0.5), ("dscr_min", "dscr_min", 1e-6),
                ("dscr_avg", "dscr_avg", 1e-6), ("bullet", "bullet", 0.5), ("repaid_fy", "repaid_fy", 0)]
        for (sh, P), res in zip(cells, results):
            w = wb.Worksheets(sh)
            for rk, xk, t in keys:
                xv = w.Range(P["out_" + xk].replace("$", "")).Value
                pv = res.get(rk)
                if pv is None:
                    ok = xv in ("n/a", None)
                else:
                    ok = isinstance(xv, (int, float)) and abs(xv - pv) <= t
                if not ok:
                    out["mismatches"].append(f"{sh}: {rk} Excel {xv} vs engine {pv}")
            xe = w.Range(P["out_eligible"].replace("$", "")).Value == "OK"
            if xe != res["eligible"]:
                out["mismatches"].append(f"{sh}: eligible Excel {xe} vs engine {res['eligible']}")
            if res.get("rank"):
                xr = wb.Worksheets("Comparison").Cells(extra["rank_row"], 3 + cells.index((sh, P))).Value
                if xr != res["rank"]:
                    out["mismatches"].append(f"{sh}: rank Excel {xr} vs engine {res['rank']}")
        xrec = wb.Worksheets("Comparison").Range(extra["recommended"]).Value
        if (recommended or "none eligible") != xrec:
            out["mismatches"].append(f"recommended: Excel {xrec} vs engine {recommended}")
        wb.Save()
        wb.Close(False)
    finally:
        xl.Quit()
    bad = out["mismatches"] or typed or literals
    out["result"] = "FAIL" if bad else "PASS"
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--input")
    ap.add_argument("--make-template")
    ap.add_argument("--as-of")
    a = ap.parse_args(argv)
    meta = json.load(open(os.path.join(a.root, "_handoff", "capex_appraisal.json"), encoding="utf-8"))
    if a.make_template:
        print("[Plan] Financing options template:", make_template(a.make_template, meta))
        return 0
    path, out = build(a.root, a.input, a.as_of)
    print("[Plan] Financing options:", path)
    for r in out["options"]:
        print(f"  {r['name']:38s} effective after-tax {r['effective_after_tax'] or 0:.2%}  min DSCR {r['dscr_min'] or 0:.2f}x  "
              f"equity Tk {r['equity_needed']:,.0f}  {'eligible' if r['eligible'] else 'NOT eligible'}")
    print("[Plan] Recommended (cheapest eligible after tax):", out["recommended"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
