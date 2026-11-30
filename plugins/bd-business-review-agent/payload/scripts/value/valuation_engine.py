"""Value module (4) -- deterministic valuation-support engine.

Reads the Plan module's hand-off (_handoff/projection.json, assumptions.json), the Value tabs of the engagement
input workbook (10_Value_Setup, 11_Discount_Rate, 12_Comparables, 13_Normalization), the pack's valuation.json and
the tax table. Writes:
  <engagement>/4_Value/<engagement>_Value_Model_<CCY>.xlsx   formula-driven valuation workbook
  <engagement>/_handoff/valuation.json                        figures, ranges, scorecard, framing, cell map
  <engagement>/_handoff/manifest.json                         run record (appended)

Methods: DCF (FCFF, mid-year, Gordon terminal value), capitalized cash flow (maintainable EBITDA, tax-shield formulas
for Third Schedule reducing-balance depreciation, full rate in the first year), market (EV/EBITDA of firm-supplied,
cited comparables). Workers' Profit Participation Fund (WPPF) is deducted before tax in every method. Output is
SUPPORTING ANALYSIS for a qualified valuer; it is not a valuation report or conclusion (design spec section 8.4).

    python scripts/value/valuation_engine.py --input <input.xlsx> --engagement-root <client>/Output/<engagement>
                                             [--as-of 2026-11-19]
Exit: 0 PASS, 1 FAIL, 2 bad input or stopped at the independence screen.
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
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "scripts", "qa"))
import brlib  # noqa: E402
import tax_tables  # noqa: E402

MODULE, VERSION = "Value", "1.0"
YELLOW, GREY, HEAD = (PatternFill("solid", fgColor="FFF2CC"), PatternFill("solid", fgColor="EDEDED"),
                      PatternFill("solid", fgColor="1F3864"))
MONEY, PCT, X = '#,##0;(#,##0);"-"', "0.00%", '0.00"x"'
FRAMING = ("Supporting analysis prepared for use in a valuation engagement of {level} scope (International Valuation "
           "Standards, IVS 101). It is not a valuation report and expresses no valuation conclusion; the firm's qualified "
           "valuer determines the scope of work and the conclusion.")


def tag(v):
    return str(v).strip().upper() if v not in (None, "") else ""


def quartile_inc(xs, q):
    """Excel QUARTILE.INC / PERCENTILE.INC (linear interpolation, inclusive)."""
    s = sorted(xs)
    pos = (len(s) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def read_value_input(path):
    wb = openpyxl.load_workbook(path, data_only=True)

    def rows(tab, required=True):
        if tab not in wb.sheetnames:
            if required:
                raise SystemExit(f"[{MODULE}] input is missing tab {tab}")
            return []
        it = wb[tab].iter_rows(values_only=True)
        hdr = [str(h).strip() if h is not None else "" for h in next(it)]
        return [dict(zip(hdr, r)) for r in it if r and any(v is not None for v in r)]

    setup = {str(r["Key"]).strip(): r["Value"] for r in rows("10_Value_Setup") if r.get("Key")}
    rate = {str(r["Component"]).strip(): r for r in rows("11_Discount_Rate")}
    comps = rows("12_Comparables", required=False)
    norm = rows("13_Normalization", required=False)
    return setup, rate, comps, norm


class Valuation:
    def __init__(self, root, input_path, as_of):
        self.root, self.as_of = root, as_of
        self.proj = json.load(open(os.path.join(root, "_handoff", "projection.json"), encoding="utf-8"))
        self.asm = json.load(open(os.path.join(root, "_handoff", "assumptions.json"), encoding="utf-8"))
        self.setup, self.rate_in, self.comps_in, self.norm_in = read_value_input(input_path)
        pack_id = self.proj["pack"].split(" v")[0]
        self.vpack = json.load(open(os.path.join(ROOT, "packs", pack_id, "valuation.json"), encoding="utf-8"))
        self.problems, self.register = [], []
        self.scen = str(self.setup.get("scenario") or "Base")
        self.P = self.proj["scenarios"][self.scen]
        self.years = sorted(self.P["annual"].keys())
        self.N = len(self.years)

    # ------------------------------------------------------------------ register helper
    def reg(self, item, value, src, cit, conf, notes="", kind="User input"):
        src, conf, note = tag(src), tag(conf) or "MEDIUM", ""
        if src == "BENCHMARK" and not str(cit or "").strip():
            src, conf, note = "PLACEHOLDER", "LOW", "Downgraded from BENCHMARK: no citation given"
            self.problems.append(("WARN", f"{item}: BENCHMARK without citation -> PLACEHOLDER"))
        if src == "PLACEHOLDER":
            conf = "LOW"
        self.register.append({"item": item, "value": value, "source": src, "citation": cit or "", "confidence": conf,
                              "notes": notes or "", "engine_note": note, "module": MODULE, "type": kind})
        return value

    # ------------------------------------------------------------------ independence screen (design spec 10.4)
    def independence(self):
        profile_path = os.path.join(os.path.dirname(os.path.dirname(self.root)), "Client-Profile.json")
        assurance, approval = self.setup.get("assurance_client"), self.setup.get("partner_approval")
        if os.path.exists(profile_path):
            prof = json.load(open(profile_path, encoding="utf-8"))
            assurance = prof.get("assurance_client", assurance)
        is_assurance = str(assurance).strip().lower() in ("yes", "true", "1")
        if is_assurance and not str(approval or "").strip():
            return False, ("STOPPED: the client is recorded as an assurance client of the firm. Valuation services "
                           "for an audit client are restricted by the ICAB Code of Ethics (valuation-services provisions, "
                           "IESBA-based) and, for a listed company, prohibited for its statutory auditor by the BSEC "
                           "Corporate Governance Code. A named partner must record approval (10_Value_Setup: "
                           "partner_approval) before the Value module runs.")
        return True, ("Not an assurance client" if not is_assurance else f"Assurance client; partner approval recorded: {approval}")

    # ------------------------------------------------------------------ compute
    def compute(self):
        s, r = self.setup, self.rate_in
        need = ["risk_free", "equity_risk_premium", "beta", "size_premium", "company_specific_premium",
                "pre_tax_cost_of_debt", "debt_weight"]
        for k in need:
            if k not in r:
                raise SystemExit(f"[{MODULE}] FAIL: 11_Discount_Rate is missing component '{k}'")
        R = {k: self.reg(k, float(r[k]["Value"]), r[k].get("Source"), r[k].get("Citation"), r[k].get("Confidence"),
                         r[k].get("Notes")) for k in need}
        vdate = str(s.get("valuation_date"))[:10]
        cat = self.proj.get("company_category") or "non_listed_company"
        rates = tax_tables.corp_rate(cat, dt.date.fromisoformat(vdate) + dt.timedelta(days=1),
                                     cashless=bool(self.proj.get("cashless")), hold_last=True)
        t = rates["rate"] * (1 - float(self.proj.get("exempt_share") or 0))
        self.reg("tax_rate", t, "BENCHMARK", "config/bangladesh-tax-tables.json: " + ", ".join(rates["entries"]), "HIGH",
                 f"Corporate rate for a {cat}{' (cashless reduction)' if self.proj.get('cashless') else ''}"
                 f"{', after the exempt share' if self.proj.get('exempt_share') else ''}; turnover tax is a floor that "
                 "the valuation does not model", kind="⚙ Script")
        wp = float(self.proj.get("wppf_rate") or 0)
        self.reg("wppf_rate", wp, "BENCHMARK", "config/bangladesh-tax-tables.json: BD-WPPF", "HIGH",
                 "Workers' Profit Participation Fund on operating profit, deductible before tax", kind="⚙ Script")
        g = self.reg("terminal_growth", float(s["terminal_growth"]), s.get("terminal_growth_source", "MANAGEMENT"),
                     s.get("terminal_growth_citation"), s.get("terminal_growth_confidence", "MEDIUM"))
        V = {"t": t, "g": g, "wppf": wp, "wstep": float(s.get("wacc_step") or 0.01), "gstep": float(s.get("growth_step") or 0.005),
             "estep": float(s.get("ebitda_step") or 0.05), "min_comps": int(self.vpack.get("min_comparables", 3))}
        V.update(R)
        V["ke"] = R["risk_free"] + R["beta"] * R["equity_risk_premium"] + R["size_premium"] + R["company_specific_premium"]
        V["kd_at"] = R["pre_tax_cost_of_debt"] * (1 - t)
        V["wacc"] = (1 - R["debt_weight"]) * V["ke"] + R["debt_weight"] * V["kd_at"]

        # normalization (annual, applied to EBITDA and EBIT)
        V["norm"] = 0.0
        for n in self.norm_in:
            amt = float(n["Annual amount"] or 0)
            self.reg("normalization: " + str(n["Adjustment"]), amt, n.get("Source"), n.get("Citation"),
                     n.get("Confidence"), n.get("Notes"))
            V["norm"] += amt

        # plan figures (from the Plan module, verified there)
        A, M = self.P["annual"], self.P["monthly"]
        op = lambda k: M[k][0]  # noqa: E731  opening (valuation date) balance
        nwc_of = lambda g: g("ar") + g("inventory") + g("prepaid_bal") - g("ap") - g("deferred_rev")  # noqa: E731
        V["nwc_open"] = nwc_of(lambda k: M[k][0] if k in M else 0.0)
        fc = []
        prev = V["nwc_open"]
        for i, y in enumerate(self.years, start=1):
            a = A[y]
            ebit_adj = a["ebit"] + V["norm"]
            nwc = nwc_of(lambda k, a=a: a.get(k, 0.0))
            f = (ebit_adj - wp * max(0.0, ebit_adj)) * (1 - t) + a["depreciation"] - a["capex_total"] - (nwc - prev)
            fc.append({"year": y, "ebit": a["ebit"], "ebitda": a["ebitda"], "dep": a["depreciation"],
                       "capex": a["capex_total"], "nwc": nwc, "dnwc": nwc - prev, "fcff": f, "period": i - 0.5})
            prev = nwc
        V["fc"] = fc

        sust = float(s["sustaining_capex"])
        st0 = self.proj["settings"]
        default_cls = next((k[len("dep_rate_"):] for k in st0 if k.startswith("dep_rate_")), "PM")
        sc0 = str(s.get("sustaining_capex_class") or default_cls)
        d_s = st0[f"dep_rate_{sc0}"]

        def tv_cf(w, gg, rows):
            """Normalized terminal-year cash flow: final-year EBITDA (+ normalization) less WPPF, after tax, less
            sustaining capex net of its tax-depreciation shield, grown at g, less working-capital growth at g."""
            shield = d_s * t / (w + d_s)
            e = rows[-1]["ebitda"] + V["norm"]
            return ((e - wp * max(0.0, e - sust)) * (1 - t) - sust * (1 - shield)) * (1 + gg) - rows[-1]["nwc"] * gg

        def dcf(w, gg, rows=fc):
            pv = sum(x["fcff"] / (1 + w) ** x["period"] for x in rows)
            tv = tv_cf(w, gg, rows) / (w - gg) / (1 + w) ** len(rows)
            return pv + tv, tv

        V["dcf_mid"], V["pv_tv"] = dcf(V["wacc"], g)
        V["tv_share"] = V["pv_tv"] / V["dcf_mid"]
        V["dcf_pv"] = V["dcf_mid"] - V["pv_tv"]
        V["tv_cf"] = tv_cf(V["wacc"], g, fc)
        V["dcf_tv"] = V["tv_cf"] / (V["wacc"] - g)
        V["dcf_low"], _ = dcf(V["wacc"] + V["wstep"], g - V["gstep"])
        V["dcf_high"], _ = dcf(V["wacc"] - V["wstep"], g + V["gstep"])
        self._dcf = dcf

        # capitalized cash flow
        ov = s.get("maintainable_ebitda_override")
        V["maint_ebitda"] = float(ov) if ov not in (None, "") else sum(x["ebitda"] for x in fc) / self.N + V["norm"]
        self.reg("maintainable_ebitda", V["maint_ebitda"], s.get("maintainable_ebitda_source", "MANAGEMENT"),
                 s.get("maintainable_ebitda_citation") or ("Average of plan years, " + self.scen + " scenario, plus normalization"),
                 s.get("maintainable_ebitda_confidence", "MEDIUM"))
        V["sust_capex"] = self.reg("sustaining_capex", float(s["sustaining_capex"]), s.get("sustaining_capex_source", "MANAGEMENT"),
                                   s.get("sustaining_capex_citation"), s.get("sustaining_capex_confidence", "MEDIUM"))
        sc = sc0
        st = self.proj["settings"]
        V["d_sust"] = st[f"dep_rate_{sc}"]
        V["wdv"] = {c[len("wdv_"):]: M[c][0] for c in M if c.startswith("wdv_") and c != "wdv_total"}
        V["d"] = {c: st[f"dep_rate_{c}"] for c in V["wdv"]}

        def ccf(k, m=None):
            m = V["maint_ebitda"] if m is None else m
            shield = V["d_sust"] * t / (k + V["d_sust"])
            cf = (m - wp * max(0.0, m - V["sust_capex"])) * (1 - t) - V["sust_capex"] * (1 - shield)
            existing = sum(V["wdv"][c] * V["d"][c] * t / (k + V["d"][c]) for c in V["wdv"])
            return cf / (k - g) + existing, cf, existing

        V["ccf_mid"], V["ccf_cf"], V["ccf_existing"] = ccf(V["wacc"])
        V["ccf_low"] = ccf(V["wacc"] + V["wstep"])[0]
        V["ccf_high"] = ccf(V["wacc"] - V["wstep"])[0]
        self._ccf = ccf

        # market approach
        comps = []
        for c in self.comps_in:
            src = tag(c.get("Source")) or "BENCHMARK"
            self.reg("comparable: " + str(c["Company"]), float(c["EV_EBITDA"]), src, c.get("Citation"),
                     c.get("Confidence") or "MEDIUM", c.get("Notes"))
            if self.register[-1]["source"] != "PLACEHOLDER":
                comps.append((str(c["Company"]), float(c["EV_EBITDA"])))
            else:
                self.problems.append(("WARN", f"Comparable {c['Company']} excluded: no citation"))
        V["comps"] = comps
        V["disc"] = self.reg("private_company_discount", float(s.get("private_company_discount") or 0),
                             s.get("private_company_discount_source", "MANAGEMENT"), s.get("private_company_discount_citation"),
                             s.get("private_company_discount_confidence", "MEDIUM"))
        V["market_ok"] = len(comps) >= V["min_comps"]
        if V["market_ok"]:
            xs = [x for _, x in comps]
            V["m_q1"], V["m_med"], V["m_q3"] = quartile_inc(xs, .25), quartile_inc(xs, .5), quartile_inc(xs, .75)
            for k in ("q1", "med", "q3"):
                V[f"mkt_{k}"] = V[f"m_{k}"] * (1 - V["disc"]) * V["maint_ebitda"]
            V["mkt_low"], V["mkt_mid"], V["mkt_high"] = V["mkt_q1"], V["mkt_med"], V["mkt_q3"]
        else:
            self.problems.append(("WARN", f"Market approach excluded: fewer than {V['min_comps']} cited comparables"))
            V["mkt_low"] = V["mkt_mid"] = V["mkt_high"] = 0.0

        # weights and conclusion
        w = {m: float(s.get(f"weight_{m}") if s.get(f"weight_{m}") not in (None, "") else self.vpack["methods"][m]["default_weight"])
             for m in ("dcf", "ccf", "market")}
        inc = {"dcf": 1, "ccf": 1, "market": 1 if V["market_ok"] else 0}
        tot = sum(w[m] * inc[m] for m in w)
        V["w_in"], V["inc"] = w, inc
        V["w_eff"] = {m: w[m] * inc[m] / tot for m in w}
        names = {"dcf": "dcf", "ccf": "ccf", "market": "mkt"}
        for b in ("low", "mid", "high"):
            V[f"ev_{b}"] = sum(V["w_eff"][m] * V[f"{names[m]}_{b}"] for m in w)
        V["min_cash"] = st["min_cash"]
        V["net_debt"] = op("term_loan") + op("revolver") - max(0.0, op("cash") - V["min_cash"])
        V["redundant"] = float(s.get("redundant_assets") or 0)
        for b in ("low", "mid", "high"):
            V[f"eq_{b}"] = V[f"ev_{b}"] - V["net_debt"] + V["redundant"]
        V["implied_multiple"] = V["ev_mid"] / V["maint_ebitda"]
        # scenario DCFs (static)
        V["scen_dcf"] = {}
        for sc_name, sc in self.proj["scenarios"].items():
            prev, rows = V["nwc_open"], []
            for i, y in enumerate(self.years, start=1):
                a = sc["annual"][y]
                nwc = nwc_of(lambda k, a=a: a.get(k, 0.0))
                e_adj = a["ebit"] + V["norm"]          # same FCFF definition as the main DCF (WPPF before tax)
                rows.append({"fcff": (e_adj - wp * max(0.0, e_adj)) * (1 - t) + a["depreciation"] - a["capex_total"] - (nwc - prev),
                             "period": i - 0.5, "ebitda": a["ebitda"], "nwc": nwc})
                prev = nwc
            V["scen_dcf"][sc_name] = dcf(V["wacc"], g, rows)[0]
        self.V = V
        self.scorecard()
        return V

    # ------------------------------------------------------------------ scorecard
    def scorecard(self):
        V, pr = self.V, self.proj
        base, down = pr["scenarios"]["Base"], pr["scenarios"]["Downside"]
        lim = pr["settings"]["revolver_limit"]
        mat_ph = [x["driver"] for x in pr.get("sensitivity", []) if x["material"] and "PLACEHOLDER" in x["tag"]]
        capped = lambda sc: [c for c in pr["checks"] if c["scenario"] == sc and c["check"].startswith("Cash at or above")][0]  # noqa: E731
        res = {
            "base_covenant_ok": (not base["covenant"]["breaches"], f"min DSCR {base['covenant']['min_dscr']:.2f}x vs "
                                                                   f"{base['covenant']['minimum_required']:.2f}x"),
            "base_no_funding_gap": (capped("Base")["result"] == "PASS", capped("Base")["detail"]),
            "positive_equity": (V["eq_mid"] > 0, f"indicated equity (mid) {V['eq_mid']:,.0f}"),
            "base_revolver_headroom": None,
            "downside_survives": (not down["covenant"]["breaches"] and capped("Downside")["result"] == "PASS",
                                  f"{len(down['covenant']['breaches'])} covenant breach(es); funding: {capped('Downside')['detail'][:80]}"),
            "no_material_placeholders": (not mat_ph, ", ".join(mat_ph) if mat_ph else "none"),
            "terminal_share_reasonable": None,
        }
        out = []
        for c in self.vpack["scorecard"]:
            if c["test"] == "base_revolver_headroom":
                peak = max(base["monthly"]["revolver"][1:])
                ok, det = peak <= c["param"] * lim, f"peak {peak:,.0f} = {peak / lim:.0%} of {lim:,.0f}"
            elif c["test"] == "terminal_share_reasonable":
                ok, det = V["tv_share"] <= c["param"], f"terminal value {V['tv_share']:.0%} of DCF value"
            else:
                ok, det = res[c["test"]]
            out.append({"id": c["id"], "type": c["type"], "criterion": c["text"], "result": "MET" if ok else "NOT MET",
                        "detail": det, "fix": "" if ok else c["fix"]})
        if any(x["type"] == "must" and x["result"] == "NOT MET" for x in out):
            verdict = "NO-GO AS STRUCTURED"
        elif any(x["result"] == "NOT MET" for x in out):
            verdict = "GO WITH CONDITIONS"
        else:
            verdict = "GO"
        self.V["scorecard"], self.V["verdict"] = out, verdict
        self.V["verdict_text"] = self.vpack["verdicts"][verdict]

    # ------------------------------------------------------------------ workbook
    def write(self, path, independence_note):
        """Formula-driven: typed numbers only on Inputs (blue on yellow), on Plan Data (figures carried from the
        verified Plan module, each with its source) and in input-styled cells (comparable multiples, method weights,
        the maintainable-EBITDA override). Every other number is a formula."""
        V, s = self.V, self.setup
        ccy = self.proj["currency"]
        wb = openpyxl.Workbook()
        cmap = {}
        BLUE = Font(color="0000CC")

        def put(ws, ref, val, key=None, fmt=None, fill=None, bold=False):
            c = ws[ref]
            c.value = val
            if fmt:
                c.number_format = fmt
            if fill is YELLOW:
                c.fill, c.font = fill, BLUE
            elif fill:
                c.fill = fill
            if bold:
                c.font = Font(bold=True)
            if key:
                cmap[key] = f"'{ws.title}'!{ref}"
            return c

        def head(ws, row, labels, col=1):
            for j, h in enumerate(labels):
                c = ws.cell(row, col + j, h)
                c.font, c.fill = Font(bold=True, color="FFFFFF"), HEAD

        # Cover
        ws = wb.active
        ws.title = "Cover"
        level = str(s.get("report_level") or "Limited scope")
        lines = [f"{self.proj['client']} — valuation-support analysis",
                 f"Prepared by: {MODULE} module v{VERSION} · Advisory Suite · {self.as_of:%d %b %Y} · Engagement "
                 f"{self.proj['engagement']} · Framework {self.proj['framework']} · Valuation date {str(s['valuation_date'])[:10]}",
                 FRAMING.format(level=level),
                 f"Purpose stated by the firm: {s.get('purpose') or 'not stated'}",
                 f"Source projection: Plan module output ({self.proj['workbook']}), scenario '{self.scen}', "
                 f"{self.proj['fofi_type']}. The Value module did not change any plan assumption.",
                 f"Independence screen: {independence_note}",
                 f"Currency: {ccy}. Blue on yellow = input; the Plan Data tab holds the figures carried from the verified "
                 "Plan module; every other number is a formula."]
        for i, t in enumerate(lines, start=1):
            c = ws.cell(i, 1, t)
            c.alignment = Alignment(wrap_text=True, vertical="top")
        ws["A1"].font = Font(size=15, bold=True, color="1F3864")
        ws.column_dimensions["A"].width = 150

        # Inputs
        ws = wb.create_sheet("Inputs")
        head(ws, 1, ["Input", "Value", "Source", "Citation"])
        rows = [("Risk-free rate", "risk_free", PCT), ("Equity risk premium", "equity_risk_premium", PCT),
                ("Beta (relative risk)", "beta", "0.00"), ("Size premium", "size_premium", PCT),
                ("Company-specific premium", "company_specific_premium", PCT),
                ("Pre-tax cost of debt", "pre_tax_cost_of_debt", PCT), ("Debt weight in capital structure", "debt_weight", PCT),
                ("Tax rate (company category rate, tax table)", "t", PCT),
                ("WPPF rate (tax table; 0 if not applicable)", "wppf", PCT), ("Terminal growth", "g", PCT),
                ("WACC range step (±)", "wstep", PCT), ("Growth range step (±)", "gstep", PCT),
                ("Maintainable EBITDA sensitivity step (±, CCF grid)", "estep", PCT),
                ("Private-company discount on market multiples", "disc", PCT),
                ("Minimum number of cited comparables for the market approach", "min_comps", "0"),
                ("Normalization adjustments to EBITDA (annual total of the rows below)", "norm", MONEY),
                ("Sustaining capex (annual)", "sust_capex", MONEY),
                ("Tax depreciation rate on sustaining capex (Third Schedule)", "d_sust", PCT),
                ("Minimum operating cash (excluded from excess cash)", "min_cash", MONEY),
                ("Redundant assets", "redundant", MONEY)]
        reg = {e["item"]: e for e in self.register}
        R, regref = {}, {}
        norm_items = [e for e in self.register if e["item"].startswith("normalization: ")]
        i0n = len(rows) + 3 + 3 + 2          # after the cost-of-capital block
        for i, (lab, key, fmt) in enumerate(rows, start=2):
            ws.cell(i, 1, lab)
            if key == "norm":
                put(ws, f"B{i}", f"=SUM($B${i0n + 1}:$B${i0n + max(1, len(norm_items))})", key, fmt, bold=True)
            else:
                put(ws, f"B{i}", V[key], key, fmt, YELLOW)
            e = reg.get({"t": "tax_rate", "wppf": "wppf_rate", "g": "terminal_growth", "disc": "private_company_discount",
                         "sust_capex": "sustaining_capex"}.get(key, key))
            if e:
                ws.cell(i, 3, f"{e['source']} / {e['confidence']}")
                ws.cell(i, 4, e["citation"])
                regref[e["item"]] = f"Inputs!$B${i}"
            elif key == "min_comps":
                ws.cell(i, 4, "Value module rule (pack valuation.json): fewer cited comparables -> method excluded")
            elif key in ("min_cash", "d_sust"):
                ws.cell(i, 3, "Plan module")
            R[key] = f"Inputs!$B${i}"
        i = len(rows) + 3
        for lab, key, f in (("Cost of equity (build-up)", "ke", f"={R['risk_free']}+{R['beta']}*{R['equity_risk_premium']}+{R['size_premium']}+{R['company_specific_premium']}"),
                            ("After-tax cost of debt", "kd_at", f"={R['pre_tax_cost_of_debt']}*(1-{R['t']})"),
                            ("WACC", "wacc", None)):
            if key == "wacc":
                f = f"=(1-{R['debt_weight']})*{R['ke']}+{R['debt_weight']}*{R['kd_at']}"
            ws.cell(i, 1, lab).font = Font(bold=True)
            put(ws, f"B{i}", f, key, PCT, bold=True)
            R[key] = f"Inputs!$B${i}"
            i += 1
        head(ws, i0n, ["Normalization adjustment (annual)", "Amount", "Source", "Citation"])
        for k, e in enumerate(norm_items or [{"item": "normalization: none", "value": 0, "source": "", "confidence": "",
                                                "citation": ""}], start=1):
            r = i0n + k
            ws.cell(r, 1, e["item"][len("normalization: "):])
            put(ws, f"B{r}", e["value"], None, MONEY, YELLOW)
            ws.cell(r, 3, f"{e['source']} / {e['confidence']}" if e["source"] else "")
            ws.cell(r, 4, e["citation"])
            regref[e["item"]] = f"Inputs!$B${r}"
        ws.column_dimensions["A"].width, ws.column_dimensions["C"].width, ws.column_dimensions["D"].width = 58, 22, 70

        # Plan Data (figures carried from the verified Plan module)
        ws = wb.create_sheet("Plan Data")
        ws["A1"] = (f"Figures carried from the verified Plan module ({self.proj['workbook']}, _handoff/projection.json). "
                    f"{ccy}. Not edited by the Value module.")
        ws["A1"].font = Font(bold=True)
        cols = [get_column_letter(3 + i) for i in range(self.N)]
        head(ws, 3, ["Item", "Opening"] + [f"FY{y}" for y in self.years])
        M = self.P["monthly"]
        nwc_parts = [("ar", "Trade receivables", 1), ("inventory", "Inventory", 1), ("prepaid_bal", "Prepayments", 1),
                     ("ap", "Trade payables", -1), ("deferred_rev", "Deferred revenue", -1)]
        r = 4
        ws.cell(r, 1, f"Balances at the valuation date ({self.scen} scenario, opening month)").font = Font(bold=True)
        PD = {}
        for k, lab, _ in nwc_parts + [("term_loan", "Term loan", 0), ("revolver", "Revolver", 0), ("cash", "Cash", 0)]:
            r += 1
            ws.cell(r, 1, "  " + lab)
            put(ws, f"B{r}", M[k][0] if k in M else 0.0, None, MONEY, GREY)
            PD["open:" + k] = f"'Plan Data'!$B${r}"
        r += 1
        ws.cell(r, 1, "  Net working capital (formula)").font = Font(bold=True)
        put(ws, f"B{r}", "=" + "".join(("+" if sg > 0 else "-") + PD["open:" + k] for k, _, sg in nwc_parts),
            "nwc_open", MONEY, bold=True)
        PD["open:nwc"] = f"'Plan Data'!$B${r}"
        r += 2
        ws.cell(r, 1, "Opening tax written-down value and Third Schedule rate by class").font = Font(bold=True)
        head(ws, r + 1, ["Class", "Tax WDV", "Rate"])
        r += 1
        wdv_pd = []
        for cls in sorted(V["wdv"]):
            r += 1
            ws.cell(r, 1, f"  {cls}")
            put(ws, f"B{r}", V["wdv"][cls], None, MONEY, GREY)
            put(ws, f"C{r}", V["d"][cls], None, PCT, GREY)
            wdv_pd.append(r)
        r += 2
        blocks = {}
        for sc_name, sc in self.proj["scenarios"].items():
            ws.cell(r, 1, f"{sc_name} scenario, annual").font = Font(bold=True)
            b = {}
            for k, lab in (("ebit", "EBIT"), ("ebitda", "EBITDA"), ("depreciation", "Depreciation"),
                           ("capex_total", "Capex")) + tuple((k, lab) for k, lab, _ in nwc_parts):
                r += 1
                ws.cell(r, 1, "  " + lab)
                for c, y in zip(cols, self.years):
                    put(ws, f"{c}{r}", sc["annual"][y].get(k, 0.0), None, MONEY, GREY)
                b[k] = r
            r += 1
            ws.cell(r, 1, "  Net working capital, year-end (formula)").font = Font(bold=True)
            for c in cols:
                put(ws, f"{c}{r}", "=" + "".join(("+" if sg > 0 else "-") + f"{c}{b[k]}" for k, _, sg in nwc_parts),
                    None, MONEY, bold=True)
            b["nwc"] = r
            blocks[sc_name] = b
            r += 2
        ws.column_dimensions["A"].width = 52
        for c in ["B"] + cols:
            ws.column_dimensions[c].width = 16
        pd = lambda sc, k, c: f"'Plan Data'!{c}{blocks[sc][k]}"  # noqa: E731

        # FCFF / DCF
        ws = wb.create_sheet("DCF")
        ws["A1"] = f"Discounted cash flow — FCFF from the Plan module ({self.scen}), {ccy}"
        ws["A1"].font = Font(bold=True)
        ws["B3"] = "Opening"
        for c, x in zip(cols, V["fc"]):
            ws[f"{c}3"] = f"FY{x['year']}"
        labels = [(4, "EBIT (Plan)"), (5, "Normalization adjustments"), (6, "EBIT, normalized"),
                  (7, "WPPF and notional tax on EBIT (WPPF = rate x EBIT; tax on EBIT after WPPF)"),
                  (8, "NOPAT"), (9, "Depreciation (Plan)"), (10, "Capex (Plan)"), (11, "Net working capital, year-end (Plan)"),
                  (12, "Change in net working capital"), (13, "Free cash flow to the firm"), (14, "Discount period (mid-year)"),
                  (15, "Discount factor"), (16, "Present value"), (17, "EBITDA (Plan)")]
        for rr_, lab in labels:
            ws.cell(rr_, 1, lab)
        put(ws, "B11", f"={PD['open:nwc']}", None, MONEY)
        for k, (c, x) in enumerate(zip(cols, V["fc"])):
            prevc = "B" if k == 0 else cols[k - 1]
            put(ws, f"{c}4", f"={pd(self.scen, 'ebit', c)}", None, MONEY)
            put(ws, f"{c}5", f"={R['norm']}", None, MONEY)
            put(ws, f"{c}6", f"={c}4+{c}5", None, MONEY)
            put(ws, f"{c}7", f"=MAX(0,{c}6)*{R['wppf']}+({c}6-MAX(0,{c}6)*{R['wppf']})*{R['t']}", None, MONEY)
            put(ws, f"{c}8", f"={c}6-{c}7", None, MONEY)
            put(ws, f"{c}9", f"={pd(self.scen, 'depreciation', c)}", None, MONEY)
            put(ws, f"{c}10", f"={pd(self.scen, 'capex_total', c)}", None, MONEY)
            put(ws, f"{c}11", f"={pd(self.scen, 'nwc', c)}", None, MONEY)
            put(ws, f"{c}12", f"={c}11-{prevc}11", None, MONEY)
            put(ws, f"{c}13", f"={c}8+{c}9-{c}10-{c}12", f"fcff_{x['year']}", MONEY, bold=True)
            put(ws, f"{c}14", "=COLUMN()-COLUMN($B$14)-0.5", None, "0.0")
            put(ws, f"{c}15", f"=1/(1+{R['wacc']})^{c}14", None, "0.0000")
            put(ws, f"{c}16", f"={c}13*{c}15", None, MONEY)
            put(ws, f"{c}17", f"={pd(self.scen, 'ebitda', c)}", None, MONEY)
        f0, fN = cols[0], cols[-1]
        fc_rng, per_rng = f"$" + f0 + "$13:$" + fN + "$13", f"${f0}$14:${fN}$14"
        R["fc_rng"], R["per_rng"], R["fcN"] = f"DCF!{fc_rng}", f"DCF!{per_rng}", f"DCF!${fN}$13"
        R["N"] = f"COLUMNS(DCF!{per_rng})"
        R["ebitdaN"], R["nwcN"] = f"DCF!${fN}$17", f"DCF!${fN}$11"

        def tvcf_formula(w, gg, ebitdaN=None, nwcN=None):
            e = f"({ebitdaN or R['ebitdaN']}+{R['norm']})"
            return (f"((({e}-MAX(0,{e}-{R['sust_capex']})*{R['wppf']})*(1-{R['t']})-{R['sust_capex']}*(1-{R['d_sust']}*{R['t']}"
                    f"/(({w})+{R['d_sust']})))*(1+({gg}))-{nwcN or R['nwcN']}*({gg}))")

        def dcf_formula(w, gg, fc=None, ebitdaN=None, nwcN=None):
            return (f"SUMPRODUCT({fc or R['fc_rng']}/(1+{w})^{R['per_rng']})+{tvcf_formula(w, gg, ebitdaN, nwcN)}"
                    f"/(({w})-({gg}))/(1+{w})^{R['N']}")

        for rr_, lab, key, f in ((19, "Sum of present values (plan years)", "dcf_pv", f"=SUM({f0}16:{fN}16)"),
                                 (20, "Terminal-year cash flow (normalized: sustaining capex, NWC growing at g; no expansion capex)",
                                  "tv_cf", "=" + tvcf_formula(R["wacc"], R["g"])),
                                 (21, "Terminal value (Gordon growth)", "dcf_tv", f"=B20/({R['wacc']}-{R['g']})"),
                                 (22, "Present value of terminal value", "pv_tv", f"=B21/(1+{R['wacc']})^{R['N']}"),
                                 (23, "Enterprise value — DCF (mid)", "dcf_mid", "=B19+B22"),
                                 (24, "Terminal value share of DCF value", "tv_share", "=B22/B23"),
                                 (25, "DCF low (WACC + step, growth − step)", "dcf_low",
                                  "=" + dcf_formula(f"({R['wacc']}+{R['wstep']})", f"({R['g']}-{R['gstep']})")),
                                 (26, "DCF high (WACC − step, growth + step)", "dcf_high",
                                  "=" + dcf_formula(f"({R['wacc']}-{R['wstep']})", f"({R['g']}+{R['gstep']})"))):
            ws.cell(rr_, 1, lab).font = Font(bold=rr_ in (23,))
            put(ws, f"B{rr_}", f, key, PCT if key == "tv_share" else MONEY, bold=rr_ == 23)
            R[key] = f"DCF!$B${rr_}"
        # DCF by Plan scenario: the same FCFF definition (incl. WPPF) on each scenario's Plan figures
        r = 29
        ws.cell(r, 1, "DCF value by Plan scenario (same method; WACC and growth mid): FCFF by year, value in column B").font = Font(bold=True)
        scen_ref = {}
        for sc_name in self.proj["scenarios"]:
            r += 1
            ws.cell(r, 1, sc_name)
            for k, c in enumerate(cols):
                prev = PD["open:nwc"] if k == 0 else pd(sc_name, "nwc", cols[k - 1])
                e = f"({pd(sc_name, 'ebit', c)}+{R['norm']})"
                put(ws, f"{c}{r}", f"=({e}-MAX(0,{e})*{R['wppf']})*(1-{R['t']})+{pd(sc_name, 'depreciation', c)}"
                                   f"-{pd(sc_name, 'capex_total', c)}-({pd(sc_name, 'nwc', c)}-{prev})", None, MONEY)
            put(ws, f"B{r}", "=" + dcf_formula(R["wacc"], R["g"], f"DCF!${f0}${r}:${fN}${r}", pd(sc_name, "ebitda", fN),
                                               pd(sc_name, "nwc", fN)), f"scen_dcf_{sc_name}", MONEY, bold=True)
            scen_ref[sc_name] = f"DCF!$B${r}"
        ws.column_dimensions["A"].width = 44
        for c in ["B"] + cols:
            ws.column_dimensions[c].width = 16

        # CCF
        ws = wb.create_sheet("CCF")
        ws["A1"] = f"Capitalized cash flow — maintainable EBITDA, Third Schedule tax-shield method, {ccy}"
        ws["A1"].font = Font(bold=True)
        ws["B3"], ws["C3"], ws["D3"] = "Low", "Mid", "High"
        ebitda_rng = f"DCF!${f0}$17:${fN}$17"
        ov = s.get("maintainable_ebitda_override")
        put(ws, "B4", float(ov) if ov not in (None, "") else None, None, MONEY, YELLOW)
        ws["A4"] = "Maintainable EBITDA override (input; blank = average of plan years + normalization)"
        ws["A5"] = "Maintainable EBITDA"
        put(ws, "C5", f"=IF(B4=\"\",AVERAGE({ebitda_rng})+{R['norm']},B4)", "maint_ebitda", MONEY, bold=True)
        R["maint"] = "CCF!$C$5"
        regref["maintainable_ebitda"] = R["maint"]
        wdv_rows = []
        r = 6
        ws.cell(r, 1, "Opening tax written-down value by Third Schedule class and rate (Plan Data)")
        for cls, pr_ in zip(sorted(V["wdv"]), wdv_pd):
            r += 1
            ws.cell(r, 1, f"  Tax WDV class {cls}")
            put(ws, f"C{r}", f"='Plan Data'!$B${pr_}", None, MONEY)
            put(ws, f"D{r}", f"='Plan Data'!$C${pr_}", None, PCT)
            wdv_rows.append(r)
        base_r = r + 2
        ws.cell(base_r, 1, "Discount rate k (WACC ∓ step)")
        for col, sign in (("B", "+"), ("C", ""), ("D", "-")):
            put(ws, f"{col}{base_r}", f"={R['wacc']}{sign + R['wstep'] if sign else ''}", None, PCT)
        items = [("Maintainable EBITDA", "={m}"),
                 ("Less: WPPF (rate x maintainable EBITDA less sustaining capex)",
                  "=-MAX(0,{m}-" + R["sust_capex"] + ")*" + R["wppf"]),
                 ("Less: tax at the corporate rate, after WPPF", "=-({c}{r1}+{c}{r2})*" + R["t"]),
                 ("Less: sustaining capex net of its tax-depreciation shield",
                  "=-" + R["sust_capex"] + "*(1-" + R["d_sust"] + "*" + R["t"] + "/({k}+" + R["d_sust"] + "))"),
                 ("Maintainable after-tax cash flow", "=SUM({c}{r1}:{c}{r4})"),
                 ("Capitalization rate (k − g)", "={k}-" + R["g"]),
                 ("Capitalized value of operations", "={c}{r5}/{c}{r6}"),
                 ("Add: PV of tax shield on the existing tax WDV",
                  "=" + ("+".join(f"$C${u}*$D${u}*{R['t']}/({{k}}+$D${u})" for u in wdv_rows) or "0")),
                 ("Enterprise value — CCF", "={c}{r7}+{c}{r8}")]
        rr = {f"r{n}": base_r + n for n in range(1, len(items) + 1)}
        for n, (lab, tmpl) in enumerate(items, start=1):
            row = base_r + n
            ws.cell(row, 1, lab).font = Font(bold=n in (5, 9))
            for col in ("B", "C", "D"):
                f = tmpl.format(m=R["maint"], k=f"{col}${base_r}", c=col, **rr)
                key = {"B": "ccf_low", "C": "ccf_mid", "D": "ccf_high"}[col] if n == 9 else (
                    "ccf_cf" if (n == 5 and col == "C") else ("ccf_existing" if (n == 8 and col == "C") else None))
                put(ws, f"{col}{row}", f, key, MONEY, bold=n in (5, 9))
        R["ccf_low"], R["ccf_mid"], R["ccf_high"] = (f"CCF!$B${base_r + 9}", f"CCF!$C${base_r + 9}", f"CCF!$D${base_r + 9}")
        ws.column_dimensions["A"].width = 58
        for c in "BCD":
            ws.column_dimensions[c].width = 16

        # Market
        ws = wb.create_sheet("Market")
        ws["A1"] = "Market approach — EV / EBITDA of comparables supplied and cited by the firm (inputs)"
        ws["A1"].font = Font(bold=True)
        head(ws, 3, ["Comparable", "EV / EBITDA", "Source", "Citation"])
        r = 4
        for name, x in V["comps"]:
            ws.cell(r, 1, name)
            put(ws, f"B{r}", x, None, X, YELLOW)
            e = reg["comparable: " + name]
            ws.cell(r, 3, f"{e['source']} / {e['confidence']}")
            ws.cell(r, 4, e["citation"])
            regref["comparable: " + name] = f"Market!$B${r}"
            r += 1
        last = max(4, r - 1)
        rng = f"$B$4:$B${last}"
        r += 1
        ws.cell(r, 1, "Comparables counted (cited)")
        put(ws, f"B{r}", f"=COUNT({rng})", None, "0")
        R["n_comps"] = f"Market!$B${r}"
        r += 1
        ws.cell(r, 1, "Market approach included (1 = yes)").font = Font(bold=True)
        put(ws, f"B{r}", f"=IF({R['n_comps']}>={R['min_comps']},1,0)", None, "0", bold=True)
        R["mkt_inc"] = f"Market!$B${r}"
        r += 1
        for lab, key, f in (("Lower quartile multiple", "m_q1", f"=IF({R['mkt_inc']}=1,QUARTILE({rng},1),0)"),
                            ("Median multiple", "m_med", f"=IF({R['mkt_inc']}=1,MEDIAN({rng}),0)"),
                            ("Upper quartile multiple", "m_q3", f"=IF({R['mkt_inc']}=1,QUARTILE({rng},3),0)")):
            ws.cell(r, 1, lab)
            put(ws, f"B{r}", f, key if V["market_ok"] else None, X)
            R[key] = f"Market!$B${r}"
            r += 1
        for lab, key, src in (("EV — market (low: lower quartile)", "mkt_low", "m_q1"),
                              ("EV — market (mid: median)", "mkt_mid", "m_med"),
                              ("EV — market (high: upper quartile)", "mkt_high", "m_q3")):
            ws.cell(r, 1, lab).font = Font(bold=True)
            put(ws, f"B{r}", f"={R[src]}*(1-{R['disc']})*{R['maint']}", key, MONEY, bold=True)
            R[key] = f"Market!$B${r}"
            r += 1
        if not V["market_ok"]:
            ws.cell(r + 1, 1, "EXCLUDED: fewer cited comparables than the minimum. The method's weight is redistributed.").font = \
                Font(bold=True, color="C00000")
        ws.column_dimensions["A"].width, ws.column_dimensions["D"].width = 40, 70

        # Conclusion
        ws = wb.create_sheet("Conclusion")
        ws["A1"] = f"Indicated range — weighted across methods ({ccy}). Supporting analysis, not a valuation conclusion."
        ws["A1"].font = Font(bold=True)
        head(ws, 3, ["Method", "Low", "Mid", "High", "Included (1/0)", "Weight (input)", "Effective weight"])
        meth = [("dcf", "DCF", "dcf"), ("ccf", "Capitalized cash flow", "ccf"), ("market", "Market (EV/EBITDA)", "mkt")]
        for i, (m, lab, p) in enumerate(meth, start=4):
            ws.cell(i, 1, lab)
            for col, b in (("B", "low"), ("C", "mid"), ("D", "high")):
                put(ws, f"{col}{i}", f"={R[p + '_' + b]}", None, MONEY)
            if m == "market":
                put(ws, f"E{i}", f"={R['mkt_inc']}", None, "0")
            else:
                put(ws, f"E{i}", V["inc"][m], None, "0", YELLOW)
            put(ws, f"F{i}", V["w_in"][m], None, PCT, YELLOW)
            put(ws, f"G{i}", f"=E{i}*F{i}/SUMPRODUCT($E$4:$E$6,$F$4:$F$6)", f"w_{m}", PCT)
        ws.cell(8, 1, "Indicated enterprise value").font = Font(bold=True)
        for col, b in (("B", "low"), ("C", "mid"), ("D", "high")):
            put(ws, f"{col}8", f"=SUMPRODUCT({col}4:{col}6,$G$4:$G$6)", f"ev_{b}", MONEY, bold=True)
        ws.cell(9, 1, "Less: net debt at valuation date (term loan + revolver − cash above minimum operating cash)")
        ws["H8"], ws["I8"], ws["J8"] = "Term loan", "Revolver", "Cash"
        for col, k in (("H", "term_loan"), ("I", "revolver"), ("J", "cash")):
            put(ws, f"{col}9", f"={PD['open:' + k]}", None, MONEY)
        for col in "BCD":
            put(ws, f"{col}9", f"=-($H$9+$I$9-MAX(0,$J$9-{R['min_cash']}))", "net_debt" if col == "C" else None, MONEY)
        ws.cell(10, 1, "Add: redundant assets")
        for col in "BCD":
            put(ws, f"{col}10", f"={R['redundant']}", None, MONEY)
        ws.cell(11, 1, "Indicated equity value").font = Font(bold=True)
        for col, b in (("B", "low"), ("C", "mid"), ("D", "high")):
            put(ws, f"{col}11", f"=SUM({col}8:{col}10)", f"eq_{b}", MONEY, bold=True)
        ws.cell(13, 1, "Implied EV / maintainable EBITDA (mid)")
        put(ws, "C13", f"=C8/{R['maint']}", "implied_multiple", X)
        ws.cell(15, 1, "DCF value by Plan scenario (DCF tab)").font = Font(bold=True)
        for i, (sc, ref) in enumerate(scen_ref.items(), start=16):
            ws.cell(i, 1, sc)
            put(ws, f"C{i}", f"={ref}", None, MONEY)
        ws.column_dimensions["A"].width = 70
        for c in "BCDEFGHIJ":
            ws.column_dimensions[c].width = 15

        # Sensitivity (live)
        ws = wb.create_sheet("Sensitivity")
        ws["A1"] = "Live sensitivity grids (formulas; steps from the Inputs tab)"
        ws["A1"].font = Font(bold=True)
        ws["A3"] = "DCF enterprise value: WACC (rows) × terminal growth (columns)"
        for j in range(5):
            put(ws, f"{get_column_letter(2 + j)}4", f"={R['g']}+(COLUMN()-COLUMN($D$4))*{R['gstep']}", None, PCT, bold=True)
        for i in range(5):
            r = 5 + i
            put(ws, f"A{r}", f"={R['wacc']}+(ROW()-ROW($A$7))*{R['wstep']}", None, PCT, bold=True)
            for j in range(5):
                col = get_column_letter(2 + j)
                put(ws, f"{col}{r}", "=" + dcf_formula(f"$A{r}", f"{col}$4"), f"grid_dcf_{i}_{j}", MONEY)
        ws["A12"] = "Capitalized cash flow value: discount rate k (rows) × maintainable EBITDA (columns)"
        for j in range(5):
            put(ws, f"{get_column_letter(2 + j)}13", f"={R['maint']}*(1+(COLUMN()-COLUMN($D$13))*{R['estep']})", None,
                MONEY, bold=True)
        wdv_terms = "+".join(f"CCF!$C${u}*CCF!$D${u}*{R['t']}/({{k}}+CCF!$D${u})" for u in wdv_rows) or "0"
        for i in range(5):
            r = 14 + i
            put(ws, f"A{r}", f"={R['wacc']}+(ROW()-ROW($A$16))*{R['wstep']}", None, PCT, bold=True)
            for j in range(5):
                col = get_column_letter(2 + j)
                k, m = f"$A{r}", f"{col}$13"
                f = (f"=(({m}-MAX(0,{m}-{R['sust_capex']})*{R['wppf']})*(1-{R['t']})"
                     f"-{R['sust_capex']}*(1-{R['d_sust']}*{R['t']}/({k}+{R['d_sust']})))"
                     f"/({k}-{R['g']})+" + wdv_terms.format(k=k))
                put(ws, f"{col}{r}", f, f"grid_ccf_{i}_{j}", MONEY)
        ws.column_dimensions["A"].width = 14
        for j in range(5):
            ws.column_dimensions[get_column_letter(2 + j)].width = 16

        # Scorecard
        ws = wb.create_sheet("Scorecard")
        ws["A1"] = f"Go / no-go evaluation of the plan: {V['verdict']}"
        ws["A1"].font = Font(size=13, bold=True, color="C00000" if V["verdict"] != "GO" else "00703C")
        ws["A2"] = V["verdict_text"]
        head(ws, 4, ["#", "Type", "Criterion", "Result", "Detail", "What would fix it"])
        for i, x in enumerate(V["scorecard"], start=5):
            for j, k in enumerate(("id", "type", "criterion", "result", "detail", "fix"), start=1):
                ws.cell(i, j, x[k]).alignment = Alignment(wrap_text=True, vertical="top")
        for c, w in zip("ABCDEF", (5, 8, 48, 11, 50, 60)):
            ws.column_dimensions[c].width = w

        # Register: the value column links to the cell that holds the input
        ws = wb.create_sheet("Assumptions Register")
        keys = ["item", "value", "source", "citation", "confidence", "notes", "engine_note", "module", "type"]
        head(ws, 1, [h.replace("_", " ").title() for h in keys])
        alias = {"tax_rate": "t", "wppf_rate": "wppf", "terminal_growth": "g", "private_company_discount": "disc",
                 "sustaining_capex": "sust_capex"}
        for i, e in enumerate(self.register, start=2):
            for j, k in enumerate(keys, start=1):
                v = e[k]
                if k == "value":
                    ref = regref.get(e["item"]) or R.get(alias.get(e["item"], e["item"]))
                    if ref and "!" in ref:
                        v = "=" + ref
                    c = ws.cell(i, j, v)
                    if not (isinstance(v, str) and v.startswith("=")) and isinstance(v, (int, float)):
                        c.fill, c.font = YELLOW, BLUE       # an excluded comparable: input shown for the record
                    continue
                ws.cell(i, j, v)
        for c, w in zip("ABCDEFGHI", (36, 14, 14, 60, 11, 40, 36, 8, 12)):
            ws.column_dimensions[c].width = w
        return brlib.safe_save(wb.save, path), cmap


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", required=True)
    ap.add_argument("--engagement-root", required=True)
    ap.add_argument("--as-of")
    a = ap.parse_args(argv)
    as_of = dt.date.fromisoformat(a.as_of) if a.as_of else dt.date.today()
    v = Valuation(a.engagement_root, a.input, as_of)
    ok, ind_note = v.independence()
    if not ok:
        print(f"[{MODULE}] {ind_note}")
        brlib.append_manifest(a.engagement_root, {"module": MODULE, "version": VERSION, "step": "independence_screen",
                                                  "result": "STOPPED", "detail": ind_note, "type": "⚙ Script"})
        return 2
    V = v.compute()
    eng, ccy = v.proj["engagement"], v.proj["currency"]
    path = os.path.join(a.engagement_root, "4_Value", f"{eng}_Value_Model_{ccy}.xlsx")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    saved, cmap = v.write(path, ind_note)
    level = str(v.setup.get("report_level") or "Limited scope")
    checks = [{"check": "Method weights sum to 100%", "result": "PASS" if abs(sum(V["w_eff"].values()) - 1) < 1e-9 else "FAIL"},
              {"check": "Low <= mid <= high for every method and the conclusion",
               "result": "PASS" if all(V[f"{p}_low"] <= V[f"{p}_mid"] <= V[f"{p}_high"] for p in ("dcf", "ccf", "ev")) else "FAIL"},
              {"check": "WACC exceeds terminal growth", "result": "PASS" if V["wacc"] - V["wstep"] > V["g"] + V["gstep"] else "FAIL"},
              {"check": "Every input in the register has a source tag", "result": "PASS" if all(e["source"] for e in v.register) else "FAIL"}]
    checks += [{"check": "Input / register", "result": "WARN", "detail": m} for _, m in v.problems]
    flat = {k: V[k] for k in cmap if k in V}
    for k in cmap:
        if k.startswith("fcff_"):
            flat[k] = next(x["fcff"] for x in V["fc"] if x["year"] == k[5:])
        elif k.startswith("grid_dcf_"):
            i, j = map(int, k.split("_")[2:])
            flat[k] = v._dcf(V["wacc"] + (i - 2) * V["wstep"], V["g"] + (j - 2) * V["gstep"])[0]
        elif k.startswith("grid_ccf_"):
            i, j = map(int, k.split("_")[2:])
            flat[k] = v._ccf(V["wacc"] + (i - 2) * V["wstep"], V["maint_ebitda"] * (1 + (j - 2) * V["estep"]))[0]
        elif k.startswith("scen_dcf_"):
            flat[k] = V["scen_dcf"][k[len("scen_dcf_"):]]
        elif k.startswith("w_") and k[2:] in V["w_eff"]:
            flat[k] = V["w_eff"][k[2:]]
        elif k == "net_debt":
            flat[k] = -V["net_debt"]
    out = {"module": MODULE, "version": VERSION, "engagement": eng, "client": v.proj["client"], "currency": ccy,
           "valuation_date": str(v.setup["valuation_date"])[:10], "scenario": v.scen, "generated": str(as_of),
           "stamp": f"Prepared by: {MODULE} module v{VERSION} · Advisory Suite · {as_of:%d %b %Y} · Engagement {eng}",
           "framing": FRAMING.format(level=level), "report_level": level, "independence": ind_note,
           "wacc": {k: V[k] for k in ("risk_free", "equity_risk_premium", "beta", "size_premium", "company_specific_premium",
                                     "pre_tax_cost_of_debt", "debt_weight", "t", "ke", "kd_at", "wacc", "g")},
           "methods": {m: {"low": V[f"{p}_low"], "mid": V[f"{p}_mid"], "high": V[f"{p}_high"], "weight": V["w_eff"][m],
                           "included": bool(V["inc"][m])} for m, p in (("dcf", "dcf"), ("ccf", "ccf"), ("market", "mkt"))},
           "enterprise_value": {b: V[f"ev_{b}"] for b in ("low", "mid", "high")},
           "net_debt": V["net_debt"], "equity_value": {b: V[f"eq_{b}"] for b in ("low", "mid", "high")},
           "maintainable_ebitda": V["maint_ebitda"], "implied_multiple": V["implied_multiple"], "tv_share": V["tv_share"],
           "fcff": V["fc"], "scenario_dcf": V["scen_dcf"], "scorecard": V["scorecard"], "verdict": V["verdict"],
           "verdict_text": V["verdict_text"], "register": v.register, "checks": checks,
           "workbook": os.path.basename(saved), "cell_map": cmap, "cell_values": flat}
    hand = os.path.join(a.engagement_root, "_handoff", "valuation.json")
    brlib.safe_save(lambda p: json.dump(out, open(p, "w", encoding="utf-8"), indent=1, default=str), hand)
    fail = any(c["result"] == "FAIL" for c in checks)
    brlib.append_manifest(a.engagement_root, {"module": MODULE, "version": VERSION, "step": "valuation_engine",
                                              "inputs": ["_handoff/projection.json", "_handoff/assumptions.json",
                                                         os.path.basename(a.input)],
                                              "outputs": [os.path.relpath(saved, a.engagement_root), "_handoff/valuation.json"],
                                              "result": "FAIL" if fail else "PASS", "type": "⚙ Script"})
    print(f"[{MODULE}] Workbook: {saved}")
    print(f"[{MODULE}] WACC {V['wacc']:.2%} (Ke {V['ke']:.2%}), terminal growth {V['g']:.2%}, tax {V['t']:.1%}")
    for m, p in (("DCF", "dcf"), ("CCF", "ccf"), ("Market", "mkt")):
        print(f"[{MODULE}] {m:7} low {V[p + '_low']:>12,.0f}  mid {V[p + '_mid']:>12,.0f}  high {V[p + '_high']:>12,.0f}  "
              f"weight {V['w_eff'][{'DCF': 'dcf', 'CCF': 'ccf', 'Market': 'market'}[m]]:.0%}")
    print(f"[{MODULE}] EV      low {V['ev_low']:>12,.0f}  mid {V['ev_mid']:>12,.0f}  high {V['ev_high']:>12,.0f} {ccy}")
    print(f"[{MODULE}] Equity  low {V['eq_low']:>12,.0f}  mid {V['eq_mid']:>12,.0f}  high {V['eq_high']:>12,.0f} {ccy} "
          f"(net debt {V['net_debt']:,.0f}); implied EV/EBITDA {V['implied_multiple']:.2f}x; TV share {V['tv_share']:.0%}")
    print(f"[{MODULE}] Scorecard: {V['verdict']}")
    for x in V["scorecard"]:
        print(f"[{MODULE}]   {x['id']} {x['type']:6} {x['result']:7} {x['criterion']} -- {x['detail']}")
    for c in checks:
        print(f"[{MODULE}] {c['result']:4} {c['check']}" + (f": {c['detail']}" if c.get("detail") else ""))
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
