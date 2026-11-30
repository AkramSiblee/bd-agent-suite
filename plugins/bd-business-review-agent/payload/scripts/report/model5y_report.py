"""Reporting module (5): memo (Word) and deck (PowerPoint) for a 5-year integrated model (Plan + Value).

Calculates nothing. Every figure comes from _handoff/model5y_results.json, which verify_model.py reads back from the
model after desktop Excel recalculates it (all three scenarios). Text about the business comes from the industry
definition; assumptions and their sources from the client's input file. Writes:
  <engagement>/3_Plan/<engagement>_5Y_Memo_<CCY>.docx          (English)
  <engagement>/3_Plan/<engagement>_5Y_Memo_<CCY>_BN.docx       (Bangla: --lang bn, or report_language in the
  <engagement>/3_Plan/<engagement>_5Y_Deck_<CCY>[_BN].pptx       client profile; see scripts/report/i18n.py)

    python scripts/report/model5y_report.py <engagement_root> [as_of] [--lang en|bn]
Run scripts/model5y/verify_model.py first (the report refuses stale or missing results).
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

import importlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, SCRIPTS)
sys.path.insert(0, os.path.join(SCRIPTS, "model5y"))
sys.path.insert(0, os.path.join(SCRIPTS, "model5y", "industries"))
import brlib  # noqa: E402
from docx_kit import MemoDoc  # noqa: E402
from i18n import Lang  # noqa: E402
from inputs import common_sections, read_inputs  # noqa: E402
from pptx.dml.color import RGBColor  # noqa: E402
from pptx.enum.chart import XL_CHART_TYPE  # noqa: E402
from pptx_kit import Deck  # noqa: E402
from stamp import firm_profile, reporting_stamp  # noqa: E402

SC = ("Base", "Downside", "Upside")
INDUSTRY_MODULES = {"retail-ecommerce": "retail_ecommerce", "solar-pv": "solar_pv", "oil-gas": "oil_gas",
                    "utility-electric": "utility_electric", "manufacturing": "manufacturing", "construction": "construction",
                    "real-estate": "real_estate", "restaurants": "restaurants", "healthcare-dental": "healthcare_dental",
                    "professional-services": "professional_services", "saas": "saas"}


# ---------------------------------------------------------------------------------------------- formatting
def fmtv(L, v, fmt):
    if v is None or v == "":
        return "–"
    if isinstance(v, str):
        return L.tr(v)
    return {"money": L.money, "count": L.money, "pct": L.pct, "pct2": lambda a: L.pct(a, 2),
            "money2": lambda a: L.money(a, 2), "num2": lambda a: L.money(a, 2),
            "factor": lambda a: L.digits(f"{a:,.4f}"), "ratio": L.x}.get(fmt, L.money)(v)


def overview_part(spec, heading):
    """Lines under one '## heading' of the industry OVERVIEW."""
    out, on = [], False
    for line in spec.OVERVIEW:
        if line.startswith("##"):
            on = line.lstrip("# ").strip().lower().startswith(heading.lower())
            continue
        if on:
            out.append(line)
    return out


# ---------------------------------------------------------------------------------------------- data
def load(root):
    meta = json.load(open(os.path.join(root, "_handoff", "model5y.json"), encoding="utf-8"))
    path = os.path.join(root, "_handoff", "model5y_results.json")
    if not os.path.exists(path) or os.path.getmtime(path) < os.path.getmtime(os.path.join(root, "3_Plan", meta["workbook"])):
        raise SystemExit("[Reporting] FAIL: model results missing or older than the workbook. Run "
                         "scripts/model5y/verify_model.py on this engagement first.")
    res = json.load(open(path, encoding="utf-8"))
    spec = importlib.import_module(INDUSTRY_MODULES[meta["industry"]])
    v = read_inputs(meta["input"], spec)
    return meta, res, spec, v


def findings(L, meta, res, v, ccy, Y):
    """Plain-language findings, liquidity and covenants first. Text only — every number is read from the model."""
    t, n, m, pct, x = L.tr, L.money, L.big, L.pct, L.x
    B, D = res["Base"], res["Downside"]
    Ln, co = B["lines"], v["company"]
    out = []
    peak = max(Ln["rev_close"][1:])
    limit = co.get("revolver_limit") or 0
    if B["checks"].get("Cash at or above the minimum") == "OK":
        out.append((t("Funding"), t("The Base case is funded: cash stays at or above the {mn} {ccy} minimum", mn=n(co["min_cash"]),
                                    ccy=ccy) + " "
                    + (t("with a peak revolver draw of {pk} {ccy} of {lim} {ccy}.", pk=n(peak), lim=n(limit), ccy=ccy)
                       if peak > 0 else t("without drawing the revolver."))))
    else:
        low = min(Ln["bs_cash"][1:])
        out.append((t("Funding"), t("The Base case is NOT fully funded: the revolver reaches its {lim} {ccy} limit and cash "
                                    "falls to {low} {ccy}. The plan needs more equity, debt or a lower spend.",
                                    lim=n(limit), low=n(low), ccy=ccy)))
    for scen, R in (("Base", B), ("Downside", D)):
        dscr_bad = [Y[i] for i in range(5) if R["lines"]["rt_dscr_test"][i + 1] == "BREACH"]
        lev_bad = [Y[i] for i in range(5) if R["lines"]["rt_lev_test"][i + 1] == "BREACH"]
        if dscr_bad or lev_bad:   # name only the covenant(s) actually breached, each with its own years
            what = ([t("DSCR below the {d} minimum in {yrs}", d=x(co["min_dscr"]), yrs=", ".join(dscr_bad))] if dscr_bad
                    else []) + ([t("funded debt / EBITDA above the {lv} maximum in {yrs}", lv=x(co["max_debt_ebitda"]),
                                   yrs=", ".join(lev_bad))] if lev_bad else [])
            out.append((t("Covenants"), t("{scen}: lender covenant breached: {what}.", scen=t(scen), what="; ".join(what))))
        elif scen == "Base":
            ds = [d for d, tt in zip(Ln["rt_dscr"][1:], Ln["rt_dscr_test"][1:]) if tt != "n/a"]
            out.append((t("Covenants"), t("Base: covenants met every year") + " "
                        + (t("(lowest DSCR {d}).", d=x(min(ds))) if ds else t("(no debt service to test)."))))
    if D["checks"].get("Cash at or above the minimum") != "OK":
        out.append((t("Downside"), t("In the Downside, cash falls to {low} {ccy} — the plan needs a contingency (cost cuts, "
                                     "equity or a larger facility).", low=n(min(D["lines"]["bs_cash"][1:])), ccy=ccy)))
    rev, eb = Ln["is_revenue"], Ln["ebitda"]
    m1, m5 = (eb[1] / rev[1] if rev[1] else 0), (eb[5] / rev[5] if rev[5] else 0)
    growth = (rev[5] / rev[1]) ** 0.25 - 1 if rev[1] > 0 and rev[5] > 0 else 0
    out.append((t("Growth"), t("Revenue {r1} in {y1} to {r5} in {y5} ({g} a year); EBITDA margin {m1} to {m5}.",
                               r1=m(rev[1]), y1=Y[0], r5=m(rev[5]), y5=Y[4], g=pct(growth), m1=pct(m1), m5=pct(m5))))
    s = B["scalars"]
    tv = s.get("tv_share") or 0
    out.append((t("Value"), t("Indicated equity value (weighted, Base) {lo} to {hi}, mid {mid} (Downside mid {dm}, Upside "
                              "mid {um}).", lo=m(s["eq_low"]), hi=m(s["eq_high"]), mid=m(s["eq_mid"]),
                              dm=m(D["scalars"]["eq_mid"]), um=m(res["Upside"]["scalars"]["eq_mid"]))
                + ((" " + t("The terminal value is {tv} of DCF enterprise value: the value rests on the long term.",
                            tv=pct(tv, 0))) if tv > 0.75 else "")))
    ev = []
    if B["checks"].get("Benchmarks have a citation") == "REVIEW":
        ev.append(t("benchmark assumptions without a citation"))
    if B["checks"].get("Tax rates from official sources") == "REVIEW":
        ev.append(t("tax-table rates resting on a secondary source"))
    if B["checks"].get("Accounting framework supported") == "REVIEW":
        ev.append(t("an IFRS framework (IFRS 16 leases not modelled; rent expensed)"))
    low = [k for k, e in v["base"].items() if (e.get("confidence") or "").upper() == "LOW"]
    if low:
        ev.append(t("{k} LOW-confidence assumption(s)", k=L.digits(len(low))))
    if ev:
        out.append((t("Evidence"), t("Before relying on the plan, resolve: {items}.", items="; ".join(ev))))
    return out


def driver_labels(spec):
    return {dv["key"]: dv for _, ds in list(spec.SECTIONS) + common_sections(spec) for dv in ds}


# ---------------------------------------------------------------------------------------------- build
def build(root, as_of=None, lang=None):
    meta, res, spec, v = load(root)
    prof = firm_profile()
    L = lang if isinstance(lang, Lang) else Lang.for_engagement(root, prof, override=lang)
    t, n, m, pct, x = L.tr, L.money, L.big, L.pct, L.x
    co = v["company"]
    eng, ccy_code, client = co["engagement_id"], co["currency"], co["client_name"]
    ccy = t(ccy_code)   # displayed currency (Bangla: টাকা); file names keep the ISO code
    fy1 = int(co["first_fy"])
    Y = [L.fy(fy1 + i) for i in range(5)]
    Ys = [y[2:] for y in Y] if not L.bn else [L.digits(f"{(fy1 + i - 1) % 100:02d}-{(fy1 + i) % 100:02d}") for i in range(5)]
    fy_txt = f"{Y[0]} – {Y[4]}" if L.bn else f"{Y[0]}-{Y[4]}"
    sfx = "" if L.code == "en" else f"_{L.code.upper()}"
    fofi = "fofi_projection" if str(co.get("fofi_type", "")).lower() == "projection" else "fofi_forecast"
    st = reporting_stamp("Plan", eng, as_of or meta["generated"], extra=["valuation support from the Value module"]
                         + ([f"language {L.code}"] if L.code != "en" else []))
    F = findings(L, meta, res, v, ccy, Y)
    B = res["Base"]
    Ln, S = B["lines"], B["scalars"]
    lab = meta["labels"]
    out_dir = os.path.join(root, "3_Plan")
    kind = t("projection") if fofi == "fofi_projection" else t("forecast")
    kind_cap = t("Projection") if fofi == "fofi_projection" else t("Forecast")
    basis_line = t("{fw} (Bangladesh); {ccy}; fiscal years ending {fye}; {kind}", fw=co["framework"], ccy=ccy,
                   fye=t(str(co.get("fy_end"))), kind=kind)
    methods = meta["methods"]
    mname = {"dcf": t("Discounted cash flow"), "ccf": t("Capitalized cash flow (tax-depreciation shield)"),
             "market": t("Market multiples (EV / revenue)") if meta["market_basis"] == "revenue" else t("Market multiples (EV / EBITDA)")}
    val_rows = [[mname["dcf"], m(S["eq_dcf"])]] + ([[mname["ccf"], m(S["eq_ccf"])]] if "ccf" in methods else []) + \
               [[mname["market"], m(S["eq_mkt"])]]
    disc = {k: L.disclaimer(prof, k) for k in (fofi, "valuation_support", "tax_estimates")}

    def dtext(k):
        txt, en = disc[k]
        return txt + (f" [{t('English original, which governs')}: {en}]" if en else "")

    def row(label, key, f=n, R=None):
        R = R or Ln
        return [label] + [f(R[key][i + 1]) for i in range(5)]

    summary_rows = [row(t("Revenue"), "is_revenue"), row(t(lab["gp"]), "is_gross_profit"), row(t("EBITDA"), "ebitda"),
                    [t("EBITDA margin")] + [pct(Ln["ebitda"][i + 1] / Ln["is_revenue"][i + 1]) if Ln["is_revenue"][i + 1] else "–"
                                            for i in range(5)],
                    row(t("Net income"), "net_income"), row(t("Free cash flow"), "fcf"), row(t("Cash, year-end"), "bs_cash"),
                    row(t("Funded debt, year-end"), "debt_total")]
    scen_rows = []
    for s_ in SC:
        R = res[s_]
        brs = sum(1 for i in range(5) if "BREACH" in (R["lines"]["rt_dscr_test"][i + 1], R["lines"]["rt_lev_test"][i + 1]))
        scen_rows.append([t(s_), m(R["lines"]["is_revenue"][5]), m(sum(R["lines"]["ebitda"][1:])), m(sum(R["lines"]["fcf"][1:])),
                          m(min(R["lines"]["bs_cash"][1:])), m(max(R["lines"]["rev_close"][1:])), L.digits(brs),
                          m(R["scalars"]["eq_mid"])])
    kpi_rows = [[t(label)] + [fmtv(L, Ln.get("rt_" + key, [None] * 6)[i + 1], fmt) for i in range(5)]
                for key, label, fmt in meta["kpis"]]

    def tested(key, test):
        return [x(Ln[key][i + 1]) if Ln[test][i + 1] != "n/a" else t("n/a") for i in range(5)]
    cov_rows = [[t("DSCR")] + tested("rt_dscr", "rt_dscr_test"), [t("DSCR test")] + [t(a) for a in Ln["rt_dscr_test"][1:]],
                [t("Funded debt / EBITDA")] + tested("rt_lev", "rt_lev_test"),
                [t("Leverage test")] + [t(a) for a in Ln["rt_lev_test"][1:]],
                row(t("Revolver, year-end"), "rev_close")]
    key_drivers = []
    for _, ds in spec.SECTIONS:
        for dv in ds:
            e = v["base"].get(dv["key"], {})
            key_drivers.append([t(dv["label"])] + [fmtv(L, a, dv["fmt"]) for a in (e.get("y") or [None] * 5)]
                               + [e.get("source") or "", t(e.get("confidence") or "")])
    big_unit = L.big_unit()

    # ------------------------------------------------------------------ memo
    M = MemoDoc(prof, lang=L)
    para, bullet, table = M.para, M.bullet, M.table
    M.cover(client, t("5-year financial plan and valuation support — {p}", p=fy_txt), [
        (t("Industry"), t(spec.NAME)), (t("Period"), t("{p} (annual)", p=fy_txt)),
        (t("Reporting currency"), t("{ccy} (all figures in {ccy})", ccy=ccy)),
        (t("Basis"), basis_line),
        (t("Model"), t("{wb} (formula-driven; recalculated in Excel for every scenario)", wb=meta["workbook"])),
        (t("Basis of preparation"), dtext(fofi))])
    M.doc.add_heading(t("1. Summary"), 1)
    table([t("Base case ({ccy})", ccy=ccy)] + Y, summary_rows, widths=[4.6] + [2.4] * 5, bold_rows=(0, 2))
    para(t("What to focus on, in priority order:"), bold=True)
    for lead, text in F:
        bullet(" " + text, lead + ":")
    M.doc.add_heading(t("2. The business and what drives it"), 1)
    for line in overview_part(spec, "What this business is"):
        para(t(line))
    para(t("Driver tree:"), bold=True)
    for line in overview_part(spec, "How it makes money"):
        bullet(" " + t(line))
    para(t("Key drivers (Base case):"), bold=True)
    table([t("Driver")] + Y + [t("Source"), t("Conf.")], key_drivers, widths=[5.6] + [1.55] * 5 + [2.2, 1.3])
    M.doc.add_heading(t("3. Scenarios"), 1)
    table([t("Scenario"), t("Revenue {y}", y=Y[4]), t("EBITDA (5 yrs)"), t("Free cash flow (5 yrs)"), t("Lowest cash"),
           t("Peak revolver"), t("Covenant breaches (yrs)"), t("Equity value (mid)")], scen_rows,
          widths=[2.2, 2.0, 2.0, 2.2, 2.0, 2.0, 2.0, 2.2])
    para(t("Downside and Upside change only the drivers listed on the Assumptions tab; blank cells use the Base value. "
           "The model's Company tab switches the whole model between scenarios."), italic=True)
    M.doc.add_heading(t("4. Funding and lender covenants (Base)"), 1)
    table([""] + Y, cov_rows, widths=[4.6] + [2.4] * 5)
    para(t("Covenants tested on fiscal-year figures: DSCR minimum {d}; funded debt / EBITDA maximum {lv}; revolver limit "
           "{lim} {ccy}; minimum cash {mc} {ccy}.", d=x(co["min_dscr"]), lv=x(co["max_debt_ebitda"]),
           lim=n(co["revolver_limit"]), mc=n(co["min_cash"]), ccy=ccy), italic=True)
    if kpi_rows:
        M.doc.add_heading(t("5. Industry KPIs (Base)"), 1)
        table([t("KPI")] + Y, kpi_rows, widths=[5.6] + [2.2] * 5)
    M.doc.add_heading(t("6. Valuation support"), 1)
    para(dtext("valuation_support"), italic=True)
    table([t("Method"), t("Equity value (Base)")],
          val_rows + [[t("Weighted indicated range"), t("{lo} to {hi} (mid {mid})", lo=m(S["eq_low"]), hi=m(S["eq_high"]),
                                                        mid=m(S["eq_mid"]))]],
          widths=[8, 7], bold_rows=(len(val_rows),))
    para(t("WACC {w} (cost of equity {ke}); long-term growth {g}; net debt at the valuation date {nd} {ccy}; terminal value "
           "{tv} of DCF enterprise value", w=pct(S["wacc"], 2), ke=pct(S.get("ke"), 2), g=pct(S.get("g"), 1),
           nd=n(S.get("net_debt")), ccy=ccy, tv=pct(S.get("tv_share"), 0))
         + (t("; finite asset life after FY5") if meta["terminal"] == "finite" else "") + ". "
         + t("Market approach: median of {k} cited comparables, less a private-company discount. Scope of work the valuer "
             "intends (IVS 101): {lvl}.", k=L.digits(int(S.get("mk_n") or 0)),
             lvl=t(v["val"].get("report_level", ("Limited scope",))[0])))
    M.doc.add_heading(t("7. Evidence, tax and checks"), 1)
    by = {}
    for e in v["base"].values():
        by[e.get("source") or "none"] = by.get(e.get("source") or "none", 0) + 1
    bullet(" " + ", ".join(f"{k} {L.digits(c)}" for k, c in sorted(by.items())) + ".", t("Assumption sources:"))
    binds = [Y[i] for i in range(len(Y)) if (Ln.get("tax_turnover_binds") or [0] * 6)[i + 1] == 1]
    bullet(" " + t("corporate rate for a {cat}", cat=t(co.get("company_category", "company")))
           + (t(" (cashless reduction)") if str(co.get("cashless")).lower() == "yes" else "")
           + t(", turnover tax, WPPF and Third Schedule tax depreciation from the firm's dated Bangladesh tax table; tax "
               "payable is the higher of regular and turnover tax")
           + (t(" (turnover tax binds in {yrs})", yrs=", ".join(binds)) if binds else "") + ". "
           + dtext("tax_estimates"), t("Tax:"))
    for s_ in SC:
        bad = {k: c for k, c in res[s_]["checks"].items() if c not in ("OK", "ALL OK") and k != "Overall"}
        bullet(" " + (t("all checks OK.") if not bad else "; ".join(f"{t(k)}: {t(c)}" for k, c in bad.items()) + "."),
               t("{s} checks:", s=t(s_)))
    nm = overview_part(spec, "Not modelled")
    if nm:
        bullet(" " + " ".join(t(a) for a in nm), t("Not modelled:"))
    M.footer([f"{client} | {fy_txt} | {ccy} | {co['framework']} | " + t("{k} - restricted distribution", k=kind_cap), st])
    memo = M.save(os.path.join(out_dir, f"{eng}_5Y_Memo_{ccy_code}{sfx}.docx"))

    # ------------------------------------------------------------------ deck
    D = Deck(prof, f"{client}  |  {fy_txt}  |  {ccy}  |  {co['framework']}  |  {kind_cap}", lang=L)
    tb, bullets, new_slide, stat, chart, table_ = D.tb, D.bullets, D.new_slide, D.stat, D.chart, D.table
    # charts: Bangla decks plot crore (Excel number formats cannot divide by 10 million), English millions as before
    scale = 1e7 if L.grouping == "lakh" else 1.0
    sc_ = lambda vals: [a / scale if a is not None else None for a in vals]  # noqa: E731
    s = new_slide(None, dark=True, notes=t("5-year integrated model (Plan module) with valuation support (Value module), "
                                           "presented by the Reporting module."))
    tb(s, 0.6, 0.6, 12, 0.6, client.upper(), 16, True, RGBColor(0x8F, 0xB9, 0xC9))
    tb(s, 0.6, 1.1, 12, 1.0, t("5-year plan {p}", p=fy_txt), 40, True, D.WHITE, D.HEAD)
    tb(s, 0.6, 2.05, 12, 0.9, f"{t(spec.NAME)}  |  {ccy}  |  {co['framework']}  |  "
                              + (t("Projection (hypothetical assumptions)") if fofi == "fofi_projection" else t("Forecast")),
       14, color=D.DARK_TEXT)
    for i, (val, lb) in enumerate([(m(Ln["is_revenue"][5]), t("Revenue {y}", y=Y[4])), (m(Ln["ebitda"][5]), t("EBITDA {y}", y=Y[4])),
                                   (m(sum(Ln["fcf"][1:])), t("Free cash flow, 5 years")),
                                   (m(S["eq_mid"]), t("Equity value (mid, Base)"))]):
        stat(s, 0.6 + i * 3.1, 3.35, 2.9, 1.7, val, lb + f" ({ccy})", fill=D.DARK_PANEL, vcolor=D.WHITE, lcolor=D.DARK_TEXT, vsize=26)
    tb(s, 0.6, 5.4, 12.1, 1.2, F[0][1], 16, False, D.WHITE, italic=True)
    D.stamp_note(s, st, dark=True)

    s = new_slide(t("What the plan shows"), t("Ranked: funding and covenants first"))
    bullets(s, 0.6, 1.75, 12.1, 5.0, [(f"{a}:", b) for a, b in F], size=15, space=10)

    s = new_slide(t("How the business makes money"), t(spec.NAME))
    tree = [t(a) for a in overview_part(spec, "How it makes money")]
    bullets(s, 0.6, 1.7, 12.1, 0.34 * len(tree) + 0.2, tree, size=13, space=4)
    y0 = 1.7 + 0.34 * len(tree) + 0.35
    tb(s, 0.6, y0, 12.1, 0.4, t("The drivers that matter most, in order of impact"), 15, True, D.NAVY, D.HEAD)
    kd = overview_part(spec, "The key drivers")
    bullets(s, 0.6, y0 + 0.5, 12.1, 2.2, [t(k.split(":")[0].split(". ", 1)[-1]) for k in kd][:6], size=13, space=2)

    cu = f"{ccy}" + (f", {big_unit}" if scale != 1 else "")
    s = new_slide(t("Revenue and EBITDA by scenario"), cu)
    chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, Y, [(t("Revenue {s}", s=t(sc)), sc_(res[sc]["lines"]["is_revenue"][1:])) for sc in SC],
          0.6, 1.75, 6.0, 5.0)
    chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, Y, [(t("EBITDA {s}", s=t(sc)), sc_(res[sc]["lines"]["ebitda"][1:])) for sc in SC],
          6.8, 1.75, 6.0, 5.0)

    s = new_slide(t("Cash, debt and covenants (Base)"), t("Minimum cash {mc}; revolver limit {lim} {ccy}", mc=n(co["min_cash"]),
                                                          lim=n(co["revolver_limit"]), ccy=ccy)
                  + (f"; {t('charts in')}: {big_unit}" if scale != 1 else ""))
    chart(s, XL_CHART_TYPE.LINE_MARKERS, Y, [(t("Cash"), sc_(Ln["bs_cash"][1:])), (t("Funded debt"), sc_(Ln["debt_total"][1:])),
                                             (t("Revolver"), sc_(Ln["rev_close"][1:]))], 0.6, 1.75, 6.6, 5.0)
    table_(s, 7.4, 1.9, 5.4, [[""] + Ys] + [[r[0]] + r[1:] for r in cov_rows[:4]], [1.9] + [0.7] * 5, size=11, row_h=0.5)

    s = new_slide(t("Scenarios"), t("Five-year totals and lowest points ({ccy})", ccy=ccy))
    table_(s, 0.6, 1.75, 12.1, [[t("Scenario"), t("Revenue {y}", y=Y[4]), t("EBITDA 5 yrs"), t("FCF 5 yrs"), t("Lowest cash"),
                                 t("Peak revolver"), t("Breach yrs"), t("Equity (mid)")]] + scen_rows,
           [1.6, 1.6, 1.5, 1.5, 1.5, 1.6, 1.2, 1.6], size=13, row_h=0.6)

    s = new_slide(t("Base case at a glance"), t("Financial summary ({ccy}) and industry KPIs", ccy=ccy))
    glance = [[t("Base ({ccy})", ccy=ccy)] + Y] + summary_rows + ([[t("Industry KPIs"), "", "", "", "", ""]] + kpi_rows if kpi_rows else [])
    table_(s, 0.6, 1.6, 12.1, glance, [4.1] + [1.6] * 5, size=11, row_h=0.36,
           bold_rows=(1, 3, len(summary_rows) + 1) if kpi_rows else (1, 3))

    s = new_slide(t("Valuation support"), t("Indicated equity value, Base case; supporting analysis for the firm's qualified valuer"))
    vcats = [r[0] for r in val_rows] + [t("Weighted (mid)")]
    vvals = [S["eq_dcf"]] + ([S["eq_ccf"]] if "ccf" in methods else []) + [S["eq_mkt"], S["eq_mid"]]
    chart(s, XL_CHART_TYPE.BAR_CLUSTERED, vcats[::-1], [(t("Equity value"), sc_(vvals[::-1]))],  # bar charts plot bottom-up
          0.6, 1.75, 7.4, 4.9, legend=False, labels=True, fmt='#,##0.0,,"M"' if scale == 1 else '#,##0.0')
    for i, (val, lb) in enumerate([(f"{m(S['eq_low'])} – {m(S['eq_high'])}", t("Weighted range")), (pct(S["wacc"], 2), t("WACC")),
                                   (pct(S.get("tv_share"), 0), t("Terminal share of DCF value"))]):
        stat(s, 8.4, 1.8 + i * 1.6, 4.4, 1.4, val, lb, vsize=22)

    s = new_slide(t("Key assumptions and evidence"), t("Base case drivers with their source and confidence"))
    rows_ = [[t("Driver")] + Ys + [t("Source")]] + [r[:6] + [r[6]] for r in key_drivers[:11]]
    table_(s, 0.6, 1.6, 12.1, rows_, [4.3] + [1.2] * 5 + [1.8], size=10, row_h=0.42)

    s = new_slide(t("Basis of preparation"), None)
    bullets(s, 0.6, 1.4, 12.1, 5.0, [(t("Type:"), dtext(fofi)), (t("Valuation:"), dtext("valuation_support")),
                                     (t("Tax:"), dtext("tax_estimates")),
                                     (t("Model:"), t("{wb}: formula-driven; no typed numbers outside the input tabs; "
                                                     "recalculated in Excel for every scenario before this deck was built.",
                                                     wb=meta["workbook"])),
                                     (t("Not modelled:"), " ".join(t(a) for a in nm) if nm else t("see the Industry tab"))],
            size=13)
    D.stamp_note(s, st)
    deck = D.save(os.path.join(out_dir, f"{eng}_5Y_Deck_{ccy_code}{sfx}.pptx"))
    rep = L.report()
    brlib.append_manifest(root, {"module": "Reporting", "version": "1.0", "step": "model5y_report",
                                 "inputs": ["_handoff/model5y.json", "_handoff/model5y_results.json", meta["input"]],
                                 "outputs": [os.path.relpath(memo, root), os.path.relpath(deck, root)], "result": "BUILT",
                                 "language": rep, "type": "⚙ Script"})
    print("5-year memo:", memo)
    print("5-year deck:", deck)
    if L.code != "en":
        print(f"[Reporting] Language {L.code}: {len(rep['untranslated'])} untranslated string(s)"
              + (f"; catalog status: {rep['catalog_status']}" if rep.get("catalog_status") else ""))
        for u in rep["untranslated"][:40]:
            print(f"[Reporting]   untranslated: {u[:110]}")
    return memo, deck


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("engagement_root", help="the engagement folder (<outputs>/<engagement>) holding _handoff/model5y_results.json")
    ap.add_argument("as_of", nargs="?", help="report date YYYY-MM-DD (default: the model's as-of date)")
    ap.add_argument("--lang", choices=("en", "bn"), help="report language (default: report_language in Client-Profile.json)")
    a = ap.parse_args(argv)
    if not os.path.isdir(a.engagement_root):
        ap.error(f"engagement folder not found: {a.engagement_root}")
    build(a.engagement_root, a.as_of, lang=a.lang)
    return 0


if __name__ == "__main__":
    sys.exit(main())
