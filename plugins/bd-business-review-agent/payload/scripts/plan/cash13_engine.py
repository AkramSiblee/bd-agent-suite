"""Plan module (3) -- 13-week cash flow engine (direct method, weekly).

Reads a 13-week input workbook (tabs 00_13W_Setup ... 05_VAT_Opening, see make_cash13_template.py) and writes:
  <client>/Output/<engagement>/3_Plan/<engagement>_Cash13_Model_<CCY>.xlsx   formula-driven model
  <client>/Output/<engagement>/_handoff/cash13.json                          weekly figures, schedule, flags
  <client>/Output/<engagement>/_handoff/manifest.json                        run record (appended)

Every cash event is one row of the Schedule tab (date, week, category, description, amount, source, citation):
opening receivables and payables, collections of new sales and payments of new purchases (with VAT), scheduled
payments (payroll, rent, loan, advance income tax, capex), and VAT payments computed per return period and paid on
the VAT Act due date from config/bangladesh-tax-tables.json (from 1 Oct 2026 monthly returns within 15 days of the
month-end; quarterly only for Jul-Sep 2026; the Bangladesh weekend is Friday and Saturday). Every Schedule row is a formula on its row of the input
tabs copied into the workbook; the VAT and Weekly tabs are formulas over the Schedule (SUMIFS) plus the revolver logic,
so a reviewer can trace any weekly figure to its events and inputs. A stress case (receipts from new
sales reduced by a set %) is a switch on the Setup tab.

    python scripts/plan/cash13_engine.py --input <13W input.xlsx> [--client X] [--outputs DIR] [--as-of 2026-11-19]
Exit: 0 = checks PASS (warnings allowed); 1 = FAIL; 2 = bad input.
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
import calendar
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
sys.path.insert(0, os.path.join(ROOT, "scripts", "report"))
import brlib  # noqa: E402
import tax_tables  # noqa: E402
from stamp import stamp as module_stamp  # noqa: E402

MODULE, VERSION = "Plan", "1.0"
RECEIPTS = ["Collections - opening receivables", "Collections - new sales", "Other receipts"]
DISBURSEMENTS = ["Suppliers - opening payables", "Suppliers - new purchases", "Payroll", "Rent and occupancy",
                 "Loan principal", "Loan interest", "Advance income tax", "VAT payments",
                 "Capital expenditures", "Other operating", "Owner draws and dividends"]
STRESSED = "Collections - new sales"
YELLOW, GREY, HEAD = (PatternFill("solid", fgColor="FFF2CC"), PatternFill("solid", fgColor="EDEDED"),
                      PatternFill("solid", fgColor="1F3864"))
MONEY = '#,##0;(#,##0);"-"'


def d(v):
    if v in (None, ""):
        return None
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    return dt.date.fromisoformat(str(v)[:10])


def tag(v):
    return str(v).strip().upper() if v not in (None, "") else ""


def month_end(y, m):
    return dt.date(y, m, calendar.monthrange(y, m)[1])


def add_months_end(date, n):
    y, m = date.year, date.month + n
    while m > 12:
        y, m = y + 1, m - 12
    return month_end(y, m)


WEEKEND = (4, 5)  # Friday and Saturday in Bangladesh
OLD_CATEGORIES = {"Income tax instalments": "Advance income tax", "GST/HST remittances": "VAT payments"}


def next_business_day(date):
    while date.weekday() in WEEKEND:  # public holidays are not modelled; see register note
        date += dt.timedelta(days=1)
    return date


def read_input(path):
    wb = openpyxl.load_workbook(path, data_only=True)

    def rows(tab, required=True):
        if tab not in wb.sheetnames:
            if required:
                raise SystemExit(f"[{MODULE}] input is missing tab {tab}")
            return []
        it = wb[tab].iter_rows(values_only=True)
        hdr = [str(h).strip() if h is not None else "" for h in next(it)]
        return [dict(zip(hdr, r)) for r in it if r and any(v is not None for v in r)]

    setup = {str(r["Key"]).strip(): r["Value"] for r in rows("00_13W_Setup") if r.get("Key")}
    return (setup, rows("01_Opening_AR", False), rows("02_Opening_AP", False), rows("03_Sales_Purchases"),
            rows("04_Scheduled_Payments", False), rows("05_VAT_Opening", False) or rows("05_Sales_Tax_Opening", False))


class Cash13:
    def __init__(self, path, as_of):
        self.setup, self.ar, self.ap, self.sp, self.sched_in, self.st_open = read_input(path)
        s = self.setup
        self.as_of = as_of
        self.start = d(s["start_date"])
        if self.start.weekday() != 0:
            raise SystemExit(f"[{MODULE}] start_date {self.start} is not a Monday")
        self.N = int(s.get("weeks") or 13)
        self.end = self.start + dt.timedelta(days=7 * self.N - 1)
        self.weeks = [self.start + dt.timedelta(days=7 * i) for i in range(self.N)]
        self.regime = str(s.get("vat_regime") or "standard").strip().lower()
        self.ccy = s.get("currency", "BDT")
        self.fy_start = int(s.get("fiscal_year_start_month") or 7)
        self.problems, self.register, self.events, self.tax_entries = [], [], [], set()
        tbl = tax_tables.load()
        st = tax_tables.vat_rate(self.regime, self.start, tbl)
        self.rate = st["value"]["rate"]            # VAT charged on sales
        self.tax_type = "VAT" if self.regime in ("standard", "trade") else ("Turnover tax (VAT Act)" if self.regime == "turnover" else "VAT")
        self.tax_entries.add(st["id"])
        std = tax_tables.vat_rate("standard", self.start, tbl)
        self.purchase_rate = std["value"]["rate"]  # suppliers charge VAT at the standard rate
        self.credit = self.regime == "standard"    # input VAT is creditable only under the standard regime
        self.tax_entries.add(std["id"])
        if not self.credit:
            self.problems.append(("WARN", f"VAT regime '{self.regime}': input VAT on purchases is not creditable, so it is "
                                          "a cost (included in purchase payments) and not deducted from the return"))
        rule = tax_tables.lookup("vat_filing_rules", "BD", self.start, tbl)
        self.rule = rule["value"]
        self.tax_entries.add(rule["id"])
        self.freq = str(s.get("vat_filing") or self.rule["default_frequency"]).lower()
        if self.freq not in ("monthly", "quarterly"):
            self.problems.append(("WARN", f"VAT filing '{self.freq}' not recognised -> {self.rule['default_frequency']}"))
            self.freq = self.rule["default_frequency"]
        if self.freq == "quarterly" and not self.rule.get("quarterly_allowed", True):
            # VAT Act s.64 as substituted from 1 Oct 2026: a return for every monthly tax period
            self.problems.append(("WARN", "VAT filing 'quarterly' is no longer allowed (VAT Act s.64 from 1 Oct 2026: "
                                          "monthly returns within 15 days) -> monthly"))
            self.freq = "monthly"

    def week_of(self, date):
        if date < self.start or date > self.end:
            return None
        return (date - self.start).days // 7 + 1

    def reg(self, item, value, src, cit, conf, notes=""):
        src, conf, note = tag(src) or "PLACEHOLDER", tag(conf) or "MEDIUM", ""
        if src == "BENCHMARK" and not str(cit or "").strip():
            src, conf, note = "PLACEHOLDER", "LOW", "Downgraded from BENCHMARK: no citation given"
        if src == "PLACEHOLDER":
            conf = "LOW"
            self.problems.append(("WARN", f"{item}: PLACEHOLDER (no evidence yet)"))
        self.register.append({"item": item, "value": value, "source": src, "citation": cit or "", "confidence": conf,
                              "notes": notes or "", "engine_note": note, "module": MODULE, "type": "User input"})
        return src

    def ev(self, date, cat, desc, amount, src, cit="", stressed=False):
        w = self.week_of(date)
        if w is None:
            return
        self.events.append({"date": str(date), "week": w, "category": cat, "description": desc,
                            "amount": round(amount, 2), "source": src, "citation": cit or ""})

    # VAT return periods: "YYYY-MM" (monthly) or "FY<year it ends>-Q<n>" (quarters of the income year)
    def period_of(self, date):
        if self.freq == "monthly":
            return f"{date.year}-{date.month:02d}"
        fm = (date.month - self.fy_start) % 12
        fy = date.year + (1 if (self.fy_start > 1 and date.month >= self.fy_start) else 0)
        return f"FY{fy}-Q{fm // 3 + 1}"

    def period_end(self, key):
        if self.freq == "monthly":
            y, m = map(int, key.split("-"))
            return month_end(y, m)
        fy, q = int(key[2:6]), int(key[-1])
        start_year = fy - 1 if self.fy_start > 1 else fy
        m0 = self.fy_start + 3 * q - 1            # last month of the quarter, counted from January of start_year
        return month_end(start_year + (m0 - 1) // 12, (m0 - 1) % 12 + 1)

    def due_date(self, key):
        end = self.period_end(key)
        if self.freq == "quarterly":
            due = end + dt.timedelta(days=int(self.rule["quarterly_days_after_period_end"]))
        elif self.rule.get("monthly_days_after_period_end"):  # from 1 Oct 2026: 15 days after the month
            due = end + dt.timedelta(days=int(self.rule["monthly_days_after_period_end"]))
        else:  # monthly by choice before Oct 2026: by the last day of the following month
            due = add_months_end(end, 1)
        return next_business_day(due)

    def build(self):
        s, r = self.setup, self.rate
        tax = {}  # period -> {"collected", "itc", "opening"}

        def acc(date, k, v):
            p = self.period_of(date)
            tax.setdefault(p, {"collected": 0.0, "itc": 0.0, "opening": 0.0})
            tax[p][k] += v

        for x in self.ar:
            amt, pct = float(x["Amount"] or 0), float(x.get("Collectible %") if x.get("Collectible %") is not None else 1.0)
            when = d(x.get("Expected Receipt Date")) or d(x["Due Date"])
            src = self.reg(f"Opening AR: {x['Customer']} {x.get('Invoice') or ''}".strip(), amt, x.get("Source"),
                           x.get("Citation"), x.get("Confidence"), x.get("Notes"))
            if pct < 1:
                self.problems.append(("WARN", f"Receivable {x['Customer']} {x.get('Invoice') or ''}: only {pct:.0%} of "
                                              f"{amt:,.0f} expected to be collected ({x.get('Notes') or 'no note'})"))
            if amt * pct:
                self.ev(when, RECEIPTS[0], f"{x['Customer']} {x.get('Invoice') or ''} ({pct:.0%} collectible)".strip(),
                        amt * pct, src, x.get("Citation"))
        for x in self.ap:
            amt = float(x["Amount"] or 0)
            when = d(x.get("Planned Payment Date")) or d(x["Due Date"])
            src = self.reg(f"Opening AP: {x['Supplier']} {x.get('Bill') or ''}".strip(), amt, x.get("Source"),
                           x.get("Citation"), x.get("Confidence"), x.get("Notes"))
            self.ev(when, DISBURSEMENTS[0], f"{x['Supplier']} {x.get('Bill') or ''}".strip(), -amt, src, x.get("Citation"))
        for x in self.sp:
            wk = d(x["Week Starting"])
            inv = wk + dt.timedelta(days=2)  # mid-week invoice / purchase date
            sales, purch = float(x.get("Sales (ex tax)") or 0), float(x.get("Taxable Purchases (ex tax)") or 0)
            src = self.reg(f"Week of {wk}: sales and purchases", sales, x.get("Source"), x.get("Citation"),
                           x.get("Confidence"), x.get("Notes"))
            pr = self.purchase_rate
            if sales:
                acc(inv, "collected", sales * r)
                self.ev(inv + dt.timedelta(days=int(x.get("Receipt Lag (days)") or 0)), RECEIPTS[1],
                        f"Sales week of {wk} incl. {self.tax_type}", sales * (1 + r), src, x.get("Citation"))
            if purch:
                if self.credit:
                    acc(inv, "itc", purch * pr)
                self.ev(inv + dt.timedelta(days=int(x.get("Payment Lag (days)") or 0)), DISBURSEMENTS[1],
                        f"Purchases week of {wk} incl. VAT", -purch * (1 + pr), src, x.get("Citation"))
        for x in self.sched_in:
            cat = str(x.get("Category") or "Other operating").strip()
            cat = OLD_CATEGORIES.get(cat, cat)
            if cat not in DISBURSEMENTS + RECEIPTS:
                self.problems.append(("WARN", f"Scheduled item '{x['Item']}': category '{cat}' unknown -> Other operating"))
                cat = "Other operating"
            first, last = d(x["First Date"]), d(x.get("End Date")) or self.end
            freq, amt = str(x.get("Frequency") or "once").lower(), float(x["Amount"] or 0)
            taxable = str(x.get("Taxable (Y/N)") or "N").upper().startswith("Y")
            src = self.reg(f"Scheduled: {x['Item']}", amt, x.get("Source"), x.get("Citation"), x.get("Confidence"), x.get("Notes"))
            dates, cur = [], first
            while cur <= min(last, self.end):
                dates.append(cur)
                if freq == "once":
                    break
                if freq in ("weekly", "biweekly"):
                    cur += dt.timedelta(days=7 if freq == "weekly" else 14)
                else:
                    n = 1 if freq == "monthly" else 3
                    y, m = cur.year, cur.month + n
                    while m > 12:
                        y, m = y + 1, m - 12
                    cur = dt.date(y, m, min(first.day, calendar.monthrange(y, m)[1]))
            for dd in dates:
                gross = amt * (1 + self.purchase_rate) if taxable else amt
                if taxable and self.credit:
                    acc(dd, "itc", amt * self.purchase_rate)
                sign = 1 if cat in RECEIPTS else -1
                self.ev(dd, cat, x["Item"] + (" incl. VAT" if taxable else ""), sign * gross, src, x.get("Citation"))
        for x in self.st_open:
            key = str(x["Period"]).strip()
            tax.setdefault(key, {"collected": 0.0, "itc": 0.0, "opening": 0.0})
            tax[key]["opening"] += float(x["Net Tax Owing"] or 0)
            self.reg(f"{self.tax_type} owing at start for {key}", float(x["Net Tax Owing"] or 0), x.get("Source"),
                     x.get("Citation"), x.get("Confidence"), x.get("Notes"))
        self.tax_periods = []
        for key in sorted(tax):
            t = tax[key]
            net = t["collected"] - t["itc"] + t["opening"]
            due = self.due_date(key)
            w = self.week_of(due)
            self.tax_periods.append({"period": key, "collected": t["collected"], "itc": t["itc"], "opening": t["opening"],
                                     "net": net, "due": str(due), "week": w})
            if w and net:
                if net > 0:
                    self.ev(due, "VAT payments", f"{self.tax_type} return {key}, due {due:%d %b %Y}", -net,
                            "TAX-TABLE", f"Net VAT per the schedule; due date per the VAT Act rule ({', '.join(sorted(self.tax_entries))})")
                else:
                    self.ev(due, "Other receipts", f"{self.tax_type} credit {key} (assumed adjusted on the due date)", -net,
                            "TAX-TABLE", "Excess input VAT is normally carried forward against later returns; refund or "
                                         "adjustment timing assumed")
        self.events.sort(key=lambda e: (e["week"], e["date"], e["category"]))

    def weekly(self, stress=False):
        s = self.setup
        f = 1 + float(s.get("stress_receipts_pct") or 0) if stress else 1.0
        W = {c: [0.0] * (self.N + 1) for c in RECEIPTS + DISBURSEMENTS}
        for e in self.events:
            amt = e["amount"] * (f if e["category"] == STRESSED else 1.0)
            W[e["category"]][e["week"]] += amt if e["category"] in RECEIPTS else -amt
        lim, mn, rate = float(s["revolver_limit"]), float(s["min_cash"]), float(s.get("revolver_rate") or 0)
        out = {k: [0.0] * (self.N + 1) for k in ("receipts", "disbursements", "net", "interest", "opening", "cash_pre",
                                                  "revolver", "draw", "closing", "headroom", "flag")}
        out["closing"][0], out["revolver"][0] = float(s["opening_cash"]), float(s.get("opening_revolver") or 0)
        for w in range(1, self.N + 1):
            out["receipts"][w] = sum(W[c][w] for c in RECEIPTS)
            out["disbursements"][w] = sum(W[c][w] for c in DISBURSEMENTS)
            out["net"][w] = out["receipts"][w] - out["disbursements"][w]
            out["interest"][w] = out["revolver"][w - 1] * rate * 7 / 365
            out["opening"][w] = out["closing"][w - 1]
            out["cash_pre"][w] = out["opening"][w] + out["net"][w] - out["interest"][w]
            out["revolver"][w] = min(lim, max(0.0, out["revolver"][w - 1] + mn - out["cash_pre"][w]))
            out["draw"][w] = out["revolver"][w] - out["revolver"][w - 1]
            out["closing"][w] = out["cash_pre"][w] + out["draw"][w]
            out["headroom"][w] = lim - out["revolver"][w]
            out["flag"][w] = 1 if out["closing"][w] < mn - 0.5 else 0
        out["by_category"] = W
        return out

    # ------------------------------------------------------------------ workbook
    def write(self, path, res):
        """Formula-driven: typed numbers only on the input tabs (Setup and the five tabs copied from the input file).
        Every Schedule row is a formula on its input row (date, week, gross amount, VAT and its return period); the
        VAT tab and the Weekly tab are formulas over the Schedule."""
        from openpyxl.workbook.defined_name import DefinedName
        s, N = self.setup, self.N
        wb = openpyxl.Workbook()
        BLUE, INP = Font(color="0000CC"), PatternFill("solid", fgColor="FFF7D6")
        DATE = "yyyy-mm-dd"

        def name(nm, ref):
            wb.defined_names[nm] = DefinedName(nm, attr_text=ref)

        def inp(c, v, fmt=None):
            c.value = v
            c.font, c.fill = BLUE, INP
            if fmt:
                c.number_format = fmt
            return c

        def head(ws, labels, row=1):
            for j, h in enumerate(labels, start=1):
                c = ws.cell(row, j, h)
                c.font, c.fill = Font(bold=True, color="FFFFFF"), HEAD

        ws = wb.active
        ws.title = "Cover"
        st = module_stamp(MODULE, s["engagement_id"], self.as_of, [f"13-week cash flow {self.start:%d %b %Y} - {self.end:%d %b %Y}",
                                                                   f"Framework {s.get('framework', 'IFRS')}", "Forecast"])
        lines = [f"{s['client_name']} — 13-week cash flow ({self.ccy})", st,
                 f"Weeks start Monday {self.start:%d %b %Y}; last week ends {self.end:%d %b %Y}. Direct method: every "
                 "receipt and payment is a row of the Schedule tab, each a formula on its row of the input tabs; the "
                 "Weekly tab sums them by week and category.",
                 f"{self.tax_type} at {self.rate:.1%} ({self.regime} regime"
                 f"{'; input VAT at ' + format(self.purchase_rate, '.0%') + ' creditable' if self.credit else '; input VAT not creditable'}); "
                 f"returns filed {self.freq}; due date per the VAT Act rule on the Setup tab, moved to the next working "
                 "day if it falls on a Friday or Saturday. Public holidays are not modelled. Tax table entries: "
                 f"{', '.join(sorted(self.tax_entries))}.",
                 "Scenario switch: Setup!B2 (1 = Base, 2 = Stress: receipts from new sales changed by the stress %). "
                 "Blue on yellow = input; every other number is a formula."]
        for i, t in enumerate(lines, start=1):
            ws.cell(i, 1, t).alignment = Alignment(wrap_text=True, vertical="top")
        ws["A1"].font = Font(size=15, bold=True, color="1F3864")
        ws.column_dimensions["A"].width = 140

        # ---------------------------------------------------------------- Setup (inputs)
        su = wb.create_sheet("Setup")
        head(su, ["Setting", "Value", "Note"])
        due_days = (self.rule["quarterly_days_after_period_end"] if self.freq == "quarterly"
                    else self.rule.get("monthly_days_after_period_end"))
        rows = [("Scenario", "scenario (1 = Base, 2 = Stress)", 1, "0", ""),
                ("OpenCash", "opening_cash", float(s.get("opening_cash") or 0), MONEY, ""),
                ("OpenRev", "opening_revolver", float(s.get("opening_revolver") or 0), MONEY, ""),
                ("RevLimit", "revolver_limit", float(s.get("revolver_limit") or 0), MONEY, ""),
                ("MinCash", "min_cash", float(s.get("min_cash") or 0), MONEY, ""),
                ("RevRate", "revolver_rate", float(s.get("revolver_rate") or 0), "0.00%", ""),
                ("StressPct", "stress_receipts_pct", float(s.get("stress_receipts_pct") or 0), "0.0%", ""),
                ("StartDate", "start_date (Monday)", self.start, DATE, ""),
                ("NWeeks", "weeks", N, "0", ""),
                ("VatRate", f"{self.tax_type} rate on sales", self.rate, "0.0%", "tax table"),
                ("VatRatePurch", "VAT rate charged by suppliers", self.purchase_rate, "0.0%", "tax table (standard rate)"),
                ("VatCredit", "Input VAT creditable (1 = yes)", 1 if self.credit else 0, "0", "standard regime only"),
                ("VatFreq", "VAT returns (monthly / quarterly)", self.freq, "@", "tax table filing rule"),
                ("FYStart", "Income year starts in month", self.fy_start, "0", ""),
                ("VatDueDays", "VAT return due: days after the period end (blank = last day of the next month)",
                 due_days, "0", "VAT Act, tax table"),
                ("WeekendCode", "Weekend code for WORKDAY.INTL (7 = Friday and Saturday)", 7, "0", "Bangladesh weekend"),
                ("InvOffset", "Invoice / purchase date: days after the week start (mid-week)", 2, "0", "method"),
                ("DaysPerWeek", "Days in a week", 7, "0", "calendar"),
                ("MonthsPerQuarter", "Months in a quarter", 3, "0", "calendar"),
                ("MonthsPerYear", "Months in a year", 12, "0", "calendar"),
                ("DayCount", "Interest day count (days in a year)", 365, "0", "revolver interest convention")]
        S = {}
        for i, (nm, lab, v, fmt, note) in enumerate(rows, start=2):
            su.cell(i, 1, lab)
            inp(su.cell(i, 2), v, fmt)
            su.cell(i, 3, note).font = Font(color="6B7280", italic=True)
            name(nm, f"Setup!$B${i}")
            S[nm] = f"Setup!$B${i}"
        r = len(rows) + 2
        su.cell(r, 1, "Last day of the forecast").font = Font(bold=True)
        su.cell(r, 2, "=StartDate+NWeeks*DaysPerWeek-1").number_format = DATE
        name("EndDate", f"Setup!$B${r}")
        r += 2
        head(su, ["Frequency", "Step (days)", "Step (months)"], row=r)
        for k, (fq, dd, mm) in enumerate((("once", 0, 0), ("weekly", 7, 0), ("biweekly", 14, 0), ("monthly", 0, 1),
                                          ("quarterly", 0, 3)), start=1):
            su.cell(r + k, 1, fq)
            inp(su.cell(r + k, 2), dd, "0")
            inp(su.cell(r + k, 3), mm, "0")
        name("FreqTable", f"Setup!$A${r + 1}:$C${r + 5}")
        su.column_dimensions["A"].width, su.column_dimensions["B"].width, su.column_dimensions["C"].width = 70, 14, 30

        # ---------------------------------------------------------------- input data tabs (copied from the input file)
        def data_tab(title, rows_in):
            ws = wb.create_sheet(title)
            hdr = []
            for x in rows_in:
                for k in x:
                    if k and k not in hdr:
                        hdr.append(k)
            head(ws, hdr or ["(no rows)"])
            for i, x in enumerate(rows_in, start=2):
                for j, k in enumerate(hdr, start=1):
                    v = x.get(k)
                    if isinstance(v, dt.datetime):
                        v = v.date()
                    elif isinstance(v, str) and ("Date" in k or k == "Week Starting"):
                        try:
                            v = d(v)                      # dates typed as text in the input file
                        except ValueError:
                            pass
                    c = inp(ws.cell(i, j), v)
                    if isinstance(v, dt.date):
                        c.number_format = DATE
                    elif isinstance(v, (int, float)) and abs(v) >= 1000:
                        c.number_format = MONEY
            for j in range(1, len(hdr) + 1):
                ws.column_dimensions[get_column_letter(j)].width = 18
            col = {k: get_column_letter(j) for j, k in enumerate(hdr, start=1)}
            return ws, col

        t_ar, c_ar = data_tab("Opening AR", self.ar)
        t_ap, c_ap = data_tab("Opening AP", self.ap)
        t_sp, c_sp = data_tab("Sales and Purchases", self.sp)
        t_sc, c_sc = data_tab("Scheduled Items", self.sched_in)
        t_vo, c_vo = data_tab("VAT Opening", self.st_open)

        def ref(tab, col, key, i, default="0"):
            return f"'{tab}'!${col[key]}${i}" if key in col else default

        # ---------------------------------------------------------------- Schedule (formulas)
        sc = wb.create_sheet("Schedule")
        head(sc, ["Cash date", "Week", "Category", "Description", "Amount", "Tax date", "VAT period", "Output VAT",
                  "Input VAT credit", "Source", "Citation", "Input row"])
        rr = [1]
        sched_rows = []

        def add(date_f, cat, desc_f, amt_f, src, cit, tax_f='""', out_f="0", in_f="0", inrow=""):
            rr[0] += 1
            r = rr[0]
            sched_rows.append(r)
            sc.cell(r, 1, "=" + date_f).number_format = DATE
            sc.cell(r, 2, f'=IF(AND(A{r}>=StartDate,A{r}<=EndDate),INT((A{r}-StartDate)/DaysPerWeek)+1,"")')
            sc.cell(r, 3, cat)
            sc.cell(r, 4, "=" + desc_f)
            sc.cell(r, 5, "=" + amt_f).number_format = MONEY
            sc.cell(r, 6, "=" + tax_f).number_format = DATE
            sc.cell(r, 7, f'=IF(F{r}="","",IF(VatFreq="monthly",TEXT(F{r},"yyyy-mm"),"FY"&(YEAR(F{r})+IF(AND(FYStart>1,'
                          f'MONTH(F{r})>=FYStart),1,0))&"-Q"&(INT(MOD(MONTH(F{r})-FYStart,MonthsPerYear)/MonthsPerQuarter)+1)))')
            sc.cell(r, 8, "=" + out_f).number_format = MONEY
            sc.cell(r, 9, "=" + in_f).number_format = MONEY
            sc.cell(r, 10, src)
            sc.cell(r, 11, cit or "")
            sc.cell(r, 12, inrow)
            return r

        for i, x in enumerate(self.ar, start=2):
            T = lambda k, d="0": ref("Opening AR", c_ar, k, i, d)  # noqa: E731
            pct = f'IF({T("Collectible %", chr(34) * 2)}="",1,{T("Collectible %", "1")})' if "Collectible %" in c_ar else "1"
            due = T("Due Date")
            when = f'IF({T("Expected Receipt Date", chr(34) * 2)}="",{due},{T("Expected Receipt Date")})' \
                if "Expected Receipt Date" in c_ar else due
            src = tag(x.get("Source")) or "PLACEHOLDER"
            add(when, RECEIPTS[0], f'{T("Customer", chr(34) * 2)}&" "&{T("Invoice", chr(34) * 2)}&" ("&TEXT({pct},"0%")&" collectible)"',
                f"ROUND({T('Amount')}*{pct},2)", src, x.get("Citation"), inrow=f"Opening AR row {i}")
        for i, x in enumerate(self.ap, start=2):
            T = lambda k, d="0": ref("Opening AP", c_ap, k, i, d)  # noqa: E731
            due = T("Due Date")
            when = f'IF({T("Planned Payment Date", chr(34) * 2)}="",{due},{T("Planned Payment Date")})' \
                if "Planned Payment Date" in c_ap else due
            add(when, DISBURSEMENTS[0], f'{T("Supplier", chr(34) * 2)}&" "&{T("Bill", chr(34) * 2)}',
                f"-ROUND({T('Amount')},2)", tag(x.get("Source")) or "PLACEHOLDER", x.get("Citation"),
                inrow=f"Opening AP row {i}")
        for i, x in enumerate(self.sp, start=2):
            T = lambda k, d="0": ref("Sales and Purchases", c_sp, k, i, d)  # noqa: E731
            inv = f"({T('Week Starting')}+InvOffset)"
            src = tag(x.get("Source")) or "PLACEHOLDER"
            add(f"{inv}+{T('Receipt Lag (days)')}", RECEIPTS[1],
                f'"Sales week of "&TEXT({T("Week Starting")},"yyyy-mm-dd")&" incl. {self.tax_type}"',
                f"ROUND({T('Sales (ex tax)')}*(1+VatRate),2)", src, x.get("Citation"), tax_f=inv,
                out_f=f"{T('Sales (ex tax)')}*VatRate", inrow=f"Sales and Purchases row {i}")
            add(f"{inv}+{T('Payment Lag (days)')}", DISBURSEMENTS[1],
                f'"Purchases week of "&TEXT({T("Week Starting")},"yyyy-mm-dd")&" incl. VAT"',
                f"-ROUND({T('Taxable Purchases (ex tax)')}*(1+VatRatePurch),2)", src, x.get("Citation"), tax_f=inv,
                in_f=f"IF(VatCredit=1,{T('Taxable Purchases (ex tax)')}*VatRatePurch,0)", inrow=f"Sales and Purchases row {i}")
        for i, x in enumerate(self.sched_in, start=2):
            T = lambda k, d="0": ref("Scheduled Items", c_sc, k, i, d)  # noqa: E731
            cat = str(x.get("Category") or "Other operating").strip()
            cat = OLD_CATEGORIES.get(cat, cat)
            if cat not in DISBURSEMENTS + RECEIPTS:
                cat = "Other operating"
            first, last = d(x["First Date"]), d(x.get("End Date")) or self.end
            freq = str(x.get("Frequency") or "once").lower()
            n, cur = 0, first
            while cur <= min(last, self.end):                  # occurrences inside the horizon (row count only)
                n += 1
                if freq == "once":
                    break
                if freq in ("weekly", "biweekly"):
                    cur += dt.timedelta(days=7 if freq == "weekly" else 14)
                else:
                    k_ = 1 if freq == "monthly" else 3
                    y, m = cur.year, cur.month + k_
                    while m > 12:
                        y, m = y + 1, m - 12
                    cur = dt.date(y, m, min(first.day, calendar.monthrange(y, m)[1]))
            fq = f'LOWER({T("Frequency", chr(34) + "once" + chr(34))}&"")' if "Frequency" in c_sc else '"once"'
            taxable = f'UPPER(LEFT({T("Taxable (Y/N)", chr(34) + "N" + chr(34))}&"N",1))="Y"' if "Taxable (Y/N)" in c_sc else "FALSE"
            sign = "1" if cat in RECEIPTS else "-1"
            for k in range(n):
                occ = f"(COUNTIF($L$2:L{rr[0] + 1},L{rr[0] + 1})-1)"
                date_f = (f"IF(VLOOKUP({fq},FreqTable,3,FALSE)>0,EDATE({T('First Date')},{occ}*VLOOKUP({fq},FreqTable,3,FALSE)),"
                          f"{T('First Date')}+{occ}*VLOOKUP({fq},FreqTable,2,FALSE))")
                add(date_f, cat, f'{T("Item", chr(34) * 2)}&IF({taxable}," incl. VAT","")',
                    f"{sign}*ROUND(IF({taxable},{T('Amount')}*(1+VatRatePurch),{T('Amount')}),2)",
                    tag(x.get("Source")) or "PLACEHOLDER", x.get("Citation"), tax_f=f"A{rr[0] + 1}",
                    in_f=f"IF(AND({taxable},VatCredit=1),{T('Amount')}*VatRatePurch,0)", inrow=f"Scheduled Items row {i}")
        vat_first = rr[0] + 1
        # VAT returns (one Schedule row per return period, amount from the VAT tab)
        periods = [t["period"] for t in self.tax_periods]
        for k, p in enumerate(periods):
            vr = 2 + k
            add(f"VAT!$G${vr}", f'=IF(VAT!$E${vr}>0,"VAT payments","Other receipts")',
                f'IF(VAT!$E${vr}>0,"{self.tax_type} return "&VAT!$A${vr}&", due "&TEXT(VAT!$G${vr},"dd mmm yyyy"),'
                f'"{self.tax_type} credit "&VAT!$A${vr}&" (assumed adjusted on the due date)")',
                f"-ROUND(VAT!$E${vr},2)", "TAX-TABLE", "Net VAT per the VAT tab; due date per the VAT Act rule",
                inrow=f"VAT row {vr}")
        last = max(2, rr[0])
        for c, w in zip("ABCDEFGHIJKL", (12, 6, 30, 52, 14, 12, 11, 13, 13, 12, 40, 24)):
            sc.column_dimensions[c].width = w
        rng = lambda col: f"Schedule!${col}$2:${col}${last}"  # noqa: E731

        # ---------------------------------------------------------------- VAT (formulas)
        tx = wb.create_sheet("VAT")
        head(tx, [f"{self.tax_type} return period", "Output VAT", "Input VAT credit", "Owing at start", "Net tax",
                  "Period end", "Due date", "Paid in week"])
        vo_p = f"'VAT Opening'!${c_vo['Period']}$2:${c_vo['Period']}${max(2, len(self.st_open) + 1)}" if "Period" in c_vo else None
        vo_v = f"'VAT Opening'!${c_vo['Net Tax Owing']}$2:${c_vo['Net Tax Owing']}${max(2, len(self.st_open) + 1)}" \
            if "Net Tax Owing" in c_vo else None
        for k, p in enumerate(periods):
            r = 2 + k
            tx.cell(r, 1, p)
            tx.cell(r, 2, f"=SUMIFS({rng('H')},{rng('G')},$A{r})").number_format = MONEY
            tx.cell(r, 3, f"=SUMIFS({rng('I')},{rng('G')},$A{r})").number_format = MONEY
            tx.cell(r, 4, f"=SUMIFS({vo_v},{vo_p},$A{r})" if vo_p and vo_v else "=0").number_format = MONEY
            tx.cell(r, 5, f"=B{r}-C{r}+D{r}").number_format = MONEY
            tx.cell(r, 6, f'=IF(VatFreq="monthly",EOMONTH(DATE(VALUE(LEFT(A{r},4)),VALUE(MID(A{r},6,2)),1),0),'
                          f'EOMONTH(DATE(VALUE(MID(A{r},3,4))-IF(FYStart>1,1,0),FYStart+MonthsPerQuarter*VALUE(RIGHT(A{r},1))-1,1),0))'
                    ).number_format = DATE
            tx.cell(r, 7, f'=WORKDAY.INTL(IF(VatDueDays="",EOMONTH(F{r},1),F{r}+VatDueDays)-1,1,WeekendCode)').number_format = DATE
            tx.cell(r, 8, f'=IF(AND(G{r}>=StartDate,G{r}<=EndDate),INT((G{r}-StartDate)/DaysPerWeek)+1,"after horizon")')
        for c, w in zip("ABCDEFGH", (24, 14, 16, 14, 14, 12, 12, 14)):
            tx.column_dimensions[c].width = w

        # ---------------------------------------------------------------- Weekly (formulas)
        wk = wb.create_sheet("Weekly")
        wk["A1"] = f"13-week cash flow ({self.ccy}) — formulas over the Schedule tab"
        wk["A1"].font = Font(bold=True)
        wk["A2"], wk["B2"] = "Week", ""
        for w in range(1, N + 1):
            c = wk.cell(2, 2 + w, "=COLUMN()-COLUMN($B$2)")
            c.font = Font(bold=True)
            wk.cell(3, 2 + w, f"=StartDate+({get_column_letter(2 + w)}$2-1)*DaysPerWeek").number_format = "dd mmm"
        wk["A3"] = "Week starting (Monday)"
        col = lambda w: get_column_letter(2 + w)  # noqa: E731
        R = {}
        r = 5
        wk.cell(r, 1, "Receipts").font = Font(bold=True)
        r += 1
        for cat in RECEIPTS:
            R[cat] = r
            wk.cell(r, 1, cat)
            for w in range(1, N + 1):
                f = f"SUMIFS({rng('E')},{rng('B')},{col(w)}$2,{rng('C')},$A{r})"
                if cat == STRESSED:
                    f = f"{f}*IF(Scenario=2,1+StressPct,1)"
                wk.cell(r, 2 + w, "=" + f).number_format = MONEY
            r += 1
        R["receipts"] = r
        wk.cell(r, 1, "Total receipts").font = Font(bold=True)
        for w in range(1, N + 1):
            wk.cell(r, 2 + w, f"=SUM({col(w)}{R[RECEIPTS[0]]}:{col(w)}{R[RECEIPTS[-1]]})").number_format = MONEY
        r += 2
        wk.cell(r, 1, "Disbursements").font = Font(bold=True)
        r += 1
        for cat in DISBURSEMENTS:
            R[cat] = r
            wk.cell(r, 1, cat)
            for w in range(1, N + 1):
                wk.cell(r, 2 + w, f"=-SUMIFS({rng('E')},{rng('B')},{col(w)}$2,{rng('C')},$A{r})").number_format = MONEY
            r += 1
        R["disbursements"] = r
        wk.cell(r, 1, "Total disbursements").font = Font(bold=True)
        for w in range(1, N + 1):
            wk.cell(r, 2 + w, f"=SUM({col(w)}{R[DISBURSEMENTS[0]]}:{col(w)}{R[DISBURSEMENTS[-1]]})").number_format = MONEY
        r += 2
        rows = ["net", "interest", "opening", "cash_pre", "revolver", "draw", "closing", "headroom", "flag"]
        labels = {"net": "Net operating cash flow", "interest": "Revolver interest", "opening": "Opening cash",
                  "cash_pre": "Cash before revolver", "revolver": "Revolver balance (end of week)",
                  "draw": "Revolver draw / (repayment)", "closing": "Closing cash", "headroom": "Revolver headroom",
                  "flag": "FLAG: below minimum cash with revolver at limit (1 = yes)"}
        for k in rows:
            R[k] = r
            wk.cell(r, 1, labels[k]).font = Font(bold=k in ("net", "closing", "headroom"))
            r += 1
        wk.cell(R["revolver"], 2, "=OpenRev").number_format = MONEY
        wk.cell(R["closing"], 2, "=OpenCash").number_format = MONEY
        wk["B4"] = "Start"
        for w in range(1, N + 1):
            c, p = col(w), get_column_letter(1 + w)
            fs = {"net": f"={c}{R['receipts']}-{c}{R['disbursements']}",
                  "interest": f"={p}{R['revolver']}*RevRate*DaysPerWeek/DayCount",
                  "opening": f"={p}{R['closing']}",
                  "cash_pre": f"={c}{R['opening']}+{c}{R['net']}-{c}{R['interest']}",
                  "revolver": f"=MIN(RevLimit,MAX(0,{p}{R['revolver']}+MinCash-{c}{R['cash_pre']}))",
                  "draw": f"={c}{R['revolver']}-{p}{R['revolver']}",
                  "closing": f"={c}{R['cash_pre']}+{c}{R['draw']}",
                  "headroom": f"=RevLimit-{c}{R['revolver']}",
                  "flag": f"=IF({c}{R['closing']}<MinCash-0.5,1,0)"}
            for k in rows:
                wk.cell(R[k], 2 + w, fs[k]).number_format = MONEY if k != "flag" else "0"
        wk.column_dimensions["A"].width = 46
        for w in range(1, N + 2):
            wk.column_dimensions[get_column_letter(1 + w)].width = 12
        wk.freeze_panes = "C4"

        # ---------------------------------------------------------------- Assumptions Register (values link to inputs)
        rg = wb.create_sheet("Assumptions Register")
        keys = ["item", "value", "source", "citation", "confidence", "notes", "engine_note", "module", "type"]
        head(rg, [k.replace("_", " ").title() for k in keys])
        links = ([ref("Opening AR", c_ar, "Amount", i) for i in range(2, len(self.ar) + 2)]
                 + [ref("Opening AP", c_ap, "Amount", i) for i in range(2, len(self.ap) + 2)]
                 + [ref("Sales and Purchases", c_sp, "Sales (ex tax)", i) for i in range(2, len(self.sp) + 2)]
                 + [ref("Scheduled Items", c_sc, "Amount", i) for i in range(2, len(self.sched_in) + 2)]
                 + [ref("VAT Opening", c_vo, "Net Tax Owing", i) for i in range(2, len(self.st_open) + 2)])
        for i, e in enumerate(self.register, start=2):
            for j, k in enumerate(keys, start=1):
                v = e[k]
                if k == "value" and i - 2 < len(links) and "!" in links[i - 2]:
                    v = "=" + links[i - 2]
                rg.cell(i, j, v)
        for c, w in zip("ABCDEFGHI", (44, 14, 14, 50, 11, 40, 36, 8, 12)):
            rg.column_dimensions[c].width = w
        wb._sheets = [wb[n] for n in ("Cover", "Weekly", "Schedule", "VAT", "Setup", "Opening AR", "Opening AP",
                                      "Sales and Purchases", "Scheduled Items", "VAT Opening", "Assumptions Register")]
        wb.active = 1
        wb.calculation.fullCalcOnLoad = True
        os.makedirs(os.path.dirname(path), exist_ok=True)
        return brlib.safe_save(wb.save, path), R, st


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", required=True)
    ap.add_argument("--client")
    ap.add_argument("--outputs", help="Override the engagement root")
    ap.add_argument("--as-of")
    a = ap.parse_args(argv)
    as_of = dt.date.fromisoformat(a.as_of) if a.as_of else dt.date.today()
    m = Cash13(a.input, as_of)
    m.build()
    base, stress = m.weekly(False), m.weekly(True)
    eng, ccy = str(m.setup["engagement_id"]), m.ccy
    root = a.outputs or brlib.engagement_dir(eng, client=a.client, create=True)
    saved, R, st = m.write(os.path.join(root, "3_Plan", f"{eng}_Cash13_Model_{ccy}.xlsx"), base)

    def summary(res):
        cl = res["closing"][1:]
        low_w = min(range(1, m.N + 1), key=lambda w: res["closing"][w])
        return {"lowest_cash": min(cl), "lowest_week": low_w, "lowest_week_start": str(m.weeks[low_w - 1]),
                "peak_revolver": max(res["revolver"][1:]), "min_headroom": min(res["headroom"][1:]),
                "gap_weeks": [w for w in range(1, m.N + 1) if res["flag"][w]], "ending_cash": cl[-1],
                "total_receipts": sum(res["receipts"][1:]), "total_disbursements": sum(res["disbursements"][1:])}
    checks = []
    for name, res in (("Base", base), ("Stress", stress)):
        roll = max(abs(res["closing"][w] - (res["closing"][w - 1] + res["net"][w] - res["interest"][w] + res["draw"][w]))
                   for w in range(1, m.N + 1))
        sm = summary(res)
        checks.append({"scenario": name, "check": "Cash rolls forward every week", "result": "PASS" if roll < 0.01 else "FAIL",
                       "detail": f"max abs difference {roll:.4f}"})
        checks.append({"scenario": name, "check": "Cash at or above minimum (revolver capacity)",
                       "result": "PASS" if not sm["gap_weeks"] else "WARN",
                       "detail": "always" if not sm["gap_weeks"] else
                       "below minimum with revolver at limit in week(s) " + ", ".join(
                           f"{w} ({m.weeks[w - 1]:%d %b})" for w in sm["gap_weeks"])})
    for lvl, msg in m.problems:
        checks.append({"scenario": "All", "check": "Input / register", "result": lvl, "detail": msg})
    ser = lambda res: {k: [round(x, 6) for x in v] for k, v in res.items() if k != "by_category"}  # noqa: E731
    cats = lambda res: {c: [round(x, 6) for x in v] for c, v in res["by_category"].items()}  # noqa: E731
    out = {"module": MODULE, "version": VERSION, "service": "13-week cash flow", "engagement": eng,
           "client": m.setup["client_name"], "entity_code": m.setup.get("entity_code"), "currency": ccy,
           "framework": m.setup.get("framework", "IFRS"), "vat_regime": m.regime, "generated": str(as_of), "stamp": st,
           "weeks": [str(x) for x in m.weeks], "start": str(m.start), "end": str(m.end),
           "sales_tax": {"type": m.tax_type, "rate": m.rate, "filing": m.freq, "periods": m.tax_periods},
           "tax_entries": sorted(m.tax_entries), "settings": {k: m.setup.get(k) for k in (
               "opening_cash", "opening_revolver", "revolver_limit", "min_cash", "revolver_rate", "stress_receipts_pct")},
           "scenarios": {"Base": {"weekly": ser(base), "by_category": cats(base), "summary": summary(base)},
                         "Stress": {"weekly": ser(stress), "by_category": cats(stress), "summary": summary(stress)}},
           "schedule": m.events, "register": m.register, "checks": checks, "workbook": os.path.basename(saved),
           "workbook_rows": R, "categories": {"receipts": RECEIPTS, "disbursements": DISBURSEMENTS}}
    hand = os.path.join(root, "_handoff", "cash13.json")
    os.makedirs(os.path.dirname(hand), exist_ok=True)
    brlib.safe_save(lambda p: json.dump(out, open(p, "w", encoding="utf-8"), indent=1, default=str), hand)
    fail = any(c["result"] == "FAIL" for c in checks)
    brlib.append_manifest(root, {"module": MODULE, "version": VERSION, "step": "cash13_engine",
                                 "inputs": [os.path.basename(a.input), "config/bangladesh-tax-tables.json"],
                                 "outputs": [os.path.relpath(saved, root), "_handoff/cash13.json"],
                                 "result": "FAIL" if fail else "PASS", "type": "⚙ Script"})
    print(f"[{MODULE}] Workbook: {saved}")
    for name in ("Base", "Stress"):
        sm = out["scenarios"][name]["summary"]
        print(f"[{MODULE}] {name:6} lowest cash {sm['lowest_cash']:>12,.0f} (week {sm['lowest_week']}, {sm['lowest_week_start']}); "
              f"peak revolver {sm['peak_revolver']:,.0f}; min headroom {sm['min_headroom']:,.0f}; "
              f"gap weeks {sm['gap_weeks'] or 'none'}")
    for t in m.tax_periods:
        print(f"[{MODULE}] {m.tax_type} {t['period']}: net {t['net']:,.0f}, due {t['due']}, week {t['week'] or 'after horizon'}")
    for c in checks:
        print(f"[{MODULE}] {c['result']:4} {c['scenario']:6} {c['check']}: {c['detail']}")
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
