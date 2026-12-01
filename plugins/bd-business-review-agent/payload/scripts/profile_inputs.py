#!/usr/bin/env python3
"""
Phase 1 / 2.5 helper -- deterministic first pass over whatever is in the resolved inputs folder.

  python scripts/profile_inputs.py                     # profile + write the Data Validation Report
  python scripts/profile_inputs.py --period 2026-Q1    # override the derived period label
  python scripts/profile_inputs.py --notes notes.json  # add Claude's judgment items to the report
  python scripts/profile_inputs.py --no-report         # profile only, print summary

Works on one multi-tab workbook (the standard case) or several files (tabs pooled per category).
docx/pdf/pptx inputs are listed as "needs extraction" -- Claude extracts those itself (Phase 1).

Writes to the resolved outputs folder (Advisory Suite layout):
  <Period>/1_Validation/<Period>_Intake_Data_Validation_Report.xlsx   one sheet, skimmable in seconds (Phase 2.5)
  <Period>/_handoff/validation.json      machine-readable profile, so a resumed or fresh agent can
                                         continue Phase 3 without re-deriving the triage
Prints a short summary only -- never raw rows.

Fiscal year (period label, YTD tests): the 00_Company_Config tab's "Fiscal Year Start Month" if the input has one,
else income_year_start_month (or fiscal_year_end) in the client's Client-Profile.json, else the Bangladesh income year
(July - June) -- the last is flagged REVIEW so the user confirms it (banks and finance companies use the calendar year).

--notes JSON format: [{"tier": "LOW", "item": "...", "detail": "..."}, ...]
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
import json
import os
import re
import sys
from collections import Counter, defaultdict
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import brlib  # noqa: E402

ENTITY_COLS = ["Entity Code", "Entity (From)", "Entity (To)"]
PERIOD_COLS = ["Period", "Period/Transaction Date"]
DATE_HINTS = ("date", "period")


def col(row, colmap, name):
    actual = colmap.get(name)
    return row.get(actual) if actual else None


def num(v):
    try:
        return float(v) if v not in (None, "") else 0.0
    except (TypeError, ValueError):
        return 0.0


def profile(inputs_dir):
    files = brlib.list_input_files(inputs_dir)
    tables, unreadable, needs_extraction = [], [], []
    deferred = []  # (table, rows, colmap, pcol): checks that need the fiscal-year start from config
    for path in files:
        ext = os.path.splitext(path)[1].lower()
        if ext in (".docx", ".pptx", ".xls"):
            needs_extraction.append(os.path.basename(path))
            continue
        if ext in (".pdf", ".xml") or ext in brlib.IMAGE_EXTS:
            # a PDF trial balance (text layer, or a scan read by OCR), a photo of one, or a Tally XML export is read by
            # scripts/tb_import.py; anything else (a narrative report, an unreadable scan) is left for Claude to extract
            try:
                got = list(brlib.load_tables(path))
            except Exception:  # noqa: BLE001
                got = []
            if not got:
                needs_extraction.append(os.path.basename(path))
                continue
        try:
            for label, tab, headers, rows, meta in brlib.load_tables(path):
                cat, conf, cov, colmap = brlib.classify(tab, headers)
                spec = brlib.CATEGORIES.get(cat, {})
                entities = set()
                for r in rows:
                    for c in ENTITY_COLS:
                        if colmap.get(c):
                            entities.add(r.get(colmap[c]))
                pcol = next((colmap[c] for c in PERIOD_COLS if colmap.get(c)), None)
                periods = {brlib.to_period(r.get(pcol)) for r in rows} if pcol else set()
                # Per entity: one entity's ISO dates must not mask another entity's ambiguous DD/MM ones.
                date_evidence = {}
                ecol = colmap.get("Entity Code")
                for h in headers:
                    if any(k in h.lower() for k in DATE_HINTS):
                        groups = defaultdict(list)
                        for r in rows:
                            groups[str(r.get(ecol)) if ecol else "all"].append(r.get(h))
                        for ent, vals in sorted(groups.items()):
                            ev = brlib.date_order_evidence(vals)
                            if ev:
                                date_evidence[h if ent == "all" else f"{h} [{ent}]"] = ev
                dupes = len(rows) - len({tuple(sorted((k, str(v)) for k, v in r.items())) for r in rows})
                t = {
                    "source": label, "tab": tab, "category": cat, "confidence": conf,
                    "header_coverage": round(cov, 2), "rows": len(rows),
                    "missing_columns": [c for c in spec.get("columns", []) if c not in colmap],
                    "extra_columns": [h for h in headers if h not in colmap.values()],
                    "entities": sorted(str(e) for e in entities if e not in (None, "")),
                    "periods": sorted(p for p in periods if p),
                    "unparsed_periods": sum(1 for r in rows if pcol and r.get(pcol) not in (None, "")
                                            and not brlib.to_period(r.get(pcol))
                                            and not brlib.ADJ_PERIOD_RE.search(str(r.get(pcol)))),
                    "currencies": sorted({str(r.get(colmap["Currency"])) for r in rows
                                          if colmap.get("Currency") and r.get(colmap["Currency"])}),
                    "date_order_evidence": date_evidence,
                    "exact_duplicate_rows": dupes,
                }
                t["outlier_periods"] = outlier_periods(rows, pcol) if cat in ACTUALS else []
                if cat == "01_GL_TrialBalance" and colmap.get("Debit") and colmap.get("Credit"):
                    t["tb_imbalances"] = tb_imbalances(rows, colmap, pcol, skip_periods=t["outlier_periods"])
                if cat == "01_GL_TrialBalance" and colmap.get("Account Type") and colmap.get("Entity Code"):
                    t["pnl_entities"] = sorted({str(r.get(colmap["Entity Code"])) for r in rows
                                                if is_pnl_type(r.get(colmap["Account Type"]))})
                if cat == "00_Company_Config":
                    t["config_rows"] = [{k: (str(v) if v is not None else None) for k, v in r.items()}
                                        for r in rows]
                if meta["hidden"] or brlib.SCRATCH_TAB_RE.search(t["tab"]):
                    # a hidden sheet or a "Copy of ..." / "Sheet1" tab is never a source while a visible tab of the
                    # same category exists (playbook 2.11); analyse() decides, and it is LOW if it is the only one
                    t["ignored"] = "hidden sheet" if meta["hidden"] else "tab name looks like a copy / scratch work"
                    t["confidence"] = "LOW"
                t["shape_checks"] = shape_checks(t, cat, headers, rows, colmap, pcol, meta)
                if meta.get("conversion"):
                    t["imported_from"] = meta["conversion"]
                    t["shape_checks"] = list(meta.get("conversion_checks", [])) + t["shape_checks"]
                if cat == "01_GL_TrialBalance":
                    deferred.append((t, rows, colmap, pcol))
                tables.append(t)
        except Exception as e:  # corrupt / password-protected / still syncing
            unreadable.append({"file": os.path.basename(path), "error": f"{type(e).__name__}: {e}"})
    fy = resolve_fy_start([r for t in tables if not t.get("ignored") for r in t.get("config_rows", [])], inputs_dir)
    for t, rows, colmap, pcol in deferred:
        t["shape_checks"] += gl_checks(t, rows, colmap, pcol, fy["month"])
    return {"inputs_dir": inputs_dir, "files": [os.path.basename(f) for f in files], "tables": tables,
            "needs_extraction": needs_extraction, "unreadable": unreadable, "fy_start": fy}


# Tabs whose rows are actuals: rows dated after the file's main period range are forecast leakage (playbook 2.12).
ACTUALS = ("01_GL_TrialBalance", "02_CashBank_Position", "04_Revenue_Bookings")
MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
               "November", "December"]
# IAS 29 watch list (IPTF / Big-4 lists, 2024-2025) -- currency: country. Confirm against the current list each year.
HYPERINFLATIONARY = {"TRY": "Turkey", "ARS": "Argentina", "VES": "Venezuela", "LBP": "Lebanon", "IRR": "Iran",
                     "ZWL": "Zimbabwe", "ZWG": "Zimbabwe", "SSP": "South Sudan", "SDG": "Sudan", "SYP": "Syria",
                     "ETB": "Ethiopia", "HTG": "Haiti"}


def chk(check, scope, result, detail):
    return {"check": check, "scope": scope, "result": result, "detail": detail}


def is_pnl_type(v):
    s = str(v or "").lower()
    return any(k in s for k in brlib.PNL_TYPE_HINTS) and not any(k in s for k in brlib.BS_TYPE_HINTS)


def outlier_periods(rows, pcol):
    """Periods after the file's main range that carry only a handful of rows -- e.g. forecast lines leaking into
    an actuals export. Measured against the data, not today's date, so reviewing a past year still catches them."""
    if not pcol:
        return []
    counts = Counter(brlib.to_period(r.get(pcol)) for r in rows)
    counts.pop(None, None)
    if len(counts) < 3:
        return []
    typical = sorted(counts.values())[len(counts) // 2]
    last_core = max(p for p, n in counts.items() if n >= 0.5 * typical)
    return sorted(p for p in counts if p > last_core)


def config_fy_start(config_rows):
    """Fiscal Year Start Month from the 00_Company_Config rows, or None when the input has no such value."""
    for r in config_rows:
        v = str(r.get("Fiscal Year Start Month") or "").strip()
        for i, name in enumerate(MONTH_NAMES, start=1):  # "January", "Apr", "Sept"
            if len(v) >= 3 and name.lower().startswith(v.lower().rstrip(".")):
                return i
        try:
            m = int(float(v))
        except ValueError:
            continue
        if 1 <= m <= 12:
            return m
    return None


def resolve_fy_start(config_rows, inputs_dir):
    """{"month", "source", "profile_month"}: config tab first, then Client-Profile.json, then the Bangladesh income year."""
    prof, ppath = brlib.client_profile(inputs_dir)
    pm = brlib.profile_fy_start(prof) if prof else None
    cm = config_fy_start(config_rows)
    if cm:
        return {"month": cm, "source": "00_Company_Config tab", "profile_month": pm}
    if pm:
        return {"month": pm, "source": "Client-Profile.json", "profile_month": pm}
    return {"month": brlib.BD_INCOME_YEAR_START, "source": "default", "profile_month": None}


def amount(row, colmap, headers):
    """Signed debit-positive amount: Debit - Credit, or a single Amount/Balance/Value column."""
    if colmap.get("Debit") or colmap.get("Credit"):
        return num(col(row, colmap, "Debit")) - num(col(row, colmap, "Credit"))
    h = signed_amount_col(colmap, headers)
    return num(row.get(h)) if h else 0.0


def signed_amount_col(colmap, headers):
    if colmap.get("Debit") or colmap.get("Credit"):
        return None
    return next((h for h in headers if h.strip().lower() in brlib.SIGNED_AMOUNT_HEADERS), None)


def shape_checks(t, cat, headers, rows, colmap, pcol, meta):
    """Data-shape traps from complex-scenarios-playbook.md section 2 that apply to any tab."""
    out, src = [], t["source"]   # hidden / scratch tabs are reported by analyse(), which knows whether they are used
    period_headers = [h for h in headers if brlib.to_period(h)]
    if len(period_headers) >= 3:
        out.append(chk("Months laid out as columns", src, "REVIEW",
                       f"{len(period_headers)} period headers ({period_headers[0]} .. {period_headers[-1]}) -- "
                       f"unpivot to one row per period before use (playbook 2.3)"))
    scale = brlib.UNIT_SCALE_RE.search(" | ".join([t["tab"], meta["preamble"]] + headers))
    if scale:
        out.append(chk("Unit scale stated", src, "REVIEW",
                       f"'{scale.group(0)}' found in title/headers -- scale to actual units (playbook 2.5)"))
    errors, where = Counter(), []
    for i, r in enumerate(rows):
        for j, h in enumerate(headers):
            v = r.get(h)
            if isinstance(v, str) and v.strip() in brlib.EXCEL_ERRORS:
                errors[v.strip()] += 1
                if len(where) < 5:
                    where.append(error_location(t, meta, i, j, h, r, colmap, pcol))
    if errors:
        n_err = sum(errors.values())
        out.append(chk("Excel error values", src, "FAIL",
                       f"{n_err} cells ({', '.join(f'{k} x{n}' for k, n in errors.items())}) at "
                       f"{'; '.join(where)}{' ...' if n_err > len(where) else ''} -- treat as missing, never zero; "
                       f"source workbook broken upstream (playbook 2.6)"))
    if pcol:
        adj = sum(1 for r in rows if isinstance(r.get(pcol), str) and brlib.ADJ_PERIOD_RE.search(r.get(pcol)))
        if adj:
            out.append(chk("Adjustment period (13+/ADJ)", src, "REVIEW",
                           f"{adj} rows in an adjustment period -- fold into the last fiscal month and log "
                           f"(playbook 2.10)"))
        today = f"{date.today():%Y-%m}"
        future = sorted(set(p for p in t["periods"] if p > today) | set(t.get("outlier_periods", [])))
        if future and cat in ACTUALS + ("03_Headcount",):
            out.append(chk("Future-dated actuals", src, "REVIEW",
                           f"{', '.join(future)}: after today or after the file's main period range, with few rows "
                           f"-- likely forecast leakage; exclude from actuals (playbook 2.12)"))
    ecol, ccol = colmap.get("Entity Code"), colmap.get("Currency")
    if ecol and ccol and cat in ("01_GL_TrialBalance", "02_CashBank_Position", "03_Headcount", "04_Revenue_Bookings",
                                 "05_Budget_Forecast"):
        per_ent = defaultdict(set)
        for r in rows:
            if r.get(ccol):
                per_ent[str(r.get(ecol))].add(str(r.get(ccol)))
        for ent, ccys in sorted(per_ent.items()):
            if len(ccys) > 1:
                how = ("translate each foreign-currency account at the period-end (closing) rate before tying cash to "
                       "the bank and the GL" if cat == "02_CashBank_Position"
                       else "translate each row to functional currency at the same-period rate")
                out.append(chk("Mixed currencies within an entity", f"{src} / {ent}", "REVIEW",
                               f"{', '.join(sorted(ccys))} -- {how} (playbook 2.8)"))
    if cat in ("01_GL_TrialBalance", "05_Budget_Forecast") and colmap.get("Account Name"):
        acode = colmap.get("Account Code")
        subt = [r for r in rows if brlib.SUBTOTAL_RE.search(str(r.get(colmap["Account Name"]) or ""))
                or (acode and not meta.get("conversion") and r.get(acode) in (None, "")
                    and amount(r, colmap, headers))]   # tb_import already removed group totals (Tally has no codes)
        if subt:
            names = brlib.counter_summary(str(r.get(colmap["Account Name"])) for r in subt)
            out.append(chk("Subtotal / total rows", src, "REVIEW",
                           f"{len(subt)} rows look like subtotals ({names}) -- drop before summing, "
                           f"then re-check debits = credits (playbook 2.2)"))
    if cat == "06_FX_Rates":
        out += fx_checks(src, rows, colmap)
    return out


def error_location(t, meta, i, j, header, row, colmap, pcol):
    """'05_Budget_Forecast!G123 (HQ01, 2025-10, account 6300, Amount)' -- where an Excel error cell sits."""
    from openpyxl.utils import get_column_letter
    rn = meta.get("row_numbers") or []
    cell = f"{get_column_letter(j + 1)}{rn[i]}" if i < len(rn) else f"data row {i + 1}"
    ctx = [str(row.get(colmap[c])) for c in ("Entity Code",) if colmap.get(c) and row.get(colmap[c]) not in (None, "")]
    if pcol and row.get(pcol) not in (None, ""):
        ctx.append(brlib.to_period(row.get(pcol)) or str(row.get(pcol)))
    acct = colmap.get("Account Code") or colmap.get("Account Name")
    if acct and row.get(acct) not in (None, ""):
        ctx.append(f"account {row.get(acct)}")
    ctx.append(f"column '{header}'")
    return f"{meta.get('sheet') or t['tab']}!{cell} ({', '.join(ctx)})"


def gl_checks(t, rows, colmap, pcol, fy_start):
    """GL-specific traps: signed amount column, YTD-cumulative balances, missing months, CoA changes."""
    out, src = [], t["source"]
    headers = list(rows[0].keys()) if rows else []
    signed = signed_amount_col(colmap, headers)
    tcol, ecol, acol = colmap.get("Account Type"), colmap.get("Entity Code"), colmap.get("Account Code")
    if signed:
        rev = [num(r.get(signed)) for r in rows if tcol and "revenue" in str(r.get(tcol)).lower()]
        conv = ("credit-negative (ERP convention)" if rev and sum(v < 0 for v in rev) > len(rev) / 2
                else "debit-negative / revenue positive" if rev else "unknown -- no Account Type to infer from")
        out.append(chk("Single signed amount column", src, "REVIEW",
                       f"'{signed}' instead of Debit/Credit; sign convention looks {conv} -- normalize, then "
                       f"confirm assets = liabilities + equity (playbook 2.4)"))
    if not pcol:
        return out
    by_ent_period = defaultdict(set)
    series = defaultdict(dict)
    for r in rows:
        p = brlib.to_period(r.get(pcol))
        if not p:
            continue
        ent = str(r.get(ecol)) if ecol else "all"
        acct = str(r.get(acol)) if acol else str(r.get(colmap.get("Account Name")))
        by_ent_period[ent].add(p)
        if tcol and any(k in str(r.get(tcol)).lower() for k in brlib.PNL_TYPE_HINTS) and \
                not any(k in str(r.get(tcol)).lower() for k in brlib.BS_TYPE_HINTS):
            key = (ent, acct, brlib.fiscal_year(p, fy_start))
            series[key][p] = series[key].get(p, 0.0) + amount(r, colmap, headers)
    today = f"{date.today():%Y-%m}"
    leak = set(t.get("outlier_periods", []))
    for ent in by_ent_period:
        by_ent_period[ent] -= leak
    for ent, ps in sorted(by_ent_period.items()):
        closed = {p for p in ps if p <= today}  # future-dated rows are reported separately
        holes = sorted(set(brlib.month_range(min(closed), max(closed))) - closed) if closed else []
        if holes:
            out.append(chk("Missing months in GL", f"{src} / {ent}", "REVIEW",
                           f"No rows for {', '.join(holes)} -- never interpolate; mark comparisons n/a "
                           f"(playbook 2.7)"))

    # YTD-cumulative: most P&L accounts only ever grow in absolute size within a fiscal year.
    # Tested per entity -- one entity exporting YTD must not be diluted by others exporting monthly.
    def cumulative(s):
        vals = [abs(s[p]) for p in sorted(s)]
        return all(b >= a - 0.005 for a, b in zip(vals, vals[1:])) and vals[-1] > 1.5 * max(vals[0], 0.01)

    per_ent = defaultdict(list)
    for (ent, _, _), s in series.items():
        if len(s) >= 4:
            per_ent[ent].append(cumulative(s))
    for ent, flags in sorted(per_ent.items()):
        share = sum(flags) / len(flags)
        if share > 0.6:
            out.append(chk("P&L looks YTD-cumulative", f"{src} / {ent}", "REVIEW",
                           f"{share:.0%} of {ent}'s P&L account series rise every month within the fiscal year -- "
                           f"difference to monthly activity, then re-run the RE rollforward (playbook 2.1)"))
    if not tcol:
        out.append(chk("P&L looks YTD-cumulative", src, "REVIEW",
                       "No Account Type column, so cumulative vs monthly could not be tested -- check manually"))
    # Chart-of-accounts continuity per entity.
    if acol and ecol:
        accts = defaultdict(lambda: defaultdict(set))
        for r in rows:
            p = brlib.to_period(r.get(pcol))
            if p and p not in leak:
                accts[str(r.get(ecol))][p].add(str(r.get(acol)))
        for ent, per in sorted(accts.items()):
            union = set().union(*per.values())
            partial = sorted(a for a in union if sum(a in s for s in per.values()) < len(per))
            if partial and len(per) > 1:
                out.append(chk("Account set changes across periods", f"{src} / {ent}", "INFO",
                               f"{len(partial)} accounts not present every period "
                               f"({brlib.counter_summary(partial, 6)}) -- check for remaps vs genuine "
                               f"discontinuations (playbook 2.9)"))
    return out


def fx_checks(src, rows, colmap):
    """Missing spot/average pairs and >10% monthly spot moves (devaluation / hyperinflation watch)."""
    out = []
    need = ("Period", "From Currency", "To Currency", "Rate Type", "Rate")
    if not all(colmap.get(c) for c in need):
        return out
    rates = defaultdict(dict)
    for r in rows:
        p = brlib.to_period(col(r, colmap, "Period"))
        rt = str(col(r, colmap, "Rate Type") or "").lower()
        kind = "spot" if any(k in rt for k in ("spot", "end", "clos")) else "avg" if "av" in rt else None
        if p and kind:
            rates[(str(col(r, colmap, "From Currency")), str(col(r, colmap, "To Currency")), kind)][p] = \
                num(col(r, colmap, "Rate"))
    pairs = {(f, to) for f, to, _ in rates}
    for f, to in sorted(pairs):
        spot, avg = rates.get((f, to, "spot"), {}), rates.get((f, to, "avg"), {})
        one_sided = sorted(set(spot) ^ set(avg))
        if one_sided:
            out.append(chk("FX spot/average pair incomplete", f"{src} / {f}->{to}", "REVIEW",
                           f"Only one rate type for {', '.join(one_sided)} -- missing average: use spot as proxy "
                           f"(MEDIUM); missing closing spot: LOW (playbook 4.3)"))
        ps = sorted(spot)
        for a, b in zip(ps, ps[1:]):
            if spot[a] and abs(spot[b] / spot[a] - 1) > 0.10:
                out.append(chk("FX step change > 10%", f"{src} / {f}->{to}", "REVIEW",
                               f"Spot {a} {spot[a]:g} -> {b} {spot[b]:g} ({spot[b] / spot[a] - 1:+.1%}) -- "
                               f"devaluation / hyperinflation watch; split variance at constant currency "
                               f"(playbook 4.1-4.2)"))
    return out


def config_checks(config_rows):
    """Group-structure flags from 00_Company_Config (playbook section 3)."""
    out = []

    def pct(v):
        try:
            x = float(str(v).replace("%", "").strip())
        except (TypeError, ValueError):
            return None
        return x * 100 if 0 < x <= 1 and "%" not in str(v) else x

    for r in config_rows:
        ent = r.get("Entity Code") or "?"
        own, method = pct(r.get("Ownership %")), str(r.get("Consolidation Method") or "").strip().lower()
        if method in ("equity", "equity method", "associate", "jv", "joint venture"):
            out.append(chk("Equity-method entity", ent, "INFO",
                           f"Method '{r.get('Consolidation Method')}' ({own:g}% owned) -- one-line share of profit, "
                           f"excluded from group revenue/opex/headcount/cash (playbook 3.2)" if own is not None
                           else f"Method '{r.get('Consolidation Method')}' -- one-line share of profit (playbook 3.2)"))
        elif method.startswith("prop"):
            out.append(chk("Proportionate consolidation", ent, "INFO",
                           f"Include {own:g}% of each line (playbook 3.3)" if own is not None
                           else "Ownership % missing -- needed for proportionate consolidation"))
        elif own is not None and own < 100:
            if not method and 20 <= own <= 50:
                out.append(chk("Consolidation method unclear", ent, "REVIEW",
                               f"{own:g}% owned, no method stated -- full vs equity method changes revenue "
                               f"materially (LOW, playbook 3.2)"))
            else:
                out.append(chk("Non-controlling interest", ent, "INFO",
                               f"{own:g}% owned, consolidated in full -- show NCI share of net income and equity "
                               f"(playbook 3.1)"))
    fy = {str(r.get("Fiscal Year Start Month")) for r in config_rows if r.get("Fiscal Year Start Month")}
    if len(fy) > 1:
        out.append(chk("Fiscal year-ends differ", "00_Company_Config", "REVIEW",
                       f"Fiscal year start months {', '.join(sorted(fy))} -- align to parent calendar, disclose "
                       f"any lag (playbook 3.6)"))
    stds = {str(r.get("Accounting Standard")) for r in config_rows if r.get("Accounting Standard")}
    if len(stds) > 1:
        out.append(chk("Mixed accounting standards", "00_Company_Config", "INFO",
                       f"{', '.join(sorted(stds))} -- flag lease, R&D, inventory and revenue-timing divergence "
                       f"(SKILL Phase 4, playbook 8)"))
    return out


def tb_imbalances(rows, colmap, pcol, skip_periods=()):
    """Debits should equal credits per entity/period in a trial balance. Returns the failing groups.
    Tested after the two normalizations that would otherwise fail it falsely: subtotal rows are dropped
    (playbook 2.2) and forecast-leak periods are skipped (2.12) -- both are reported as their own checks."""
    sums = defaultdict(float)
    aname, acode = colmap.get("Account Name"), colmap.get("Account Code")
    for r in rows:
        if (aname and brlib.SUBTOTAL_RE.search(str(r.get(aname) or ""))) or (acode and r.get(acode) in (None, "")):
            continue
        key = (str(col(r, colmap, "Entity Code")), brlib.to_period(r.get(pcol)) if pcol else None)
        if key[1] in skip_periods:
            continue
        sums[key] += num(col(r, colmap, "Debit")) - num(col(r, colmap, "Credit"))
    return [{"entity": e, "period": p, "debit_minus_credit": round(v, 2)}
            for (e, p), v in sorted(sums.items(), key=lambda kv: str(kv[0])) if abs(v) >= 1.0]


def analyse(prof):
    by_cat, ignored = defaultdict(list), defaultdict(list)
    for t in prof["tables"]:
        (ignored if t.get("ignored") else by_cat)[t["category"]].append(t)
    for cat, ts in ignored.items():   # a hidden / copy tab is a source only when nothing visible covers its category
        if cat and cat not in by_cat:
            by_cat[cat] = ts
            for t in ts:
                t["used_as_only_source"] = True
    used = [t for t in prof["tables"] if not t.get("ignored") or t.get("used_as_only_source")]

    def union(cat, field):
        return sorted({x for t in by_cat.get(cat, []) for x in t[field]})

    config_rows = [r for t in by_cat.get("00_Company_Config", []) for r in t.get("config_rows", [])]
    config_entities = sorted({r.get("Entity Code") for r in config_rows if r.get("Entity Code")})
    all_entities = config_entities or sorted({e for t in used for e in t["entities"]})
    all_currencies = sorted({c for t in used for c in t["currencies"]})
    multi = {"multi_entity": len(all_entities) > 1, "multi_currency": len(all_currencies) > 1}

    expected = []
    for cat, spec in brlib.CATEGORIES.items():
        hits = by_cat.get(cat, [])
        if hits:
            status = "Present"
        elif spec.get("optional"):
            status = "Not provided (optional)"
        elif spec.get("only_if") and not multi[spec["only_if"]]:
            status = "Not needed"
        else:
            status = "Missing"
        skipped = [t for t in ignored.get(cat, []) if not t.get("used_as_only_source")]
        expected.append({"category": cat, "status": status,
                         "matched": "; ".join(f'{t["source"]} ({t["confidence"]})' for t in hits)
                         + "".join(f'; ignored: {t["source"]} ({t["ignored"]}, LOW)' for t in skipped)})

    leak = {p for t in by_cat.get("01_GL_TrialBalance", []) for p in t.get("outlier_periods", [])}
    gl_periods = [p for p in union("01_GL_TrialBalance", "periods") if p <= f"{date.today():%Y-%m}" and p not in leak]
    # Equity-method / non-consolidated entities only need a GL (for share of profit) -- no cash, budget,
    # headcount or bookings are expected for them (playbook 3.2).
    one_line = {r.get("Entity Code") for r in config_rows
                if str(r.get("Consolidation Method") or "").strip().lower()
                in ("equity", "equity method", "associate", "jv", "joint venture", "fair value", "not consolidated")}
    # Dormant / holding entities: GL rows but no P&L activity -- no headcount, bookings or budget expected (3.7).
    gl_tabs = [t for t in by_cat.get("01_GL_TrialBalance", []) if "pnl_entities" in t]
    with_pnl = {e for t in gl_tabs for e in t["pnl_entities"]}
    dormant = sorted(set(union("01_GL_TrialBalance", "entities")) - with_pnl - one_line) if gl_tabs else []
    gaps = []
    for cat in ("01_GL_TrialBalance", "02_CashBank_Position", "03_Headcount", "04_Revenue_Bookings",
                "05_Budget_Forecast"):
        if cat not in by_cat:
            continue
        have = set(union(cat, "entities"))
        for e in all_entities:
            expected_here = not (e in one_line and cat != "01_GL_TrialBalance") and \
                not (e in dormant and cat in ("03_Headcount", "04_Revenue_Bookings", "05_Budget_Forecast"))
            if e not in have and expected_here:
                gaps.append({"type": "Entity missing", "category": cat, "detail": f"{e} has no rows in {cat}"})
    for cat in ("02_CashBank_Position", "05_Budget_Forecast"):
        if cat in by_cat and gl_periods:
            missing = sorted(set(gl_periods) - set(union(cat, "periods")))
            if missing:
                gaps.append({"type": "Period missing", "category": cat,
                             "detail": f"GL has periods not in {cat}: {', '.join(missing)}"})
    if "07_Intercompany_Detail" in by_cat or multi["multi_entity"]:
        if multi["multi_entity"] and "07_Intercompany_Detail" not in by_cat:
            gaps.append({"type": "Elimination gap", "category": "07_Intercompany_Detail",
                         "detail": "Multiple entities but no intercompany data -- elimination cannot fully run; "
                                   "must be disclosed in deliverables"})
    if multi["multi_currency"] and "06_FX_Rates" in by_cat:
        fx_periods = set(union("06_FX_Rates", "periods"))
        missing = sorted(set(gl_periods) - fx_periods)
        if missing:
            gaps.append({"type": "Period missing", "category": "06_FX_Rates",
                         "detail": f"No FX rates for GL periods: {', '.join(missing)}"})

    checks = []
    fy = prof.get("fy_start") or {"month": brlib.BD_INCOME_YEAR_START, "source": "default", "profile_month": None}
    if fy["source"] == "default":
        checks.append(chk("Fiscal year start", "all entities", "REVIEW",
                          f"No 00_Company_Config tab and no income_year_start_month in Client-Profile.json -- assumed "
                          f"the Bangladesh income year ({MONTH_NAMES[fy['month'] - 1]} - "
                          f"{MONTH_NAMES[(fy['month'] - 2) % 12]}); confirm it (banks and finance companies use the "
                          f"calendar year)"))
    elif fy["source"] == "Client-Profile.json":
        checks.append(chk("Fiscal year start", "all entities", "INFO",
                          f"{MONTH_NAMES[fy['month'] - 1]}, from the {fy['source']} (no 00_Company_Config tab)"))
    elif fy.get("profile_month") and fy["profile_month"] != fy["month"]:
        checks.append(chk("Fiscal year start", "00_Company_Config", "REVIEW",
                          f"Config tab says {MONTH_NAMES[fy['month'] - 1]}, Client-Profile.json says "
                          f"{MONTH_NAMES[fy['profile_month'] - 1]} -- the config tab is used; correct whichever is wrong"))
    for t in used:
        for imb in t.get("tb_imbalances", []):
            if imb["entity"] in one_line:  # P&L-only management accounts never balance (playbook 3.2)
                continue
            checks.append({"check": "Trial balance debits = credits", "scope": f'{imb["entity"]} {imb["period"]}',
                           "result": "FAIL",
                           "detail": f'Debits - credits = {imb["debit_minus_credit"]:,.2f} (an unclosed-earnings '
                                     f'imbalance on a pre-close TB is expected -- confirm before flagging)'})
        if t["exact_duplicate_rows"]:
            checks.append({"check": "Exact duplicate rows", "scope": t["source"], "result": "REVIEW",
                           "detail": f'{t["exact_duplicate_rows"]} identical rows'})
        if t["unparsed_periods"]:
            checks.append({"check": "Period values readable", "scope": t["source"], "result": "REVIEW",
                           "detail": f'{t["unparsed_periods"]} period values could not be parsed'})
        # One entity's export uses one date order (locale-and-standards-config.md section 5): an AMBIGUOUS column
        # (e.g. a few termination dates, all with day <= 12) takes the order another date column of the same entity
        # in the same tab proves, instead of raising a second REVIEW for the same file convention.
        proven = {}
        for h, ev in t["date_order_evidence"].items():
            m = re.search(r" \[(.+)\]$", h)
            if ev in ("DD/MM", "MM/DD"):
                proven.setdefault(m.group(1) if m else None, (ev, h[:m.start()] if m else h))
        for h, ev in t["date_order_evidence"].items():
            m = re.search(r" \[(.+)\]$", h)
            ent = m.group(1) if m else None
            if ev in ("DD/MM", "MM/DD"):
                checks.append({"check": "Date component order", "scope": f'{t["source"]} / {h}',
                               "result": "INFO", "detail": f"{ev} proven by a component > 12 -- parse as {ev}/YYYY"})
            elif ev == "AMBIGUOUS" and ent in proven:
                order, other = proven[ent]
                checks.append({"check": "Date component order", "scope": f'{t["source"]} / {h}',
                               "result": "INFO", "detail": f"No value in this column proves the order, but {other} "
                               f"proves {order} for {ent} in the same tab -- parse as {order}/YYYY"})
            else:
                checks.append({"check": "Date component order", "scope": f'{t["source"]} / {h}',
                               "result": "REVIEW",
                               "detail": f"{ev}: no value proves DD/MM vs MM/DD" if ev == "AMBIGUOUS"
                               else f"{ev}: column mixes DD/MM and MM/DD values"})
    gl_tables = [t for t in by_cat.get("01_GL_TrialBalance", []) if "tb_imbalances" in t]
    for e in sorted({i["entity"] for t in gl_tables for i in t["tb_imbalances"]} & one_line):
        checks.append(chk("Trial balance debits = credits", e, "INFO",
                          "Equity-method / one-line entity supplied P&L only -- imbalance equals its net income; "
                          "expected, not an error (playbook 3.2)"))
    if gl_tables and not any(i["entity"] not in one_line for t in gl_tables for i in t["tb_imbalances"]):
        checks.append({"check": "Trial balance debits = credits", "scope": "all entities/periods",
                       "result": "PASS", "detail": ""})
    # Data-shape and group-structure traps (complex-scenarios-playbook.md, marked ⚙ there).
    for t in prof["tables"]:
        if t.get("ignored"):
            cat = t["category"] or "its category"
            if t.get("used_as_only_source"):
                detail = (f"{t['ignored'].capitalize()} -- the only {cat} source, so it is used at LOW confidence; "
                          f"confirm it is current (playbook 2.11)")
            else:
                others = ", ".join(x["tab"] for x in by_cat.get(t["category"], []))
                detail = (f"{t['ignored'].capitalize()} -- ignored, not a source: the visible tab {others} is used for "
                          f"{cat}; counting both would double-count (playbook 2.11)")
            checks.append(chk("Hidden / scratch tab", t["source"], "REVIEW", detail))
        if t in used:
            checks.extend(t.get("shape_checks", []))
    checks.extend(config_checks(config_rows))
    for e in dormant:
        checks.append(chk("Dormant / holding entity", e, "INFO",
                          "Balance sheet only, no P&L activity -- consolidate the balance sheet; no headcount, bookings "
                          "or budget expected (playbook 3.7)"))

    questions = hyperinflation_items(used, config_rows, all_currencies, checks)
    return {"entities": all_entities, "currencies": all_currencies, **multi, "expected": expected,
            "gaps": gaps, "checks": checks, "questions": questions, "gl_periods": gl_periods,
            "fy_start_month": fy["month"], "fy_start_source": fy["source"],
            "reporting_currency": next((r.get("Reporting Currency") for r in config_rows
                                        if r.get("Reporting Currency")), None)}


def hyperinflation_items(used, config_rows, currencies, checks):
    """IAS 29: an entity whose currency is on the hyperinflation watch list needs a general price index to be restated.
    No index in the input -> a LOW question for the checkpoint (restate, or present unrestated with a caveat)."""
    index_re = re.compile(r"cpi|price index|inflation index", re.I)
    has_index = any(index_re.search(" ".join([t["tab"]] + t.get("extra_columns", []))) for t in used)
    ent_ccy = defaultdict(list)
    for r in config_rows:
        if r.get("Functional Currency") and r.get("Entity Code"):
            ent_ccy[str(r["Functional Currency"]).strip().upper()].append(str(r["Entity Code"]))
    out = []
    for ccy in sorted(c for c in {str(x).upper() for x in currencies} if c in HYPERINFLATIONARY):
        country, ents = HYPERINFLATIONARY[ccy], ", ".join(sorted(ent_ccy.get(ccy, []))) or f"entities in {ccy}"
        if has_index:
            checks.append(chk("Hyperinflationary economy (IAS 29)", f"{ents} ({country})", "INFO",
                              f"{ccy} is on the IAS 29 watch list; a price-index series is in the input -- restate "
                              f"the {country} figures before translation (playbook 4.1)"))
            continue
        checks.append(chk("Hyperinflationary economy (IAS 29)", f"{ents} ({country})", "REVIEW",
                          f"{ccy} is on the IAS 29 hyperinflation watch list and the input has no general price index "
                          f"-- question for the checkpoint (section 5, LOW) (playbook 4.1)"))
        out.append({"tier": "LOW", "item": f"{country} ({ents}): hyperinflation, no price index supplied",
                    "detail": f"{ccy} is on the IAS 29 watch list (confirm against the current IPTF list). Supply a "
                              f"general price index so {ents} can be restated under IAS 29, or confirm it is presented "
                              f"unrestated with a 'not restated for hyperinflation' caveat in the memo and deck."})
    return out


def write_report(path, period, prof, an, notes):
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Data Validation Report"
    bold, hdr_fill = Font(bold=True), PatternFill("solid", fgColor="1F3864")
    fills = {"Present": "C6EFCE", "PASS": "C6EFCE", "Missing": "FFC7CE", "FAIL": "FFC7CE",
             "REVIEW": "FFEB9C", "LOW": "FFC7CE", "MEDIUM": "FFEB9C", "Not needed": "EDEDED",
             "Not provided (optional)": "EDEDED", "INFO": "DDEBF7"}
    r = 1

    def line(*vals, header=False, status_col=None):
        nonlocal r
        for i, v in enumerate(vals, start=1):
            c = ws.cell(row=r, column=i, value=v)
            c.alignment = Alignment(wrap_text=True, vertical="top")
            if header:
                c.font, c.fill = Font(bold=True, color="FFFFFF"), hdr_fill
        if status_col and vals[status_col - 1] in fills:
            ws.cell(row=r, column=status_col).fill = PatternFill("solid", fgColor=fills[vals[status_col - 1]])
        r += 1

    def section(title):
        nonlocal r
        r += 1
        ws.cell(row=r, column=1, value=title).font = Font(bold=True, size=13)
        r += 1

    ws.cell(row=r, column=1, value=f"{period} Data Validation Report").font = Font(bold=True, size=16)
    r += 1
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "report"))
    from stamp import stamp as _stamp
    line(_stamp("Intake", period))
    line(f"Inputs folder: {prof['inputs_dir']}")
    line(f"Entities: {', '.join(an['entities']) or 'none detected'}  |  Currencies: "
         f"{', '.join(an['currencies']) or 'none detected'}  |  Reporting currency (config): "
         f"{an['reporting_currency'] or 'not stated'}")
    fy_src = an.get("fy_start_source", "")
    line(f"Fiscal year starts: {MONTH_NAMES[an['fy_start_month'] - 1]} ("
         + ("not stated: Bangladesh income-year default, confirm" if fy_src == "default" else fy_src) + ")")
    line("Status: AWAITING USER CONFIRMATION -- nothing has been consolidated yet (Phase 2.5 checkpoint).")

    section("1. Expected vs received")
    line("Category", "Status", "Matched source (triage confidence)", header=True)
    for e in an["expected"]:
        line(e["category"], e["status"], e["matched"], status_col=2)
    for f in prof["needs_extraction"]:
        line(f, "Needs extraction", "Non-tabular file -- extracted by Claude in Phase 1, see notes below")
    for u in prof["unreadable"]:
        line(u["file"], "FAIL", f"Unreadable: {u['error']}", status_col=2)

    section("2. Coverage per source")
    line("Source", "Category", "Conf.", "Rows", "Entities", "Periods", "Currencies", "Missing contract columns",
         header=True)
    for t in prof["tables"]:
        ps = t["periods"]
        line(t["source"], t["category"] or "UNRECOGNIZED", t["confidence"], t["rows"], ", ".join(t["entities"]),
             f"{ps[0]} to {ps[-1]} ({len(ps)})" if ps else "", ", ".join(t["currencies"]),
             ", ".join(t["missing_columns"]), status_col=3)
        rc = ws.cell(row=r - 1, column=4)          # row count read from the input file: data, not a calculation
        rc.font, rc.fill = Font(color="0000CC"), PatternFill("solid", fgColor="FFF7D6")

    section("3. Cross-category gaps")
    line("Type", "Category", "Detail", header=True)
    for g in an["gaps"] or [{"type": "None found", "category": "", "detail": ""}]:
        line(g["type"], g["category"], g["detail"])

    section("4. Structural, data-shape & group-structure checks (automated; Claude adds BS/CF/headcount "
            "tie-outs below; 'playbook' = references/complex-scenarios-playbook.md)")
    line("Check", "Scope", "Result", "Detail", header=True)
    for c in an["checks"] or [{"check": "No automated issues", "scope": "", "result": "PASS", "detail": ""}]:
        line(c["check"], c["scope"], c["result"], c["detail"], status_col=3)

    section("5. Judgment items for review (LOW = needs your answer; MEDIUM = worth a glance)")
    line("Tier", "Item", "Detail", header=True)
    for n in (an.get("questions") or []) + (notes or []) or [{"tier": "", "item": "No judgment items recorded",
                                                                "detail": ""}]:
        line(n.get("tier", ""), n.get("item", ""), n.get("detail", ""), status_col=1)

    for letter, width in zip("ABCDEFGH", (34, 22, 40, 10, 22, 26, 14, 40)):
        ws.column_dimensions[letter].width = width
    ws.freeze_panes = "A2"
    return brlib.safe_save(wb.save, path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--period", help="Period label, e.g. 2026-Q1 (default: derived from GL periods)")
    ap.add_argument("--notes", help="JSON file of judgment items to include in section 5")
    ap.add_argument("--inputs", help="Override the inputs folder (default: from config/data-paths.json)")
    ap.add_argument("--outputs", help="Override the outputs folder (default: from config/data-paths.json)")
    ap.add_argument("--no-report", action="store_true", help="Profile only; don't write the report")
    args = ap.parse_args()

    inputs_dir, outputs_dir, using_drive = brlib.resolve_paths(create=True)
    inputs_dir = args.inputs or inputs_dir
    outputs_dir = args.outputs or outputs_dir
    os.makedirs(outputs_dir, exist_ok=True)
    if not using_drive:
        print("[INFO] Google Drive not configured/reachable -- using local data/ folders.")
    prof = profile(inputs_dir)
    if not prof["files"]:
        print(f"[FAIL] No input files found in {inputs_dir}")
        sys.exit(2)
    an = analyse(prof)
    period = args.period or brlib.period_label(an["gl_periods"], an["fy_start_month"])
    # Review <- Plan hand-off: no budget tab in the input, but an approved Plan budget covers these months.
    bud = next((e for e in an["expected"] if e["category"] == "05_Budget_Forecast"), None)
    if bud and bud["status"] == "Missing":
        bpath, b = brlib.find_plan_budget(outputs_dir, an["gl_periods"])
        if b:
            covered = sorted(set(an["gl_periods"]) & set(b["periods"]))
            bud["status"] = "Present"
            bud["matched"] = (f"Plan module budget {b['engagement']}/_handoff/budget.json - {b['budget_version']}, "
                              f"approved by {b['approved_by']} on {b['approved_on']} (HIGH)")
            an["plan_budget"] = {"path": bpath, "engagement": b["engagement"], "version": b["budget_version"],
                                 "approved_by": b["approved_by"], "approved_on": b["approved_on"],
                                 "periods_covered": covered}
            an["checks"].append({"check": "Budget from the Plan module", "scope": "05_Budget_Forecast",
                                 "result": "INFO", "detail": f"No budget tab in the input; using the approved Plan budget "
                                 f"{b['engagement']} for {covered[0]}..{covered[-1]} (brlib.plan_budget_rows)"})
            missing = sorted(set(an["gl_periods"]) - set(b["periods"]))
            if missing:
                an["gaps"].append({"type": "Period missing", "category": "05_Budget_Forecast",
                                   "detail": f"Plan budget {b['engagement']} does not cover: {', '.join(missing)}"})
    notes = []
    if args.notes:
        with open(args.notes, encoding="utf-8") as f:
            notes = json.load(f)

    # Advisory Suite layout: <outputs>/<period>/1_Validation/ and _handoff/validation.json (design spec 4.1, 5)
    eng_root = os.path.join(outputs_dir, period)
    val_dir, handoff = os.path.join(eng_root, "1_Validation"), os.path.join(eng_root, "_handoff")
    os.makedirs(val_dir, exist_ok=True)
    os.makedirs(handoff, exist_ok=True)
    with open(os.path.join(handoff, "validation.json"), "w", encoding="utf-8") as f:
        json.dump({"module": "Intake", "period": period, "profile": prof, "analysis": an}, f, indent=1, default=str)

    print(f"Inputs: {inputs_dir}  ({len(prof['files'])} file(s))")
    if len(prof["files"]) > 1:
        print("[INFO] More than one input file -- tabs pooled per category (one workbook is the standard case).")
    print(f"Period label: {period}  |  Fiscal year starts: {MONTH_NAMES[an['fy_start_month'] - 1]} "
          f"({an['fy_start_source']})  |  Entities: {', '.join(an['entities'])}  |  Currencies: "
          f"{', '.join(an['currencies'])}")
    for e in an["expected"]:
        print(f"  {e['status']:<11} {e['category']:<24} {e['matched']}")
    for t in prof["tables"]:
        if t["category"] is None:
            print(f"  UNRECOGNIZED {t['source']} (header coverage {t['header_coverage']:.0%})")
    for x in prof["needs_extraction"]:
        print(f"  NEEDS EXTRACTION {x}")
    for u in prof["unreadable"]:
        print(f"  UNREADABLE {u['file']}: {u['error']}")
    print(f"Gaps: {len(an['gaps'])}  |  Checks needing review/failing: "
          f"{sum(c['result'] in ('FAIL', 'REVIEW') for c in an['checks'])}")
    for g in an["gaps"]:
        print(f"  - {g['detail']}")
    for c in an["checks"]:
        if c["result"] != "PASS":
            print(f"  - [{c['result']}] {c['check']} @ {c['scope']}: {c['detail']}")
    for q in an.get("questions", []):
        print(f"  ? [{q['tier']}] {q['item']}: {q['detail']}")
    if not args.no_report:
        written = write_report(os.path.join(val_dir, f"{period}_Intake_Data_Validation_Report.xlsx"),
                               period, prof, an, notes)
        print(f"Report: {written}")
        brlib.append_manifest(eng_root, {"module": "Intake", "version": "1.0", "step": "profile_inputs",
                                         "inputs": [os.path.basename(x["file"]) if isinstance(x, dict) and "file" in x
                                                    else str(x) for x in prof["files"]],
                                         "outputs": [os.path.relpath(written, eng_root), "_handoff/validation.json"],
                                         "result": "AWAITING CHECKPOINT", "type": "⚙ Script"})


if __name__ == "__main__":
    main()
