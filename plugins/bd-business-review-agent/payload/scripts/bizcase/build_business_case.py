"""Business case deliverables from the master narrative and the verified capex appraisal (Reporting from Plan).

    python scripts/bizcase/build_business_case.py <engagement root> [--draft] [--as-of YYYY-MM-DD] [--no-pdf]

Reads _work/business_case_narrative.json (drafted by the agent) and _handoff/capex_appraisal.json (verified). Runs the
narrative checks first and refuses to build if any FAILs, unless --draft (then every document is marked DRAFT).

Writes to <engagement>/3_Plan/ (each also as PDF unless --no-pdf or no desktop Office):
  <eng>_Business_Case_<CCY>.docx          master business case: designed cover, contents, 14 sections with charts and
                                          tables, sources, key assumptions, basis of preparation
  <eng>_Executive_Summary_<CCY>.docx      one page
  <eng>_Business_Case_Deck_<CCY>.pptx     board / investor deck, native (editable) charts
  <eng>_Business_Case_<Board|Bank|Investor>_<CCY>.docx   audience cuts: the master's own sections, the audience's ask
and _handoff/business_case.json. English only. Charts: scripts/bizcase/charts.py (validated palette).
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
import shutil
import sys
import tempfile

from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_MARKER_STYLE
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
for p in (HERE, SCRIPTS, os.path.join(SCRIPTS, "report")):
    sys.path.insert(0, p)
import brlib  # noqa: E402
import charts  # noqa: E402
import narrative as nv  # noqa: E402
from docx_pro import ProDoc  # noqa: E402
from pptx_kit import Deck  # noqa: E402
from stamp import firm_profile, reporting_stamp  # noqa: E402

AUD_FILE = {"board": "Board", "bank": "Bank", "investor": "Investor"}
DRIVER = {"price": "Selling prices", "volume": "Sales volumes", "var": "Variable cost a unit", "capex": "Capital cost",
          "fixed": "Fixed costs"}
SC = ("Base", "Downside", "Upside")


class Text:
    """Fills {{tokens}} from the verified model and turns [S#] into numbered references [n]."""

    def __init__(self, tv, sources):
        self.tv = tv
        self.num = {s["id"]: i + 1 for i, s in enumerate(sources)}

    def __call__(self, s):
        s = nv.fill(s or "", self.tv)
        return nv.CITE.sub(lambda m: "[" + ", ".join(str(self.num.get(x, "?")) for x in nv.CITE_IDS.findall(m.group(0))) + "]", s)


def mval(m):
    v, u = m["value"], (m.get("unit") or "").strip()
    if not isinstance(v, (int, float)):
        return f"{v} {u}".strip()
    txt = f"{v:,.0f}" if float(v).is_integer() and abs(v) >= 100 else f"{v:,.2f}".rstrip("0").rstrip(".")
    return f"{txt}%" if u == "%" else f"{txt} {u}".strip()


def lead(text, T):
    ss = nv.sentences(text)
    return T(ss[0] if ss else text)


def gist(text, T, limit=330):
    """Opening sentences of a paragraph up to about `limit` characters, for a slide card."""
    out = ""
    for sent in nv.sentences(T(text)):
        if out and len(out) + len(sent) > limit:
            break
        out = (out + " " + sent).strip()
    return out


def mn(v):
    return "–" if v is None or abs(v) < 0.05e6 else (f"({abs(v) / 1e6:,.1f})" if v < 0 else f"{v / 1e6:,.1f}")


def short_tk(s):
    return s.replace(" million", " m")


# ====================================================================== Word documents
class Writer:
    def __init__(self, nar, meta, tv, T, ch, prof):
        self.nar, self.meta, self.tv, self.T, self.ch, self.prof = nar, meta, tv, T, ch, prof
        self.fr = nv.frames()
        self.secdefs = {s["id"]: s for s in self.fr["sections"]}

    def section(self, D, sid, number, aud=None):
        nar, meta, T, ch, tv = self.nar, self.meta, self.T, self.ch, self.tv
        sec = nar["sections"].get(sid) or {}
        M, B = meta["metrics"], meta["metrics"]["Base"]
        S, nc, fy0, N = meta["series"]["Base"], meta["nc"], meta["first_fy"], meta["N"]
        ops = list(range(nc, nc + N))
        D.h1(f"{number}. {self.secdefs[sid]['title']}", new_page=sid in ("market", "financials", "risks"))
        if sec.get("key_message"):
            D.callout(T(sec["key_message"]))
        if sid == "summary":
            D.kpi_tiles([(short_tk(tv["project_cost"][1]), "total project cost"),
                         (tv["irr"][1], f"project IRR (hurdle {tv['wacc'][1]})"),
                         (short_tk(tv["npv"][1]), "project NPV"), (tv["dscr_min"][1], "minimum DSCR")])
        for p in sec.get("paragraphs") or []:
            D.body(T(p))
        for b in sec.get("bullets") or []:
            D.bullet(T(b))
        model_src = f"verified appraisal model ({meta['workbook']})"
        if sid == "market":
            if "market" in ch:
                D.figure(ch["market"], "Market trend from published data.", T(" ".join(f"[{s}]" for s in ch["market_source"])))
            if nar.get("market_data"):
                D.grid(["Market indicator", "Value", "Year", "Source"],
                       [[T(m["label"]), mval(m), str(m.get("year", "")), T(f"[{m['source']}]")] for m in nar["market_data"]],
                       widths=[8.6, 4, 2.2, 2.2], left=(0,), caption="Market indicators (each with its numbered source).")
        if sid == "competition" and nar.get("competitors"):
            D.grid(["Competitor group", "How they compete", "Source"],
                   [[c["name"], T(c.get("position", "")), T(f"[{c['source']}]") if c.get("source") else ""] for c in nar["competitors"]],
                   widths=[4.2, 11, 1.8], left=(0, 1), caption="Competitive landscape.")
        if sid == "options" and nar.get("options"):
            D.grid(["Option", "Advantages", "Drawbacks", "Verdict"],
                   [[o["name"], T(o.get("pros", "")), T(o.get("cons", "")), o.get("verdict", "").capitalize()] for o in nar["options"]],
                   widths=[3.6, 5.6, 5.6, 2.2], left=(0, 1, 2, 3), caption="Options considered.",
                   bold_rows=[i for i, o in enumerate(nar["options"]) if o.get("verdict") == "recommended"])
        if sid == "project":
            D.figure(ch["capex"], "Where the money goes.", model_src)
            rows = [[p["name"], p["cls"], f"{p['import_share']:.0%}", f"{p['amount'] / 1e6:,.1f}", f"{p['total'] / 1e6:,.1f}"]
                    for p in meta["packages"]]
            rows.append(["Capital cost", "", "", f"{sum(p['amount'] for p in meta['packages']) / 1e6:,.1f}",
                         f"{B['gross_capex'] / 1e6:,.1f}"])
            D.grid(["Package", "Tax class", "Imported", "Quoted (Tk m)", "With contingency and duty (Tk m)"], rows,
                   widths=[6.4, 2, 2, 2.8, 3.8], left=(0, 1), total_rows=(len(rows) - 1,), caption="Capital cost by package.")
            D.figure(ch["util"], "Ramp-up of the new line.", model_src)
        if sid == "commercial":
            D.figure(ch["rev_ebitda"], "Revenue and EBITDA from the new line.", model_src)
        if sid == "financials":
            D.figure(ch["funding"], "How the project is funded.", model_src)
            D.grid(["Uses of funds", "Tk m", "Sources of funds", "Tk m"], [
                ["Capital cost (with contingency and duty)", mn(B["gross_capex"]), "Term loan", mn(B["loan"])],
                ["Interest during construction", mn(B["idc"]), "Sponsors' equity", mn(B["equity"])],
                ["Upfront fee", mn(B["fee"]), "", ""],
                ["Total project cost", mn(B["project_cost"]), "Total", mn(B["loan"] + B["equity"])]],
                widths=[6, 2.5, 6, 2.5], left=(0, 2), total_rows=(3,), caption="Sources and uses of funds.")
            D.grid(["Measure", "Downside", "Base", "Upside"], [
                ["Project NPV (Tk m)"] + [mn(M[s]["npv"]) for s in ("Downside", "Base", "Upside")],
                ["Project IRR"] + [nv.fmt_value(M[s]["irr"], "pct2") for s in ("Downside", "Base", "Upside")],
                ["Modified IRR"] + [nv.fmt_value(M[s]["mirr"], "pct2") for s in ("Downside", "Base", "Upside")],
                ["Equity IRR"] + [nv.fmt_value(M[s]["eq_irr"], "pct2") for s in ("Downside", "Base", "Upside")],
                ["Payback from start of operations (years)"] + [f"{M[s]['payback'] - nc:.1f}" if M[s]["payback"] else "beyond"
                                                                for s in ("Downside", "Base", "Upside")],
                ["Minimum DSCR"] + [nv.fmt_value(M[s]["dscr_min"], "x") for s in ("Downside", "Base", "Upside")],
                ["LLCR"] + [nv.fmt_value(M[s]["llcr"], "x") for s in ("Downside", "Base", "Upside")],
                ["Break-even capacity"] + [nv.fmt_value(M[s]["bep"], "pct1") for s in ("Downside", "Base", "Upside")]],
                widths=[7.6, 3.1, 3.1, 3.1], caption=f"Returns and cover by scenario (hurdle rate {tv['wacc'][1]}).",
                bold_rows=(0, 1, 5))
            D.figure(ch["scenarios"], "Value created in each scenario.", model_src)
            D.grid(["Tk m"] + [f"FY{str(fy0 + i)[2:]}" for i in ops], [
                ["Revenue"] + [mn(S["rev"][i]) for i in ops], ["EBITDA"] + [mn(S["ebitda"][i]) for i in ops],
                ["Profit after tax"] + [mn(S["pat"][i]) for i in ops], ["CFADS"] + [mn(S["cfads"][i]) for i in ops],
                ["Debt service"] + [mn(S["ds"][i]) for i in ops],
                ["DSCR"] + [nv.fmt_value(S["dscr"][i], "x") if S["dscr"][i] is not None else "–" for i in ops]],
                widths=[2.6] + [14.4 / N] * N, size=7.5, bold_rows=(1, 5), caption="Projected results, Base case.")
            D.figure(ch["dscr"], "Debt service cover in each year of the loan.", model_src)
            D.figure(ch["loan"], "Term loan drawn during construction and repaid after the grace period.", model_src)
            D.figure(ch["cumcash"], "The investment and its recovery.", model_src)
        if sid == "risks":
            D.figure(ch["tornado"], "Which assumptions move the value most (each driver moved 10% on its own).", model_src)
            be = meta["sensitivity"]["breakeven"]
            rows = [[lab, nv.fmt_value(be.get(k), f) if be.get(k) else "not in range"] for k, lab, f in (
                ("price_dscr1", "Fall in selling prices that takes the minimum DSCR to 1.00x", "drop"),
                ("volume_dscr1", "Fall in sales volumes that takes the minimum DSCR to 1.00x", "drop"),
                ("price_npv0", "Fall in selling prices that takes NPV to nil", "drop"),
                ("var_npv0", "Rise in variable cost a unit that takes NPV to nil", "rise"),
                ("capex_npv0", "Capital cost overrun that takes NPV to nil", "rise"))]
            D.grid(["Breakeven (all else at Base)", "Headroom"], rows, widths=[13, 4], caption="How far each assumption can "
                   "move before the project fails a test (re-run in Excel).")
            if nar.get("risks"):
                D.grid(["Risk", "Rating", "Assessment", "Mitigant"],
                       [[r["risk"], r.get("rating", ""), T(r.get("assessment", "")), T(r.get("mitigant", ""))] for r in nar["risks"]],
                       widths=[3.6, 1.6, 5.9, 5.9], left=(0, 1, 2, 3), caption="Risk register.")
        if sid == "implementation":
            if nar.get("milestones"):
                D.grid(["Milestone", "Target", "Responsible"],
                       [[T(m["milestone"]), T(m.get("date", "")), T(m.get("owner", ""))] for m in nar["milestones"]],
                       widths=[9.4, 3.4, 4.2], left=(0, 1, 2), caption="Implementation milestones.")
            if nar.get("kpis"):
                D.body("Progress will be reported against these indicators:", italic=True)
                for k in nar["kpis"]:
                    D.bullet(T(k))
        if sid == "ask":
            asks = nar.get("asks") or {}
            items = [(aud, asks[aud])] if aud and asks.get(aud) else list(asks.items())
            D.grid(["Audience", "Decision requested"], [[self.fr["audiences"][a]["label"], T(t)] for a, t in items],
                   widths=[4, 13], left=(0, 1), caption="What we ask.")

    def back_matter(self, D, draft):
        nar, meta, prof = self.nar, self.meta, self.prof
        D.h1("Appendix A. Sources", new_page=True)
        D.grid(["#", "Source", "Date", "Quality"],
               [[str(i), f"{s['publisher']}: {s['title']}" + (f"  {s['url']}" if s.get("url") else "")
                 + (f"  (accessed {s['accessed']})" if s.get("accessed") else "") + (f"  {s['note']}" if s.get("note") else ""),
                 s.get("date", ""), s["quality"]] for i, s in enumerate(nar.get("sources") or [], start=1)],
               widths=[0.8, 12.2, 2.2, 1.8], left=(0, 1, 2, 3), size=7.5)
        D.h1("Appendix B. Key assumptions")
        t = meta["terms"]
        D.grid(["Assumption", "Value"], [
            ["Construction / operating years", f"{meta['nc']} / {meta['N']} (from FY{meta['first_fy']})"],
            ["Project discount rate / cost of equity", f"{t['wacc']:.1%} / {t['ke']:.1%}"],
            ["Term loan share / rate / grace / repayment", f"{t['debt_share']:.0%} / {t['tl_rate']:.2%} / {t['grace']} yr / "
                                                          f"{t['repay_years']} yrs equal principal"],
            ["Cash credit share of working capital / rate", f"{t['cc_share']:.0%} / {t['cc_rate']:.2%}"],
            ["Contingency / salvage value", f"{t['contingency']:.0%} / {t['salvage_pct']:.0%} of capital cost"],
            ["Company tax category / WPPF / accelerated depreciation",
             f"{t['company_category'].replace('_', ' ')} / {'yes' if t['wppf'] else 'no'} / {'yes' if t['accelerated'] else 'no'}"],
            ["Capacity utilisation", ", ".join(f"{u:.0%}" for u in meta["util"])]] +
            [[f"{p['name']}: capacity, price, variable cost", f"{p['capacity']:,.0f} {p.get('unit', '')}; Tk {p['price']:,.2f}; "
              f"Tk {p['var']:,.2f}"] for p in meta["products"]], widths=[7.5, 9.5], left=(0, 1))
        D.h1("Basis of preparation")
        for k in ("fofi_projection", "management_information", "tax_estimates"):
            D.bullet(prof["disclaimers"][k])
        D.bullet(f"Every financial figure comes from the capital project appraisal model {meta['workbook']}, whose desktop "
                 "Excel recalculation was verified against an independent engine for every scenario, sensitivity and "
                 "break-even. Market figures carry a numbered source (Appendix A); client statements are marked as such.")
        if draft:
            D.bullet("DRAFT: the narrative checks have open points; not for issue.")


def build(root, draft=False, as_of=None, pdf=True):
    checks, nar = nv.check(root)
    fails = [c for c in checks if c[0] == "FAIL"]
    if fails and not draft:
        raise SystemExit("[Reporting] Business case narrative has FAILs; fix them or build with --draft:\n  - "
                         + "\n  - ".join(f"{i}: {d}" for _, i, d in fails[:15]))
    meta, _ = nv.model(root)
    tv = nv.token_values(meta)
    T = Text(tv, nar.get("sources") or [])
    fr = nv.frames()
    prof = firm_profile()
    as_of = as_of or dt.date.today().isoformat()
    eng, ccy = meta["engagement"], meta["currency"]
    company = nar.get("company") or meta.get("client_name") or ""
    unconfirmed = [c for c in checks if c[0] == "WARN" and "confirmed by the client" in c[2]]
    status = ("DRAFT - narrative checks open" if fails else "Draft for client confirmation" if unconfirmed else "Final")
    st = reporting_stamp("Plan", eng, as_of, ["Business case"])
    ctype = fr["types"][nar["case_type"]]
    fy0, TT = meta["first_fy"], meta["nc"] + meta["N"]
    basis_line = (f"{ccy} (Tk), excluding VAT | FY{fy0}-FY{fy0 + TT - 1} (1 July - 30 June) | IFRS as adopted in Bangladesh | "
                  f"Projection - restricted distribution | {status}")
    out_dir = os.path.join(root, "3_Plan")
    work = os.path.join(root, "_work", "charts")
    ch = charts.all_charts(meta, nar, work)
    W = Writer(nar, meta, tv, T, ch, prof)
    paths = {}
    date_txt = dt.date.fromisoformat(as_of).strftime("%d %B %Y")

    def new_doc(subtitle, focus=None):
        D = ProDoc(prof)
        fields = [("The question", ctype["core_question"]), ("Recommendation", T((nar["sections"].get("ask") or {}).get("key_message", "")))]
        if focus:
            fields.append(("Focus", focus))
        fields += [("Basis", basis_line), ("Date", date_txt)]
        D.cover_page(company, nar.get("title", ""), subtitle,
                     tiles=[(short_tk(tv["project_cost"][1]), "total project cost"), (tv["irr"][1], f"project IRR vs {tv['wacc'][1]} hurdle"),
                            (short_tk(tv["npv"][1]), "net present value"), (tv["dscr_min"][1], "minimum debt service cover")],
                     fields=fields, status=status, prepared_by=f"Prepared by {prof['firm_name']} with the management of {company}.")
        D.toc()
        D.running(f"{company}  |  {nar.get('title', '')}  |  {subtitle}", [basis_line, st])
        return D

    # master
    D = new_doc(f"Business case: {ctype['label'].lower()}")
    for i, s in enumerate(fr["sections"], start=1):
        W.section(D, s["id"], i)
    W.back_matter(D, bool(fails))
    paths["master"] = D.save(os.path.join(out_dir, f"{eng}_Business_Case_{ccy}.docx"))

    # one-page executive summary
    paths["summary"] = exec_summary(nar, meta, tv, T, ch, prof, company, basis_line, st, status,
                                    os.path.join(out_dir, f"{eng}_Executive_Summary_{ccy}.docx"), paths["master"])
    # audience cuts
    for aud, spec in fr["audiences"].items():
        D = new_doc(f"Business case for the {spec['label'].lower()}", spec["focus"])
        for i, sid in enumerate(spec["sections"], start=1):
            W.section(D, sid, i, aud=aud)
        if aud == "bank":
            bpp = [f for f in os.listdir(out_dir) if f.endswith(f"_Bank_Project_Proposal_{ccy}.docx")]
            D.callout("Attached: " + (bpp[0] + " - loan structure, repayment schedule, Bangladesh Bank regulatory checks and "
                                      "the credit-file document list." if bpp else
                                      "run scripts/report/bank_project_proposal.py for the bank project proposal."), "For the bank")
        W.back_matter(D, bool(fails))
        paths[aud] = D.save(os.path.join(out_dir, f"{eng}_Business_Case_{AUD_FILE[aud]}_{ccy}.docx"))
    # deck
    paths["deck"] = build_deck(nar, meta, tv, T, prof, company, st, status, basis_line,
                               os.path.join(out_dir, f"{eng}_Business_Case_Deck_{ccy}.pptx"))
    pdfs = export_pdfs(list(paths.values())) if pdf else {}
    res = {"module": "Reporting", "source_module": "Plan", "engagement": eng, "as_of": as_of, "status": status,
           "case_type": nar["case_type"], "outputs": {k: os.path.basename(v) for k, v in paths.items()},
           "pdf": {os.path.basename(k): os.path.basename(v) for k, v in pdfs.items()},
           "checks": [{"level": a, "item": b, "detail": c} for a, b, c in checks]}
    json.dump(res, open(os.path.join(root, "_handoff", "business_case.json"), "w", encoding="utf-8"), indent=1)
    brlib.append_manifest(root, {"module": "Reporting", "version": "1.1", "step": "business_case",
                                 "inputs": ["_work/business_case_narrative.json", "_handoff/capex_appraisal.json"],
                                 "outputs": [os.path.relpath(p, root) for p in list(paths.values()) + list(pdfs.values())],
                                 "result": status, "type": "⚙ Script + 🧠 narrative"})
    return paths, res


def exec_summary(nar, meta, tv, T, ch, prof, company, basis_line, st, status, path, master):
    D = ProDoc(prof)
    sec = D.doc.sections[0]
    sec.top_margin = sec.bottom_margin = sec.left_margin = sec.right_margin = sec.left_margin
    from docx_pro import NAVY, no_table_borders, rgb, shade
    from docx.shared import Cm, Pt
    band = D.doc.add_table(rows=1, cols=1)
    no_table_borders(band)
    c = band.rows[0].cells[0]
    c.width = Cm(D.width_cm)
    shade(c, NAVY)
    r = c.paragraphs[0].add_run(company.upper() + "  |  EXECUTIVE SUMMARY")
    r.font.size, r.font.bold, r.font.color.rgb = Pt(8.5), True, rgb("CADCE8")
    p = c.add_paragraph()
    r = p.add_run(nar.get("title", ""))
    r.font.size, r.font.bold, r.font.color.rgb, r.font.name = Pt(17), True, rgb("FFFFFF"), "Cambria"
    D.doc.add_paragraph().paragraph_format.space_after = Pt(0)
    D.callout(T(nar.get("headline", "")), "The decision")
    B = meta["metrics"]["Base"]
    D.kpi_tiles([(short_tk(tv["project_cost"][1]), "total project cost"), (short_tk(tv["loan"][1]), f"term loan ({tv['debt_share'][1]})"),
                 (tv["irr"][1], f"project IRR (hurdle {tv['wacc'][1]})"), (tv["eq_irr"][1], "equity IRR"),
                 (tv["dscr_min"][1], "minimum DSCR")])
    for sid, lab in (("opportunity", "Why"), ("market", "Market"), ("competition", "Right to win"), ("project", "Project"),
                     ("risks", "Risk")):
        km = (nar["sections"].get(sid) or {}).get("key_message")
        if km:
            D.bullet(T(km), lab + ":")
    D.figure(ch["dscr"], "Debt service cover by year (Base case).", "verified appraisal model", width_cm=14.5)
    ask = (nar["sections"].get("ask") or {}).get("key_message")
    if ask:
        D.callout(T(ask), "Recommendation")
    D.body(f"Payback {B['payback'] - meta['nc']:.1f} years from the start of operations; Downside NPV {tv['down_npv'][1]}. "
           f"Full analysis, sources and basis of preparation: {os.path.basename(master)}. "
           + prof["disclaimers"]["fofi_projection"], italic=True, size=7.5, color="6B7280")
    D.running(f"{company}  |  Executive summary", [basis_line, st])
    return D.save(path)


# ====================================================================== deck
BLUE, ORANGE, AQUA = RGBColor(0x2A, 0x78, 0xD6), RGBColor(0xEB, 0x68, 0x34), RGBColor(0x1B, 0xAF, 0x7A)
RED, GREEN, AMBER_BG, RED_BG, GREEN_BG = (RGBColor(0xB4, 0x23, 0x18), RGBColor(0x1F, 0x7A, 0x4D), RGBColor(0xFD, 0xF0, 0xD5),
                                          RGBColor(0xFB, 0xE4, 0xE2), RGBColor(0xDD, 0xF2, 0xE6))


def build_deck(nar, meta, tv, T, prof, company, st, status, basis_line, path):
    D = Deck(prof, f"{company}  |  {nar.get('title', '')}  |  {meta['currency']}, FY{meta['first_fy']}-FY"
                   f"{meta['first_fy'] + meta['nc'] + meta['N'] - 1}  |  Projection, restricted  |  {status}")
    D.SERIES = [BLUE, ORANGE, AQUA]
    secs, M, B = nar["sections"], meta["metrics"], meta["metrics"]["Base"]
    S, nc, fy0, N = meta["series"]["Base"], meta["nc"], meta["first_fy"], meta["N"]
    ops = list(range(nc, nc + N))
    yrs = [f"FY{str(fy0 + i)[2:]}" for i in ops]
    km = lambda sid: T((secs.get(sid) or {}).get("key_message", ""))  # noqa: E731
    paras = lambda sid: (secs.get(sid) or {}).get("paragraphs") or []  # noqa: E731

    def notes(s, sid):
        s.notes_slide.notes_text_frame.text = "\n\n".join(T(p) for p in paras(sid))

    def card(s, x, y, w, h, title, body, accent=BLUE, size=12):
        D.rect(s, x, y, w, h, D.TINT, shape=MSO_SHAPE.RECTANGLE)
        bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(0.08), Inches(h))
        bar.fill.solid()
        bar.fill.fore_color.rgb = accent
        bar.line.fill.background()
        two = len(title) > (w - 0.4) * 9
        D.tb(s, x + 0.25, y + 0.15, w - 0.4, 0.75 if two else 0.45, title, 14, True, D.NAVY, D.HEAD)
        D.tb(s, x + 0.25, y + (0.95 if two else 0.65), w - 0.4, h - (1.05 if two else 0.75), body, size, color=D.INK)

    def badge(s, x, y, text, fg, bg, w=1.2):
        b = D.rect(s, x, y, w, 0.32, bg)
        tf = b.text_frame
        tf.margin_left = tf.margin_right = Inches(0.04)
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = text
        r.font.size, r.font.bold, r.font.color.rgb, r.font.name = Pt(10), True, fg, D.BODY

    def title_slide():
        s = D.new_slide(None, dark=True)
        band = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, Inches(5.9), D.prs.slide_width, Inches(0.08))
        band.fill.solid()
        band.fill.fore_color.rgb = BLUE
        band.line.fill.background()
        D.tb(s, 0.8, 1.2, 11.5, 0.5, company.upper(), 14, True, D.DARK_TEXT)
        D.tb(s, 0.8, 1.75, 11.8, 1.6, nar.get("title", ""), 40, True, D.WHITE, D.HEAD)
        D.tb(s, 0.8, 3.4, 11.5, 0.6, f"Business case: {nv.frames()['types'][nar['case_type']]['label'].lower()}", 18,
             color=D.DARK_TEXT)
        D.tb(s, 0.8, 4.4, 11.6, 1.2, T(nar.get("headline", "")), 15, color=D.WHITE, italic=True)
        badge(s, 0.8, 6.2, status.upper(), D.NAVY, RGBColor(0xF2, 0xB6, 0x5A), w=3.6)
        D.stamp_note(s, st, dark=True)

    title_slide()
    # 2 executive summary
    s = D.new_slide("Executive summary", km("summary"))
    for i, (v, lab) in enumerate(((short_tk(tv["project_cost"][1]), "total project cost"),
                                  (tv["irr"][1], f"project IRR vs {tv['wacc'][1]} hurdle"),
                                  (short_tk(tv["npv"][1]), "net present value"), (tv["dscr_min"][1], "minimum DSCR"))):
        D.stat(s, 0.6 + i * 3.1, 1.85, 2.9, 1.35, v, lab, vsize=26)
    pts = [(lab + ":", T((secs.get(sid) or {}).get("key_message", ""))) for sid, lab in
           (("opportunity", "Why"), ("market", "Market"), ("competition", "Right to win"), ("risks", "Risk"))]
    D.bullets(s, 0.6, 3.4, 12.1, 2.4, pts, size=13, space=6)
    D.rect(s, 0.6, 5.85, 12.1, 0.75, D.NAVY, shape=MSO_SHAPE.RECTANGLE)
    D.tb(s, 0.85, 5.9, 11.6, 0.65, "Recommendation: " + km("ask"), 13, True, D.WHITE, anchor=MSO_ANCHOR.MIDDLE)
    notes(s, "summary")
    # 3 agenda
    s = D.new_slide("Contents")
    items = ["The opportunity and why now", "The market", "Competition and our right to win", "Options considered",
             "The project and its timetable", "The financial case", "Debt service and funding", "Risks and sensitivities",
             "Recommendation and the ask"]
    for i, it in enumerate(items):
        y = 1.6 + i * 0.55
        badge(s, 0.8, y, f"{i + 1:02d}", D.WHITE, D.NAVY, w=0.6)
        D.tb(s, 1.6, y - 0.03, 10, 0.4, it, 17, color=D.INK)
    # 4 opportunity
    s = D.new_slide("The opportunity and why now", km("opportunity"))
    ps = paras("opportunity")
    for i, (ttl, acc) in enumerate((("Demand we cannot serve", BLUE), ("Why now", ORANGE), ("If we do nothing", RED))):
        if i < len(ps):
            card(s, 0.6 + i * 4.1, 1.9, 3.9, 4.5, ttl, gist(ps[i], T, 360), acc, size=13)
    notes(s, "opportunity")
    # 5 company
    s = D.new_slide("Who we are", km("company"))
    D.bullets(s, 0.6, 1.9, 7.2, 4.6, [lead(p, T) for p in paras("company")], size=15)
    card(s, 8.2, 1.9, 4.5, 4.5, "The project at a glance",
         f"Capital cost {short_tk(tv['gross_capex'][1])}\nTotal project cost {short_tk(tv['project_cost'][1])}\n"
         f"Construction {tv['nc'][1]} years from FY{tv['first_fy'][1]}\nOperation from FY{tv['cod_fy'][1]}\n"
         f"Ramp-up {tv['year1_util'][1]} to {tv['peak_util'][1]} of capacity", BLUE, size=13)
    notes(s, "company")
    # 6 market
    s = D.new_slide("The market", km("market"))
    md = nar.get("market_data") or []
    groups = {}
    for m in md:
        if isinstance(m["value"], (int, float)):
            groups.setdefault((m["label"], m.get("unit", "")), []).append(m)
    trend = next(((k, v) for k, v in groups.items() if len(v) >= 2), None)
    x0 = 0.6
    if trend:
        (lab, unit), pts_ = trend
        pts_ = sorted(pts_, key=lambda m: str(m["year"]))
        c = D.chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, [str(m["year"]) for m in pts_], [(f"{lab} ({unit})", [m["value"] for m in pts_])],
                    0.6, 1.8, 4.3, 4.6, legend=False, labels=True, fmt="#,##0.0")
        c.has_title = True
        c.chart_title.text_frame.text = f"{lab} ({unit}) {T(' '.join(f'[{x}]' for x in sorted({m['source'] for m in pts_})))}"
        c.chart_title.text_frame.paragraphs[0].runs[0].font.size = Pt(12)
        x0 = 5.2
    other = [m for m in md if not trend or (m["label"], m.get("unit", "")) != trend[0]]
    rows = [["Indicator", "Value", "Year", "Src"]] + [[T(m["label"]), mval(m), str(m.get("year", "")), T(f"[{m['source']}]")]
                                                     for m in other[:7]]
    D.table(s, x0, 1.85, 12.7 - x0, rows, [(12.7 - x0) - 3.6, 1.9, 1.0, 0.7], size=11, row_h=0.42)
    if trend:
        c.value_axis.tick_labels.number_format = "#,##0"
    D.tb(s, x0, 5.5, 12.7 - x0, 0.9, lead(paras("market")[-1], T) if paras("market") else "", 11, color=D.MUTED, italic=True)
    notes(s, "market")
    # 7 competition
    s = D.new_slide("Competition and our right to win", km("competition"))
    comp = nar.get("competitors") or []
    rows = [["Competitor group", "How they compete", "Src"]] + [[c["name"], T(c.get("position", "")), T(f"[{c['source']}]")
                                                               if c.get("source") else ""] for c in comp]
    D.table(s, 0.6, 1.85, 7.0, rows, [2.3, 4.1, 0.6], size=11, row_h=0.62, left_cols=(0, 1))
    ps = paras("competition")
    card(s, 7.9, 1.85, 4.8, 4.6, "Our right to win", gist(ps[1], T, 520) if len(ps) > 1 else "", GREEN, size=13)
    notes(s, "competition")
    # 8 options
    if nar.get("options"):
        s = D.new_slide("Options considered", km("options"))
        opts = nar["options"][:4]
        w = (12.1 - 0.2 * (len(opts) - 1)) / len(opts)
        for i, o in enumerate(opts):
            x = 0.6 + i * (w + 0.2)
            rec = o.get("verdict") == "recommended"
            card(s, x, 1.9, w, 3.7, o["name"], f"For: {T(o.get('pros', ''))}\n\nAgainst: {T(o.get('cons', ''))}",
                 GREEN if rec else D.MUTED, 14)
            badge(s, x, 5.75, "RECOMMENDED" if rec else "REJECTED", GREEN if rec else RED, GREEN_BG if rec else RED_BG, w=w)
        notes(s, "options")
    # 9 project
    s = D.new_slide("The project", km("project"))
    pk = sorted(meta["packages"], key=lambda p: p["total"])
    c = D.chart(s, XL_CHART_TYPE.BAR_CLUSTERED, [p["name"] for p in pk], [("Tk million", [round(p["total"] / 1e6, 1) for p in pk])],
                0.6, 1.8, 7.4, 4.7, legend=False, labels=True, fmt="#,##0.0")
    c.has_title = True
    c.chart_title.text_frame.text = "Capital cost by package (Tk million)"
    c.chart_title.text_frame.paragraphs[0].runs[0].font.size = Pt(12)
    D.bullets(s, 8.3, 1.9, 4.4, 4.6, [lead(p, T) for p in paras("project")], size=13)
    notes(s, "project")
    # 10 timeline
    if nar.get("milestones"):
        s = D.new_slide("Implementation timetable", km("implementation"))
        ms = nar["milestones"][:7]
        w = 12.1 / len(ms)
        for i, m in enumerate(ms):
            x = 0.6 + i * w
            sh = s.shapes.add_shape(MSO_SHAPE.CHEVRON if i else MSO_SHAPE.PENTAGON, Inches(x), Inches(2.0), Inches(w + 0.05),
                                    Inches(0.9))
            sh.fill.solid()
            sh.fill.fore_color.rgb = D.NAVY if i < len(ms) - 1 else GREEN
            sh.line.fill.background()
            tf = sh.text_frame
            tf.paragraphs[0].alignment = PP_ALIGN.CENTER
            r = tf.paragraphs[0].add_run()
            r.text = T(m.get("date", ""))
            r.font.size, r.font.bold, r.font.color.rgb = Pt(12), True, D.WHITE
            D.tb(s, x + 0.1, 3.1, w - 0.15, 1.6, T(m["milestone"]), 12, True, D.INK)
            D.tb(s, x + 0.1, 4.6, w - 0.15, 0.8, m.get("owner", ""), 10, color=D.MUTED, italic=True)
        D.bullets(s, 0.6, 5.5, 12.1, 1.1, [", ".join(T(k) for k in (nar.get("kpis") or [])[:5])], size=12)
        notes(s, "implementation")
    # 11 revenue and EBITDA + utilisation
    s = D.new_slide("Revenue and EBITDA", km("commercial"))
    c = D.chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, yrs, [("Revenue", [round(S["rev"][i] / 1e6, 1) for i in ops]),
                                                         ("EBITDA", [round(S["ebitda"][i] / 1e6, 1) for i in ops])],
                0.6, 1.8, 8.3, 4.7, legend=True, fmt="#,##0")
    c.has_title = True
    c.chart_title.text_frame.text = "Tk million, Base case"
    c.chart_title.text_frame.paragraphs[0].runs[0].font.size = Pt(12)
    u = D.chart(s, XL_CHART_TYPE.LINE_MARKERS, yrs, [("Capacity utilisation", [round(x, 3) for x in meta["util"]])],
                9.1, 1.8, 3.7, 4.7, legend=False, fmt="0%")
    u.has_title = True
    u.chart_title.text_frame.text = "Capacity utilisation"
    u.chart_title.text_frame.paragraphs[0].runs[0].font.size = Pt(12)
    u.value_axis.maximum_scale, u.value_axis.minimum_scale = 1.0, 0
    notes(s, "commercial")
    # 12 funding and returns
    s = D.new_slide("Cost, funding and returns", km("financials"))
    for i, (v, lab) in enumerate(((short_tk(tv["loan"][1]), f"term loan at {tv['tl_rate'][1]}"),
                                  (short_tk(tv["equity"][1]), "sponsors' equity"), (tv["eq_irr"][1], "equity IRR"),
                                  (tv["bep"][1], "break-even capacity"))):
        D.stat(s, 0.6 + i * 3.1, 1.85, 2.9, 1.3, v, lab, vsize=24)
    order = ("Downside", "Base", "Upside")
    c = D.chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, list(order), [("Project NPV (Tk m)", [round(M[x]["npv"] / 1e6, 1) for x in order])],
                0.6, 3.35, 6.0, 3.2, legend=False, labels=True, fmt="#,##0")
    c.has_title = True
    c.chart_title.text_frame.text = "Project NPV by scenario (Tk million)"
    c.chart_title.text_frame.paragraphs[0].runs[0].font.size = Pt(12)
    rows = [["", "Downside", "Base", "Upside"]] + [[lab] + [f(M[x]) for x in ("Downside", "Base", "Upside")] for lab, f in (
        ("Project IRR", lambda m: nv.fmt_value(m["irr"], "pct2")), ("Equity IRR", lambda m: nv.fmt_value(m["eq_irr"], "pct2")),
        ("Min DSCR", lambda m: nv.fmt_value(m["dscr_min"], "x")), ("Payback (ops, yrs)", lambda m: f"{m['payback'] - nc:.1f}"
                                                                     if m["payback"] else "beyond"))]
    D.table(s, 6.9, 3.45, 5.8, rows, [2.2, 1.2, 1.2, 1.2], size=12, row_h=0.5)
    notes(s, "financials")
    # 13 debt service
    s = D.new_slide("Debt service", f"Minimum cover {tv['dscr_min'][1]}, average {tv['dscr_avg'][1]}; loan repaid over "
                                    f"{tv['repay_years'][1]} years after a {tv['grace'][1]}-year grace period")
    dy = [(y, S["dscr"][i]) for y, i in zip(yrs, ops) if S["dscr"][i] is not None]
    c = D.chart(s, XL_CHART_TYPE.LINE_MARKERS, [y for y, _ in dy], [("DSCR", [round(v, 2) for _, v in dy]),
                                                                    ("1.00x: debt service just covered", [1.0] * len(dy))],
                0.6, 1.8, 7.2, 4.7, legend=True, fmt='0.0"x"')
    c.plots[0].series[1].format.line.color.rgb = RED
    c.plots[0].series[1].format.line.dash_style = 4
    c.plots[0].series[1].marker.style = XL_MARKER_STYLE.NONE
    c.plots[0].series[0].smooth = False
    c.value_axis.minimum_scale = 0
    allyrs = [f"FY{str(fy0 + i)[2:]}" for i in range(nc + N)]
    b = D.chart(s, XL_CHART_TYPE.AREA, allyrs, [("Loan outstanding (Tk m)", [round(v / 1e6, 1) for v in S["bal_close"]])],
                8.0, 1.8, 4.8, 4.7, legend=False, fmt="#,##0")
    b.has_title = True
    b.chart_title.text_frame.text = "Loan outstanding, year-end (Tk m)"
    b.chart_title.text_frame.paragraphs[0].runs[0].font.size = Pt(12)
    # 14 sensitivity
    s = D.new_slide("What moves the value", km("risks"))
    tor = list(reversed(meta["sensitivity"]["tornado"]))
    c = D.chart(s, XL_CHART_TYPE.BAR_CLUSTERED, [DRIVER[t["driver"]] for t in tor],
                [("Driver +10%", [round((t["npv_high"] - B["npv"]) / 1e6, 1) for t in tor]),
                 ("Driver -10%", [round((t["npv_low"] - B["npv"]) / 1e6, 1) for t in tor])],
                0.6, 1.8, 7.4, 4.7, legend=True, fmt="+#,##0;-#,##0")
    c.plots[0].series[1].format.fill.solid()
    c.plots[0].series[1].format.fill.fore_color.rgb = ORANGE   # -10% orange, +10% blue: as in the Word chart
    c.plots[0].overlap = 100
    c.plots[0].gap_width = 60
    c.has_title = True
    c.chart_title.text_frame.text = f"Change in NPV from Base (Tk {B['npv'] / 1e6:,.0f} m), Tk million"
    c.chart_title.text_frame.paragraphs[0].runs[0].font.size = Pt(12)
    be = meta["sensitivity"]["breakeven"]
    tiles = [(nv.fmt_value(be.get("price_dscr1"), "drop"), "price fall that takes the minimum DSCR to 1.00x"),
             (nv.fmt_value(be.get("volume_dscr1"), "drop"), "volume fall that takes the minimum DSCR to 1.00x"),
             (nv.fmt_value(be.get("capex_npv0"), "rise"), "capital cost overrun that takes NPV to nil")]
    for i, (v, lab) in enumerate(tiles):
        D.stat(s, 8.3, 1.85 + i * 1.6, 4.4, 1.4, v, lab, vsize=24)
    # 15 risks
    if nar.get("risks"):
        s = D.new_slide("Risks and mitigants", "Rated by the management and the firm; the ratings follow the sensitivities")
        rk = nar["risks"][:6]
        hdr = s.shapes
        D.table(s, 0.6, 1.8, 12.1, [["Risk", "Rating", "Assessment", "Mitigant"]] +
                [[r["risk"], "", T(r.get("assessment", "")), T(r.get("mitigant", ""))] for r in rk], [2.8, 1.3, 4.0, 4.0],
                size=11, row_h=0.72, left_cols=(0, 1, 2, 3))
        for i, r in enumerate(rk):
            rt = (r.get("rating") or "").capitalize()
            fg, bg = {"High": (RED, RED_BG), "Medium": (RGBColor(0x8A, 0x5A, 0x00), AMBER_BG)}.get(rt, (GREEN, GREEN_BG))
            badge(s, 3.48, 1.8 + 0.72 * (i + 1) + 0.2, rt.upper(), fg, bg, w=1.1)
        _ = hdr
    # 16 the ask
    s = D.new_slide("Recommendation and the ask", km("ask"), dark=True)
    asks = nar.get("asks") or {}
    for i, (a, t) in enumerate(list(asks.items())[:3]):
        x = 0.6 + i * 4.1
        D.rect(s, x, 2.0, 3.9, 4.2, D.DARK_PANEL)
        D.tb(s, x + 0.25, 2.15, 3.4, 0.5, nv.frames()["audiences"][a]["label"], 16, True, D.WHITE, D.HEAD)
        D.tb(s, x + 0.25, 2.75, 3.4, 3.3, T(t), 13, color=D.DARK_TEXT)
    D.stamp_note(s, st, dark=True)
    # 17 sources
    s = D.new_slide("Sources and basis of preparation", "Market figures are numbered to their source; every financial figure "
                    "comes from the verified appraisal model")
    D.bullets(s, 0.6, 1.8, 12.1, 3.9, [f"[{i}] {x['publisher']}: {x['title']}" + (f" ({x['date']})" if x.get("date") else "")
                                       + f" - {x['quality']}" for i, x in enumerate(nar.get("sources") or [], start=1)][:12],
              size=10, space=3)
    D.tb(s, 0.6, 5.8, 12.1, 0.8, prof["disclaimers"]["fofi_projection"], 9, color=D.MUTED, italic=True)
    D.stamp_note(s, st)
    for sl in D.prs.slides:   # legends at the bottom, chart text in ink
        for sh in sl.shapes:
            if sh.has_chart and sh.chart.has_legend:
                sh.chart.legend.position = XL_LEGEND_POSITION.BOTTOM
    return D.save(path)


