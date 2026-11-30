"""Reporting module (5): report language -- English or Bangla memos and decks.

    L = Lang("bn")                      # or Lang.for_client(profile) / Lang("en")
    L.tr("Revenue {v} in {y}", v=L.money(x), y=L.fy(2028))
    L.money(1_250_000)   -> '১২,৫০,০০০'   (Bangla digits, lakh grouping)   | en: '1,250,000'
    L.big(1_063_251_200) -> '১০৬.৩ কোটি'  (crore)                            | en: '1,063.3M'
    L.pct(0.153) -> '১৫.৩%'; L.x(1.2) -> '১.২০x'; L.fy(2028) -> '২০২৭-২৮'  | en: 'FY2028'

Translations live in config/report-language/<lang>.json: {"strings": {English template: translated template}}.
A template not in the catalog is used in English and recorded in L.missing, which the report prints and writes to
the manifest -- nothing is silently left untranslated. Placeholders ({v}) are filled after translation, so numbers
keep the chosen numeral style.

Settings (client profile, else firm profile "report"): report_language "en" | "bn"; report_numerals "latin" |
"bangla"; report_grouping "international" | "lakh". Bangla defaults: Bangla digits and lakh / crore.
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

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CATALOG_DIR = os.path.join(ROOT, "config", "report-language")
BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
DASH = "–"


def lakh_group(intpart):
    """'106325120' -> '10,63,25,120' (South Asian grouping: last 3 digits, then pairs)."""
    s = str(intpart)
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return ",".join(parts + [tail])


class Lang:
    def __init__(self, code="en", numerals=None, grouping=None, catalog_dir=CATALOG_DIR):
        self.code = (code or "en").lower()
        self.bn = self.code == "bn"
        self.numerals = (numerals or ("bangla" if self.bn else "latin")).lower()
        self.grouping = (grouping or ("lakh" if self.bn else "international")).lower()
        self.strings, self.meta = {}, {}
        if self.code != "en":
            path = os.path.join(catalog_dir, f"{self.code}.json")
            if not os.path.exists(path):
                raise SystemExit(f"[Reporting] FAIL: no translation catalog {path}")
            cat = json.load(open(path, encoding="utf-8"))
            self.strings, self.meta = cat.get("strings", {}), cat.get("_meta", {})
        self.missing = []

    @classmethod
    def for_settings(cls, *dicts, override=None):
        """First non-empty report_language / report_numerals / report_grouping across the given dicts (client
        profile, firm profile 'report' block ...); `override` (e.g. a --lang argument) wins for the language."""
        def pick(k):
            for d in dicts:
                if d and d.get(k):
                    return d[k]
            return None
        return cls(override or pick("report_language") or "en", pick("report_numerals"), pick("report_grouping"))

    @classmethod
    def for_engagement(cls, root, firm_prof, override=None):
        """Language for an engagement: --lang override, else <client>/Client-Profile.json (two folders above the
        engagement root), else the firm profile's 'report' block, else English."""
        client = {}
        p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(root))), "Client-Profile.json")
        if os.path.exists(p):
            try:
                client = json.load(open(p, encoding="utf-8"))
            except ValueError:
                client = {}
        return cls.for_settings(client, (firm_prof or {}).get("report"), override=override)

    def disclaimer(self, prof, key):
        """(text, english_original_or_None). A Bangla disclaimer is used alone only when the firm has approved its
        Bangla wording (firm profile disclaimers_bn_approved_by); until then the approved English text follows it."""
        en = prof["disclaimers"][key]
        if not self.bn:
            return en, None
        bn = (prof.get("disclaimers_bn") or {}).get(key)
        if not bn:
            if f"disclaimer:{key}" not in self.missing:
                self.missing.append(f"disclaimer:{key}")
            return en, None
        return (bn, None) if prof.get("disclaimers_bn_approved_by") else (bn, en)

    # ---------------------------------------------------------------- text
    def tr(self, template, **kw):
        if not isinstance(template, str) or not re.search(r"[A-Za-z]", template):
            return template if not kw else template.format(**kw)   # empty, numbers, codes without words
        if self.code != "en":
            t = self.strings.get(template)
            if t is None:
                if template not in self.missing:
                    self.missing.append(template)
                t = template
        else:
            t = template
        return t.format(**kw) if kw else t

    def digits(self, s):
        return str(s).translate(BN_DIGITS) if self.numerals == "bangla" else str(s)

    # ---------------------------------------------------------------- numbers
    def _num(self, v, dec=0):
        s = f"{abs(v):.{dec}f}"
        ip, _, fp = s.partition(".")
        ip = lakh_group(ip) if self.grouping == "lakh" else f"{int(ip):,}"
        return ip + ("." + fp if fp else "")

    def money(self, v, dec=0):
        """Full amount; negatives in brackets."""
        if v is None:
            return DASH
        s = self._num(v, dec)
        return self.digits(f"({s})" if v < 0 else s)

    def big(self, v):
        """Large amount, abbreviated: crore (1 crore = 10 million) in lakh mode, else millions."""
        if v is None:
            return DASH
        if self.grouping == "lakh":
            s = f"{self._num(v / 1e7, 1)} {'কোটি' if self.bn else 'crore'}"
            return self.digits(f"({s})" if v < 0 else s)
        s = f"{abs(v) / 1e6:,.1f}"
        return self.digits(f"({s})M" if v < 0 else f"{s}M")

    def big_unit(self):
        """Unit wording for chart axes / headers that use big()."""
        return ("কোটি" if self.bn else "crore") if self.grouping == "lakh" else "M"

    def pct(self, v, dec=1):
        return DASH if v is None else self.digits(f"{v * 100:.{dec}f}%")

    def x(self, v):
        return DASH if v is None else self.digits(f"{v:.2f}x")

    def count(self, v):
        return DASH if v is None else self.money(v)

    def fy(self, fy):
        """Income year ending 30 June `fy`: 'FY2028' in English, '২০২৭-২৮' in Bangla."""
        fy = int(re.sub(r"\D", "", str(fy))[:4])
        return self.digits(f"{fy - 1}-{str(fy)[2:]}") if self.bn else f"FY{fy}"

    def date(self, d):
        months_bn = ["জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন", "জুলাই", "আগস্ট", "সেপ্টেম্বর",
                     "অক্টোবর", "নভেম্বর", "ডিসেম্বর"]
        if self.bn:
            return self.digits(f"{d.day} {months_bn[d.month - 1]} {d.year}")
        return f"{d.day} {d:%b %Y}"

    def report(self):
        """Summary for the console and the manifest."""
        return {"language": self.code, "numerals": self.numerals, "grouping": self.grouping,
                "untranslated": list(self.missing), "catalog_status": self.meta.get("status")}
