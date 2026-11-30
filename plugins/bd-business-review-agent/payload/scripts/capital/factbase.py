"""Capital-raising suite: the fact base. Every number a capital-raising document prints comes through here.

Sources (all optional except the model):
  * the verified capex appraisal (_handoff/capex_appraisal.json + capex_appraisal_results.json = PASS): project
    finance documents (bank loan, bond);
  * the business-case narrative (_work/business_case_narrative.json, checked by scripts/bizcase/narrative.py);
  * the deal facts (scripts/capital/deal_facts.py);
  * the Bangladesh Bank rule checks (scripts/report/bank_project_proposal.run_checks), the financing-options and
    fund-raising route hand-offs.

FactBase.fig() formats a number and records it in the figure register (key, printed text, value, source); the QA step
(scripts/capital/qa.py) then checks that every number in a finished document is in the register, the narrative or the
deal facts. A document cannot print a number the register does not know.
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

import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
ROOT = os.path.dirname(SCRIPTS)
for p in (os.path.join(SCRIPTS, "bizcase"), os.path.join(SCRIPTS, "report")):
    if p not in sys.path:
        sys.path.insert(0, p)
import narrative as nar_mod  # noqa: E402

STANDARDS = re.compile(r"\b(?:ISO|IATF|ISAE|ISA|IFRS|IAS|ISRS|OHSAS|BSTI|EN|IEC)\s?[\d:.\-]+(?:\s?\(?:Revised\))?")
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def norm_num(s):
    """'1,234.50' -> '1234.5'; '07' -> '7'."""
    s = s.replace(",", "")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s.lstrip("0") or "0"


def numbers_in(text):
    return {norm_num(m.group(0)) for m in NUMBER.finditer(str(text or ""))}


class FactBase:
    def __init__(self, root, facts=None):
        self.root = root
        self.facts = facts
        self.register = []
        self._seen = {}
        self.extra_allowed = set()
        hp = os.path.join(root, "_handoff", "capex_appraisal.json")
        self.meta = json.load(open(hp, encoding="utf-8")) if os.path.exists(hp) else None
        rp = os.path.join(root, "_handoff", "capex_appraisal_results.json")
        self.verified = bool(self.meta) and os.path.exists(rp) and \
            json.load(open(rp, encoding="utf-8")).get("result") == "PASS"
        self.tv = nar_mod.token_values(self.meta) if self.meta else {}
        np_ = os.path.join(root, "_work", "business_case_narrative.json")
        self.nar = json.load(open(np_, encoding="utf-8")) if os.path.exists(np_) else None
        fo = os.path.join(root, "_handoff", "financing_options.json")
        self.fin = json.load(open(fo, encoding="utf-8")) if os.path.exists(fo) else None
        self.kind = "capex" if self.meta else None
        self.co = None
        if not self.meta and os.path.exists(os.path.join(root, "_handoff", "model5y.json")):
            self._load_company(root)
        ep = os.path.join(root, "_work", "capital_equity_narrative.json")
        self.equity_nar = json.load(open(ep, encoding="utf-8")) if os.path.exists(ep) else None

    # ------------------------------------------------------------------ company model (5-year integrated model)
    def _load_company(self, root):
        """Verified 5-year model: results read back from Excel by verify_model.py, refused if stale."""
        sys.path.insert(0, os.path.join(SCRIPTS, "model5y"))
        import model5y_report
        meta, res, spec, v = model5y_report.load(root)
        self.kind = "model5y"
        self.co = {"meta": meta, "res": res, "inputs": v, "company": v["company"]}
        self.verified = not any(res[s_].get("errors") for s_ in res)
        fy0 = int(v["company"]["first_fy"])
        self.co_years = [f"FY{fy0 + i}" for i in range(5)]
        self.co_open = f"FY{fy0 - 1}"
        self.tv = self.company_tokens()

    def line(self, name, scen="Base"):
        return list(self.co["res"][scen]["lines"][name])

    def co_scalar(self, name, scen="Base"):
        return self.co["res"][scen]["scalars"].get(name)

    def company_tokens(self):
        L = lambda n, s="Base": self.line(n, s)  # noqa: E731
        S = lambda n: self.co_scalar(n)  # noqa: E731
        rev, ebitda, ni, eq, debt = L("is_revenue"), L("ebitda"), L("net_income"), L("bs_equity"), L("debt_total")
        y = self.co_years
        raw = {
            "rev_fy1": (rev[1], "tkm"), "rev_fy5": (rev[5], "tkm"),
            "rev_cagr": ((rev[5] / rev[1]) ** 0.25 - 1, "pct1"),
            "ebitda_fy1": (ebitda[1], "tkm"), "ebitda_fy5": (ebitda[5], "tkm"),
            "ebitda_m_fy1": (ebitda[1] / rev[1], "pct1"), "ebitda_m_fy5": (ebitda[5] / rev[5], "pct1"),
            "ni_fy1": (ni[1], "tkm"), "ni_fy5": (ni[5], "tkm"),
            "ni_m_fy5": (ni[5] / rev[5], "pct1"),
            "roe_fy5": (ni[5] / ((eq[4] + eq[5]) / 2), "pct1"),
            "equity_open": (eq[0], "tkm"), "equity_fy5": (eq[5], "tkm"),
            "debt_open": (debt[0], "tkm"), "debt_fy1": (debt[1], "tkm"), "debt_fy5": (debt[5], "tkm"),
            "capex_total": (sum(x or 0 for x in L("capex_all")[1:]), "tkm"),
            "cfo_total": (sum(x or 0 for x in L("cfo")[1:]), "tkm"),
            "fcf_total": (sum(x or 0 for x in L("fcf")[1:]), "tkm"),
            "dscr_min": (min(x for x in L("rt_dscr")[1:] if x is not None), "x"),
            "lev_max": (max(x for x in L("rt_lev")[1:] if x is not None), "x"),
            "down_ni_fy5": (L("net_income", "Downside")[5], "tkm"),
            "down_dscr_min": (min(x for x in L("rt_dscr", "Downside")[1:] if x is not None), "x"),
            "up_ni_fy5": (L("net_income", "Upside")[5], "tkm"),
            "eq_low": (S("eq_low"), "tkm"), "eq_mid": (S("eq_mid"), "tkm"), "eq_high": (S("eq_high"), "tkm"),
            "eq_dcf": (S("eq_dcf"), "tkm"), "eq_ccf": (S("eq_ccf"), "tkm"), "eq_mkt": (S("eq_mkt"), "tkm"),
            "ev_dcf": (S("ev_dcf"), "tkm"), "net_debt": (S("net_debt"), "tkm"),
            "wacc": (S("wacc"), "pct1"), "ke": (S("ke"), "pct1"), "growth_tv": (S("g"), "pct1"),
            "tv_share": (S("tv_share"), "pct0"), "mk_median": (S("mk_median"), "x"), "mk_mult": (S("mk_mult"), "x"),
            "mk_n": (S("mk_n"), "int"), "first_year": (y[0], "str"), "last_year": (y[-1], "str"),
        }
        return {k: (v, self._fmt(v, f) if f != "str" else v) for k, (v, f) in raw.items()}

    def line_row(self, name, scen="Base", fmt="m", label=None, open_col=False):
        vals = self.line(name, scen)
        idx = range(0 if open_col else 1, 6)
        yrs = [self.co_open] + self.co_years
        return [self.fig(f"{scen}.{name}[{i}]", vals[i], fmt, f"verified 5-year model: {scen} {label or name}, {yrs[i]}")
                if vals[i] is not None else "-" for i in idx]

    def check_narrative(self, nar):
        """Generic narrative check: unknown tokens, and numbers neither a token nor cited [S#] in the same sentence."""
        out = []
        ids = {s_["id"] for s_ in nar.get("sources") or []}
        texts = []
        for sid, sec in (nar.get("sections") or {}).items():
            for k in ("key_message",):
                if sec.get(k):
                    texts.append((f"{sid}.{k}", sec[k]))
            for i, t in enumerate((sec.get("paragraphs") or []) + (sec.get("bullets") or [])):
                texts.append((f"{sid}.{i + 1}", t))
        for key in ("headline",):
            if nar.get(key):
                texts.append((key, nar[key]))
        for i, r in enumerate(nar.get("risks") or []):
            for f in ("risk", "assessment", "mitigant"):
                texts.append((f"risks[{i + 1}].{f}", r.get(f, "")))
        for where, t in texts:
            for tok in nar_mod.TOKEN.findall(t):
                if tok not in self.tv:
                    out.append(("FAIL", where, f"unknown token {{{{{tok}}}}}"))
            for c in nar_mod.CITE_IDS.findall(" ".join(m.group(0) for m in nar_mod.CITE.finditer(t))):
                if c not in ids:
                    out.append(("FAIL", where, f"citation {c} is not in the sources list"))
            for sent in nar_mod.sentences(nar_mod.TOKEN.sub("", t)):
                clean = STANDARDS.sub(" ", nar_mod.YEARish.sub(" ", sent))
                if nar_mod.NUM.search(clean) and not nar_mod.CITE.search(sent):
                    out.append(("FAIL", where, f"figure without a model token or citation: \"{sent.strip()[:90]}\""))
        return out or [("PASS", "Equity narrative", "every figure is a model token or cited")]

    # ------------------------------------------------------------------ formatting
    @staticmethod
    def tk(v):
        return f"Tk {v:,.0f}" if v is not None else "n/a"

    @staticmethod
    def tkm(v, d=1):
        if v is None:
            return "n/a"
        return f"{'-' if v < 0 else ''}Tk {abs(v) / 1e6:,.{d}f} million"

    @staticmethod
    def pct(v, d=1):
        return f"{v * 100:.{d}f}%" if v is not None else "n/a"

    @staticmethod
    def x(v):
        return f"{v:.2f}x" if v is not None else "n/a"

    def _fmt(self, v, fmt):
        if fmt == "tk":
            return self.tk(v)
        if fmt == "tkm":
            return self.tkm(v)
        if fmt == "m":           # plain millions, for tables headed 'Tk million'
            return f"{round(v / 1e6, 1) + 0.0:,.1f}" if v is not None else "n/a"
        if fmt == "short":       # tiles and slides: 'Tk 506.8m'
            return f"Tk {v / 1e6:,.1f}m" if v is not None else "n/a"
        if fmt.startswith("pct"):
            return self.pct(v, int(fmt[3:] or 1))
        if fmt == "x":
            return self.x(v)
        if fmt == "years":
            return f"{v:.1f} years"
        if fmt == "int":
            return f"{v:,.0f}"
        return str(v)

    # ------------------------------------------------------------------ figures
    def fig(self, key, value, fmt="tkm", source="verified model"):
        """Format a number and record it (once per key)."""
        text = self._fmt(value, fmt)
        if key not in self._seen:
            self._seen[key] = text
            self.register.append({"key": key, "text": text, "value": value, "source": source})
        return text

    def tok(self, name):
        """A named token of the verified appraisal (config/business-case-frames.json)."""
        v, text = self.tv[name]
        if name not in self._seen:
            self._seen[name] = text
            src = "verified 5-year model: " if self.kind == "model5y" else "verified appraisal: "
            self.register.append({"key": name, "text": text, "value": v, "source": src + name})
        return text

    def short(self, name, key=None):
        """A verified token value in the short tile format ('Tk 506.8m')."""
        src = "verified 5-year model: " if self.kind == "model5y" else "verified appraisal: "
        return self.fig((key or name) + ".short", self.raw(name), "short", src + name)

    def raw(self, name):
        return self.tv[name][0]

    def metric(self, name, scen="Base"):
        return self.meta["metrics"][scen].get(name)

    def series(self, name, scen="Base"):
        return list(self.meta["series"][scen][name])

    @property
    def years(self):
        return [f"FY{self.meta['first_fy'] + i}" for i in range(self.meta["N"] + self.meta["nc"])]

    def series_row(self, key, name, scen="Base", fmt="m", source=None, idx=None):
        """A table row of a model series; each cell is registered."""
        vals = self.series(name, scen)
        idx = idx if idx is not None else range(len(vals))
        return [self.fig(f"{scen}.{name}[{i}]", vals[i], fmt, source or f"verified appraisal: {scen} {name}, {self.years[i]}")
                for i in idx]

    # ------------------------------------------------------------------ text from the narrative
    def nar_text(self, text):
        """Fill {{tokens}} and drop [S#] citations; the narrative checker has already tied every number."""
        if not text:
            return ""
        out = nar_mod.strip_cites(nar_mod.fill(text, self.tv))
        # the narrative's own section numbers do not match this document's
        out = re.sub(r"\s*\((?:see )?sections?\s\d+\)", "", out)
        out = re.sub(r"\b(?:in |see )?sections?\s\d+\b", "elsewhere in this document", out)
        out = re.sub(r"\s+([.,;:])", r"\1", re.sub(r"\s{2,}", " ", out)).strip()
        self.extra_allowed |= numbers_in(out)
        return out

    def section(self, sid):
        return ((self.nar or {}).get("sections") or {}).get(sid) or {}

    def allow_text(self, text):
        """Mark client-supplied text (deal facts) as an allowed source of numbers; returns it unchanged."""
        self.extra_allowed |= numbers_in(text)
        return text

    def allowed_numbers(self):
        s = set(self.extra_allowed)
        for r in self.register:
            s |= numbers_in(r["text"])
        if self.facts:
            for sheet in self.facts.d["kv"].values():
                for e in sheet.values():
                    s |= numbers_in(e["value"])
            for rows in self.facts.d["tables"].values():
                for r in rows:
                    for v in r.values():
                        s |= numbers_in(v)
        return s

    def save_register(self, path):
        json.dump(self.register, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
        return path