# ====================================================================== PDF
def export_pdfs(paths):
    """Word and PowerPoint export (desktop Office). Word fields (contents, page numbers) are updated and the updated
    .docx is written back. Returns {source path: pdf path}; empty if Office is not available."""
    try:
        import win32com.client as win32
    except ImportError:
        print("[Reporting] pywin32 not available: no PDFs (open each file and export to PDF).")
        return {}
    out = {}
    tmp = tempfile.mkdtemp(prefix="bizcase_pdf_")
    docs = [p for p in paths if p.endswith(".docx")]
    decks = [p for p in paths if p.endswith(".pptx")]
    if docs:
        wd = win32.DispatchEx("Word.Application")
        wd.Visible, wd.DisplayAlerts = False, 0
        try:
            for p in docs:
                w = os.path.join(tmp, os.path.basename(p))
                shutil.copy(p, w)
                d = wd.Documents.Open(os.path.normpath(w))
                for t in d.TablesOfContents:
                    t.Update()
                d.Fields.Update()
                d.Save()
                pdf = w[:-5] + ".pdf"
                d.SaveAs2(os.path.normpath(pdf), FileFormat=17)
                d.Close(False)
                shutil.copy(w, p)
                out[p] = shutil.copy(pdf, p[:-5] + ".pdf")
        finally:
            wd.Quit()
    if decks:
        pp = win32.DispatchEx("PowerPoint.Application")
        try:
            for p in decks:
                w = os.path.join(tmp, os.path.basename(p))
                shutil.copy(p, w)
                pr = pp.Presentations.Open(os.path.normpath(w), WithWindow=False)
                pdf = w[:-5] + ".pdf"
                pr.SaveAs(os.path.normpath(pdf), 32)
                pr.Close()
                out[p] = shutil.copy(pdf, p[:-5] + ".pdf")
        finally:
            pp.Quit()
    shutil.rmtree(tmp, ignore_errors=True)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--draft", action="store_true")
    ap.add_argument("--as-of")
    ap.add_argument("--no-pdf", action="store_true")
    a = ap.parse_args(argv)
    paths, res = build(a.root, a.draft, a.as_of, pdf=not a.no_pdf)
    print(f"[Reporting] Business case ({res['status']}):")
    for k, p in paths.items():
        print(f"  {k}: {p}")
    for k, v in res["pdf"].items():
        print(f"  pdf: {v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
