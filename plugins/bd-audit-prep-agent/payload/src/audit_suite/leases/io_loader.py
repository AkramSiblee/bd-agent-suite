"""Reads the ancillary Excel package (entity profile, IBR table, risk-free curve, FX rates, SSP
data, related-party list, portfolio grouping, materiality threshold, client-prepared schedule)
into plain Python structures the pipeline consumes. Deterministic parsing only -- no judgment."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

import openpyxl

from .discount_rate import RateBand, parse_term_band
from .validators import PopulationRow

_SECTION_HEADER_RE = re.compile(r"^\s*\d+\.\s")


def _rows(ws, header_row: int = 1, stop_at_section_header: bool = False):
    """Yield dict rows below `header_row`. Stops at a fully-blank row, and -- when
    `stop_at_section_header` is set, for sheets that stack several small tables -- at the next
    numbered section title (e.g. '2. Risk-Free Rate Curve'), so a second table's own header row
    is never parsed as data belonging to the first."""
    headers = [c.value for c in ws[header_row]]
    for row in ws.iter_rows(min_row=header_row + 1, values_only=True):
        if all(v is None for v in row):
            continue
        if stop_at_section_header and row and isinstance(row[0], str) and _SECTION_HEADER_RE.match(row[0]):
            break
        yield dict(zip(headers, row))


def load_population_listing(path: str) -> list[PopulationRow]:
    wb = openpyxl.load_workbook(path, data_only=True)
    ws = wb["Contract Population Listing"]
    out = []
    for r in _rows(ws):
        cid = r.get("Contract ID")
        if not cid:
            continue
        out.append(PopulationRow(
            contract_id=str(cid),
            file_name=str(r.get("File name") or ""),
            base_contract_id=(str(r.get("Base contract ID (if amendment)")) or None)
            if r.get("Base contract ID (if amendment)") else None,
            contract_type=str(r.get("Contract type (as filed)") or ""),
            status=str(r.get("Status") or "").lower(),
        ))
    return out


def load_rate_bands(path: str, sheet: str, currency_col: str, band_col: str, rate_col: str,
                     source_col: str) -> list[RateBand]:
    wb = openpyxl.load_workbook(path, data_only=True)
    ws = wb[sheet]
    bands = []
    header_row = None
    for i, row in enumerate(ws.iter_rows(values_only=True), start=1):
        if row and currency_col in row:
            header_row = i
            break
    if header_row is None:
        return bands
    for r in _rows(ws, header_row=header_row, stop_at_section_header=True):
        if not r.get(currency_col) or not r.get(band_col):
            continue
        if not re.match(r"^\s*[\d.]+\s*-\s*[\d.]+", str(r[band_col])):
            continue  # a stray note/blank-label row, not a real band
        lo, hi = parse_term_band(str(r[band_col]))
        bands.append(RateBand(
            currency=str(r[currency_col]),
            lo_years=lo,
            hi_years=hi,
            rate=float(r[rate_col]),
            source=str(r.get(source_col) or ""),
        ))
    return bands


def load_ibr_bands(path: str) -> list[RateBand]:
    return load_rate_bands(path, "Discount Rate Inputs", "Currency", "Term band", "IBR",
                            "Source / date")


def load_risk_free_bands(path: str) -> list[RateBand]:
    wb = openpyxl.load_workbook(path, data_only=True)
    ws = wb["Discount Rate Inputs"]
    # second table on the same sheet -- find its header row explicitly
    bands = []
    header_row = None
    for i, row in enumerate(ws.iter_rows(values_only=True), start=1):
        if row and "Risk-free rate" in row:
            header_row = i
            break
    if header_row is None:
        return bands
    for r in _rows(ws, header_row=header_row, stop_at_section_header=True):
        if not r.get("Currency") or not r.get("Term band"):
            continue
        if not re.match(r"^\s*[\d.]+\s*-\s*[\d.]+", str(r["Term band"])):
            continue
        lo, hi = parse_term_band(str(r["Term band"]))
        bands.append(RateBand(
            currency=str(r["Currency"]), lo_years=lo, hi_years=hi,
            rate=float(r["Risk-free rate"]), source=str(r.get("Source / date") or ""),
        ))
    return bands


@dataclass
class EngagementConfig:
    group_reporting_currency: str
    materiality_threshold_usd: float


def load_materiality_threshold(path: str) -> float:
    wb = openpyxl.load_workbook(path, data_only=True)
    ws = wb["Materiality & Sampling"]
    for row in ws.iter_rows(values_only=True):
        if row and row[0] and "Materiality threshold" in str(row[0]):
            text = str(row[1])
            digits = "".join(ch for ch in text.split("or")[0] if ch.isdigit() or ch == ".")
            return float(digits) if digits else 0.0
    return 0.0


def load_client_schedule(path: str) -> dict[str, dict]:
    wb = openpyxl.load_workbook(path, data_only=True)
    if "Client-Prepared Schedule" not in wb.sheetnames:
        return {}
    ws = wb["Client-Prepared Schedule"]
    out = {}
    for r in _rows(ws):
        cid = r.get("Contract ID")
        if not cid or len(str(cid)) > 20:
            continue  # skips the trailing free-text footnote row (merged cell, not a real record)
        out[str(cid)] = r
    return out
