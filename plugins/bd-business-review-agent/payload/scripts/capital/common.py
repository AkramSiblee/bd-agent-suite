"""Capital-raising suite: shared plumbing for the document families (private equity, bond, public issue).

Context: deal facts + fact base + route screen + firm profile + stamp + output folder. finish(): QA every Word document,
export PDFs, write the QA workbooks, the figure register and the hand-off, and append the manifest.
Company charts (5-year model) for the equity families are here too.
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

import datetime as dt
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
ROOT = os.path.dirname(SCRIPTS)
for p in (HERE, SCRIPTS, os.path.join(SCRIPTS, "report"), os.path.join(SCRIPTS, "bizcase"), os.path.join(SCRIPTS, "model5y"),
          os.path.join(SCRIPTS, "fundraise")):
    if p not in sys.path:
        sys.path.insert(0, p)
import brlib  # noqa: E402
import qa  # noqa: E402
from deal_facts import Facts, read, route_profile  # noqa: E402
from design import config  # noqa: E402
from factbase import FactBase  # noqa: E402
from stamp import firm_profile, reporting_stamp  # noqa: E402


def num(v):
    try:
        return float(str(v).replace(",", ""))
    except (TypeError, ValueError):
        return None


def money(fb, v):
    n = num(v)
    return fb.allow_text(f"{n:,.0f}") if n is not None else "-"


def pctv(fb, v, d=0):
    n = num(v)
    return fb.allow_text(f"{n * 100:.{d}f}%") if n is not None else "-"


def split_lead(t):
    """'Title: text' -> (Title, Text) with the text capitalised."""
    if ": " in t:
        a, b = t.split(": ", 1)
        return a, b[:1].upper() + b[1:]
    return "Highlight", t


def kicker(t, limit=150):
    t = (t or "").strip()
    if len(t) <= limit:
        return t
    return t[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "..."


def clean_rule(t, limit=230):
    """A rule text from the fund-raising knowledge base, made fit for an investor document."""
    t = re.sub(r"\s*\((?:CORRECTED|UPDATED|NEW|PENDING)[^)]*\)", "", t)
    t = re.sub(r"\s*(?:Firm confirms|Confirm with [A-Z][A-Za-z ]+)\.?", "", t)
    t = re.sub(r"\s{2,}", " ", t).strip()
    if len(t) > limit:
        i = t[:limit].rfind(". ")
        t = t[:i + 1] if i > 80 else t[:limit].rsplit(" ", 1)[0].rstrip(",;:(") + "..."
    return t


class Context:
    def __init__(self, root, facts_path, as_of, family, source_module, need="any"):
        self.root, self.family = root, family
        self.F = Facts(read(facts_path))
        self.facts_path = facts_path
        self.fb = fb = FactBase(root, self.F)
        if not fb.kind:
            raise SystemExit("[Capital] no verified model in this engagement (capex appraisal or 5-year model)")
        if need != "any" and fb.kind != need:
            raise SystemExit(f"[Capital] this family needs the {need} model; the engagement has {fb.kind}")
        if not fb.verified:
            raise SystemExit("[Capital] the model has not passed its Excel verification: no figure is used before it passes")
        self.as_of = dt.date.fromisoformat(as_of) if as_of else dt.date.today()
        self.prof = firm_profile()
        self.cfg = config()
        self.fam = self.cfg["families"][family]
        if fb.kind == "capex":
            self.eng, self.ccy = fb.meta["engagement"], fb.meta["currency"]
            default_name = fb.meta.get("client_name") or fb.meta["client"]
        else:
            c = fb.co["company"]
            self.eng, self.ccy, default_name = c["engagement_id"], c["currency"], c["client_name"]
        F = self.F
        self.company = (F.raw("Company", "legal_name") or {}).get("value") or default_name
        self.short = (F.raw("Company", "short_name") or {}).get("value") or self.company
        self.st = reporting_stamp(source_module, self.eng, self.as_of.isoformat(), [f"Capital raising: {self.fam['name']}"])
        self.out_dir = os.path.join(root, "7_Capital")
        os.makedirs(self.out_dir, exist_ok=True)
        self.chart_dir = os.path.join(root, "_work", "charts")
        os.makedirs(self.chart_dir, exist_ok=True)
        # route screen on the client's profile
        import routes
        self.profile = route_profile(F.d)
        self.routes = {r["route"]: r for r in routes.evaluate(self.profile, routes.load_rules())}
        self.route_status = {k: v["status"] for k, v in self.routes.items()}
        for k in self.fam["route_ids"]:
            if k in self.routes:
                fb.allow_text(json.dumps(self.routes[k]["conditions"], ensure_ascii=False))

    def path(self, stem, ext="docx"):
        return os.path.join(self.out_dir, f"{self.eng}_{stem}_{self.ccy}.{ext}")

    def finish(self, docs, decks=(), narrative="business_case", forbid_for=None, route_note=None, pdf=True, extra=None):
        """docs: [(name, path, CapitalDoc)]; decks: [path]. Returns the hand-off dict."""
        results = {}
        for name, path, D in docs:
            forbid = (forbid_for or {}).get(name, ())
            checks = qa.run(path, D, self.fb, self.F, family_routes=self.fam["route_ids"], route_status=self.route_status,
                            narrative=narrative, forbid=forbid, route_note=route_note)
            res, f, r = qa.summary(checks)
            results[name] = {"document": os.path.basename(path), "result": res, "fail": f, "review": r, "checks": checks}
            qa.write_xlsx(os.path.join(self.out_dir, f"{self.eng}_QA_{name}.xlsx"), f"QA: {os.path.basename(path)}", checks)
        self.fb.save_register(os.path.join(self.root, "_work", f"capital_{self.family}_figures.json"))
        paths = [p for _, p, _ in docs] + list(decks)
        pdfs = {}
        if pdf:
            from build_business_case import export_pdfs
            pdfs = export_pdfs(paths)
        out = {"module": "Reporting", "family": self.family, "engagement": self.eng, "as_of": self.as_of.isoformat(),
               "outputs": [os.path.basename(p) for p in paths], "pdf": [os.path.basename(p) for p in pdfs.values()],
               "qa": results, "figures": len(self.fb.register),
               "routes": {k: self.route_status.get(k) for k in self.fam["route_ids"]}}
        out.update(extra or {})
        json.dump(out, open(os.path.join(self.root, "_handoff", f"capital_{self.family}.json"), "w", encoding="utf-8"),
                  indent=1, default=str)
        brlib.append_manifest(self.root, {"module": "Reporting", "version": "1.0", "step": f"capital_{self.family}",
                                          "inputs": [os.path.basename(self.facts_path)],
                                          "outputs": [os.path.relpath(p, self.root) for p in paths + list(pdfs.values())],
                                          "result": "PASS" if all(v["fail"] == 0 for v in results.values()) else "FAIL",
                                          "type": "⚙ Script"})
        return out


def report(out):
    for v in out["qa"].values():
        print(f"[Capital] {v['document']}: QA {v['result']} ({v['fail']} FAIL, {v['review']} REVIEW)")
        for c in v["checks"]:
            if c["result"] in ("FAIL", "REVIEW"):
                print(f"   {c['result']:6} {c['check']}: {c['detail'][:170]}")
    print(f"[Capital] outputs: {', '.join(out['outputs'])}")
    return 1 if any(v["fail"] for v in out["qa"].values()) else 0


# ====================================================================== company charts (5-year model)
def company_charts(fb, hist, out_dir):
    """hist: deal-facts Historical_Financials rows (audited). Returns {name: png}."""
    import charts as ch
    from matplotlib.ticker import FuncFormatter
    P = lambda n: os.path.join(out_dir, f"co_{n}.png")  # noqa: E731
    yrs = [y.replace("FY20", "FY") for y in fb.co_years]
    rev, ebitda, ni = fb.line("is_revenue")[1:], fb.line("ebitda")[1:], fb.line("net_income")[1:]
    out = {}
    # 1 history + projection revenue and EBITDA
    hy = [str(r.get("Year")) for r in hist if num(r.get("Revenue (Tk)"))]
    hrev = [num(r.get("Revenue (Tk)")) for r in hist if num(r.get("Revenue (Tk)"))]
    heb = [num(r.get("EBITDA (Tk)")) or 0 for r in hist if num(r.get("Revenue (Tk)"))]
    fig, ax = ch._ax(6.6, 3.0)
    labs = [y.replace("FY20", "FY") for y in hy] + yrs
    xs = range(len(labs))
    w = 0.38
    rv, eb = hrev + rev, heb + ebitda
    for i in xs:
        hist_bar = i < len(hy)
        ax.bar(i - w / 2, rv[i] / 1e6, w, color=ch.BLUE, alpha=0.55 if hist_bar else 1,
               label="Revenue" if i == len(hy) else None)
        ax.bar(i + w / 2, eb[i] / 1e6, w, color=ch.ORANGE, alpha=0.55 if hist_bar else 1,
               label="EBITDA" if i == len(hy) else None)
    if hy:
        ax.axvline(len(hy) - 0.5, color=ch.MUTED, linewidth=0.8, linestyle="--")
        ax.text(len(hy) - 0.45, max(rv) / 1e6 * 1.02, "projection", fontsize=8, color=ch.MUTED)
        ax.text(-0.4, max(rv) / 1e6 * 1.02, "audited", fontsize=8, color=ch.MUTED)
    ax.set_xticks(list(xs), labs)
    ax.yaxis.set_major_formatter(FuncFormatter(ch.tkm))
    ax.legend(loc="upper left", ncol=2, bbox_to_anchor=(0.0, 0.93))
    ax.set_title("Revenue and EBITDA (Tk million): audited history and projection")
    out["growth"] = ch._save(fig, P("growth"))
    # 2 margins
    fig, ax = ch._ax(6.6, 2.8)
    ax.plot(yrs, [e / r * 100 for e, r in zip(ebitda, rev)], color=ch.BLUE, marker="o", label="EBITDA margin")
    ax.plot(yrs, [n / r * 100 for n, r in zip(ni, rev)], color=ch.ORANGE, marker="o", label="Net margin")
    for i in (0, len(yrs) - 1):
        ax.text(i, ebitda[i] / rev[i] * 100 + 0.6, f"{ebitda[i] / rev[i]:.1%}", ha="center", fontsize=8, color=ch.INK)
        ax.text(i, ni[i] / rev[i] * 100 + 0.6, f"{ni[i] / rev[i]:.1%}", ha="center", fontsize=8, color=ch.INK)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax.legend(loc="lower right", ncol=2)
    ax.set_title("Margins (projection, Base case)")
    out["margins"] = ch._save(fig, P("margins"))
    # 3 debt and equity
    eq, debt = fb.line("bs_equity"), fb.line("debt_total")
    yy = [fb.co_open.replace("FY20", "FY")] + yrs
    fig, ax = ch._ax(6.6, 2.8)
    ax.bar([i - w / 2 for i in range(6)], [v / 1e6 for v in eq], w, color=ch.BLUE, label="Equity")
    ax.bar([i + w / 2 for i in range(6)], [v / 1e6 for v in debt], w, color=ch.ORANGE, label="Debt")
    ax.set_xticks(range(6), yy)
    ax.yaxis.set_major_formatter(FuncFormatter(ch.tkm))
    ax.legend(loc="upper left", ncol=2)
    ax.set_title("Equity and debt at year-end (Tk million)")
    out["balance"] = ch._save(fig, P("balance"))
    # 4 valuation football field
    S = fb.co_scalar
    rows = [("DCF (equity)", S("eq_dcf")), ("Capitalised cash flow", S("eq_ccf")), ("Market multiples", S("eq_mkt"))]
    fig, ax = ch._ax(6.6, 2.4)
    ax.yaxis.grid(False)
    ax.xaxis.grid(True, color=ch.GRID, linewidth=0.8)
    ax.barh(["Indicated range"], [(S("eq_high") - S("eq_low")) / 1e6], left=[S("eq_low") / 1e6], color=ch.BLUE, alpha=0.35,
            height=0.5)
    for lab, v in rows:
        ax.barh([lab], [v / 1e6], color=ch.BLUE, height=0.5)
        ax.text(v / 1e6, lab, f"  {v / 1e6:,.0f}", va="center", fontsize=8.5, color=ch.INK)
    ax.text(S("eq_high") / 1e6, "Indicated range", f"  {S('eq_low') / 1e6:,.0f} - {S('eq_high') / 1e6:,.0f}", va="center",
            fontsize=8.5, color=ch.INK)
    ax.set_xlim(0, S("eq_high") / 1e6 * 1.3)
    ax.xaxis.set_major_formatter(FuncFormatter(ch.tkm))
    ax.set_title("Equity value by method (Tk million): supporting analysis")
    out["valuation"] = ch._save(fig, P("valuation"))
    return out
