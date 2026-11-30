"""
Step 7 — Reconciliation to GL/Subledger (and Intercompany Matching).

Reconciles each bank/AR record to the "GL_Subledger Extract" tab, and
independently reconciles each side of every "Intercompany Balance
Agreement" row.

Rules carried over from the spec (docs/workflow-skill.md Step 7;
io-spec.md Sections 3 & 7):
  1. Reconcile in LOCAL currency first, always. Never compare two
     already-translated figures as if that were the primary check.
  2. Every translated figure cites the FX Rate Source (from
     IntakeResult.engagement["FX Rate Source & Convention"]) and the
     rate used (optional "FX Rates" tab, io-spec.md 1.8). No rate is
     ever assumed — a missing rate is a Tier 1 gate on that translation
     only, and the local-currency reconciliation still runs.
  3. Where Rollforward Required = Y (bank), use BOTH GL Balance as of
     Confirmation Date and as of Period-End — the confirmed balance is
     compared at the confirmation date and the rollforward movement to
     period-end is shown, never a static single-column compare.
  4. An FX-driven gap (local currency ties, translated figures don't)
     is labeled distinctly from a true balance discrepancy.
  5. Intercompany: each side is taken in its own local currency first,
     then both are translated at the SAME rate date before the
     cross-entity variance is computed, so a currency mismatch isn't
     mistaken for a true intercompany difference. The likely cause is
     proposed, never concluded.

Two comparisons are made for every bank/AR record:
  - Request vs GL: the balance in the confirmation request (population)
    against GL at the confirmation date — a pre-response tie-out.
  - Confirmed vs GL: the balance the counterparty returned (Response
    Log) against GL at the confirmation date. This drives the tracker's
    Clean / Exception status once a response is in.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

import pandas as pd

from . import config, rules
from .exception_schedule import ConsolidatedException

# ---------------------------------------------------------------------------
# Result types
# ---------------------------------------------------------------------------


@dataclass
class ReconciliationResult:
    record_reference: str
    local_currency_variance: float | None  # the variance tested against tolerance (confirmed-vs-GL if a response exists, else request-vs-GL)
    translated_variance: float | None  # local_currency_variance at the period-end rate, group currency
    fx_rate_source: str
    is_fx_only_variance: bool
    within_tolerance: bool | None
    confirmation_type: str = ""
    source_row: int | None = None
    entity: str = ""
    currency: str = ""
    population_balance: float | None = None
    gl_confirmation_date: float | None = None
    gl_period_end: float | None = None
    confirmed_balance: float | None = None
    population_variance: float | None = None
    confirmed_variance: float | None = None
    rollforward_required: bool = False
    rollforward_movement: float | None = None
    tolerance_abs_local: float | None = None
    tolerance_pct: float | None = None
    tolerance_basis: str = "greater"
    tolerance_amount: float | None = None
    rate_confirmation_date: float | None = None
    rate_period_end: float | None = None
    translated_variance_confirmation_date: float | None = None
    notes: list[str] = field(default_factory=list)


@dataclass
class IntercompanyResult:
    record_reference: str
    source_row: int
    component_a: str
    balance_a: float | None
    currency_a: str
    rate_a: float | None
    component_b: str
    balance_b: float | None
    currency_b: str
    rate_b: float | None
    nature: str
    rate_date: date | None
    translated_a: float | None
    translated_b: float | None
    variance: float | None  # group currency, both sides at the same rate date
    local_variance: float | None  # only when both sides share a currency
    tolerance_amount: float | None
    within_tolerance: bool | None
    is_fx_only_variance: bool
    likely_cause: str
    fx_rate_source: str


@dataclass
class ReconciliationBatch:
    results: list[ReconciliationResult] = field(default_factory=list)
    intercompany: list[IntercompanyResult] = field(default_factory=list)
    issues: list[ConsolidatedException] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Parsing helpers — Engagement Setup fields are free text
# ---------------------------------------------------------------------------

_AMOUNT_RE = re.compile(r"(?<![\d.])(\d[\d,]*(?:\.\d+)?)(?!\s*%)")
_PCT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*%")


def parse_tolerance(text: str, default_abs: float, default_pct: float) -> tuple[float, float, str, bool]:
    """Parse e.g. "$500 or 0.5%, whichever is greater" -> (500, 0.005,
    "greater", False). Falls back to rules.py defaults (assumed=True) if
    either number is missing, so the caller can log the assumption."""
    raw = str(text or "")
    pct_match = _PCT_RE.search(raw)
    without_pct = _PCT_RE.sub("", raw)
    abs_match = _AMOUNT_RE.search(without_pct)
    basis = "lesser" if re.search(r"lesser|lower|smaller", raw, re.IGNORECASE) else "greater"
    if not pct_match or not abs_match:
        return default_abs, default_pct, basis, True
    return float(abs_match.group(1).replace(",", "")), float(pct_match.group(1)) / 100.0, basis, False


def _parse_date(value) -> date | None:
    text = str(value or "").strip()
    if not text:
        return None
    try:
        return pd.to_datetime(text[:10]).date()
    except (ValueError, TypeError):
        return None


def _num(value) -> float | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = str(value).strip().replace(",", "")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _tolerance_amount(abs_local: float, pct: float, basis: str, base_amount: float | None) -> float:
    if basis == "absolute":
        return abs_local
    pct_amount = abs(base_amount or 0.0) * pct
    return min(abs_local, pct_amount) if basis == "lesser" else max(abs_local, pct_amount)


def _fmt(amount: float | None, currency: str = "") -> str:
    if amount is None:
        return "n/a"
    return f"{currency} {amount:,.2f}".strip()


# ---------------------------------------------------------------------------
# FX
# ---------------------------------------------------------------------------


class FxTable:
    """Rates from the optional FX Rates tab: units of group currency per 1
    unit of `currency`. The group currency itself translates at 1."""

    def __init__(self, fx_df: pd.DataFrame, group_currency: str):
        self.group_currency = (group_currency or "").strip().upper()
        self._rates: dict[tuple[str, date], tuple[float, str]] = {}
        self.unsourced: set[tuple[str, date]] = set()
        if fx_df is not None and not fx_df.empty:
            for raw in fx_df.to_dict("records"):
                ccy = str(raw.get("Currency", "")).strip().upper()
                on = _parse_date(raw.get("Rate Date"))
                rate = _num(raw.get("Rate to Group Currency"))
                source = str(raw.get("Source", "")).strip()
                if ccy and on and rate and source:
                    self._rates[(ccy, on)] = (rate, source)
                elif ccy and on and rate:
                    self.unsourced.add((ccy, on))   # Rule 4: a rate without its source is never used

    def cite(self, pairs) -> str:
        """The source of each rate actually used, e.g. 'GBP 2025-12-31: Bloomberg composite spot (illustrative)'."""
        out = []
        for ccy, on in pairs:
            c = (ccy or "").strip().upper()
            if c and c != self.group_currency and on and (c, on) in self._rates:
                out.append(f"{c} {on.isoformat()}: {self._rates[(c, on)][1]}")
        return "; ".join(dict.fromkeys(out))

    def rate(self, currency: str, on: date | None) -> float | None:
        ccy = (currency or "").strip().upper()
        if ccy == self.group_currency:
            return 1.0
        if on is None:
            return None
        hit = self._rates.get((ccy, on))
        return hit[0] if hit else None

    def source(self, currency: str, on: date | None) -> str:
        ccy = (currency or "").strip().upper()
        if ccy == self.group_currency:
            return "Group currency — no translation"
        hit = self._rates.get((ccy, on)) if on else None
        return hit[1] if hit else ""


# ---------------------------------------------------------------------------
# Bank / AR
# ---------------------------------------------------------------------------


def _gl_index(gl_df: pd.DataFrame) -> dict[tuple[str, str], dict]:
    index = {}
    for raw in gl_df.to_dict("records"):
        key = (str(raw.get("Entity/Component Name", "")).strip(), str(raw.get("Account/Customer/Matter Reference", "")).strip())
        index[key] = raw
    return index


def _find_gl_row(gl_index: dict, entity: str, reference: str, currency: str) -> dict | None:
    """Exact (entity, reference) first; then "<reference> (<CCY>)" — the
    GL extract splits a customer billed in two currencies that way."""
    return gl_index.get((entity, reference)) or gl_index.get((entity, f"{reference} ({currency})"))


def reconcile_bank_or_ar(
    tracker_row,
    gl_row: dict | None,
    *,
    tolerance: tuple[float, float, str],
    fx: FxTable,
    fx_rate_source: str,
    confirmation_date: date | None,
    period_end: date | None,
    rollforward_required: bool,
) -> tuple[ReconciliationResult, list[ConsolidatedException]]:
    issues: list[ConsolidatedException] = []
    sheet = config.SHEET_BANK if tracker_row.confirmation_type == "bank" else config.SHEET_AR
    ccy = tracker_row.currency
    result = ReconciliationResult(
        record_reference=tracker_row.record_reference,
        local_currency_variance=None,
        translated_variance=None,
        fx_rate_source=fx_rate_source,
        is_fx_only_variance=False,
        within_tolerance=None,
        confirmation_type=tracker_row.confirmation_type,
        source_row=tracker_row.source_row,
        entity=tracker_row.entity,
        currency=ccy,
        population_balance=tracker_row.balance,
        confirmed_balance=tracker_row.confirmed_balance,
        rollforward_required=rollforward_required,
    )

    def issue(tier, description):
        issues.append(ConsolidatedException(tier=tier, sheet=sheet, reference=tracker_row.record_reference,
                                            description=description, source_step="reconciliation", entity=tracker_row.entity))

    if gl_row is None:
        issue(rules.TIER_1_STRUCTURAL, "No GL/subledger row found for this record — cannot reconcile until the GL extract includes it.")
        return result, issues

    result.gl_confirmation_date = _num(gl_row.get("GL Balance as of Confirmation Date"))
    result.gl_period_end = _num(gl_row.get("GL Balance as of Period-End"))
    if result.gl_confirmation_date is None:
        issue(rules.TIER_1_STRUCTURAL, "GL balance at the confirmation date is blank — cannot reconcile.")
        return result, issues

    # Rule 1: local currency first.
    if result.population_balance is not None:
        result.population_variance = result.population_balance - result.gl_confirmation_date
    if result.confirmed_balance is not None:
        result.confirmed_variance = result.confirmed_balance - result.gl_confirmation_date
    if rollforward_required:
        if result.gl_period_end is None:
            issue(rules.TIER_1_STRUCTURAL, "Rollforward required but GL balance at period-end is blank — rollforward cannot be shown.")
        else:
            result.rollforward_movement = result.gl_period_end - result.gl_confirmation_date

    # Rule 2: rates for translation, never assumed.
    result.rate_confirmation_date = fx.rate(ccy, confirmation_date)
    result.rate_period_end = fx.rate(ccy, period_end)
    if ccy.upper() != fx.group_currency and (result.rate_confirmation_date is None or result.rate_period_end is None):
        unsourced = any((ccy.upper(), d) in fx.unsourced for d in (confirmation_date, period_end) if d)
        issue(rules.TIER_1_STRUCTURAL,
              f"No {'sourced ' if unsourced else ''}FX rate supplied for {ccy} at the confirmation date and/or period-end"
              f"{' (the FX Rates tab gives a rate with a blank Source column)' if unsourced else ''} — translated "
              "figures not produced for this record. Local-currency reconciliation is unaffected.")
    if ccy.upper() != fx.group_currency:
        result.fx_rate_source = fx.cite([(ccy, confirmation_date), (ccy, period_end)])

    # Tolerance: the absolute threshold is stated in group currency; express it in local currency.
    abs_group, pct, basis = tolerance
    rate_for_threshold = result.rate_confirmation_date or result.rate_period_end
    if ccy.upper() == fx.group_currency:
        abs_local = abs_group
    elif rate_for_threshold:
        abs_local = abs_group / rate_for_threshold
    else:
        abs_local = abs_group
        result.notes.append(f"Absolute tolerance applied at face value in {ccy} — no FX rate to convert it.")
    result.tolerance_abs_local = abs_local
    result.tolerance_pct = pct
    result.tolerance_basis = basis
    result.tolerance_amount = _tolerance_amount(abs_local, pct, basis, result.gl_confirmation_date)

    tested = result.confirmed_variance if result.confirmed_variance is not None else result.population_variance
    result.local_currency_variance = tested
    if tested is not None:
        result.within_tolerance = abs(tested) <= result.tolerance_amount + 1e-9
        if result.rate_period_end is not None:
            result.translated_variance = tested * result.rate_period_end
        if result.rate_confirmation_date is not None:
            result.translated_variance_confirmation_date = tested * result.rate_confirmation_date
        # Rule 4: local ties but the translated comparison would not — only
        # possible when the two sides are held in different currencies,
        # which the population/GL layout here does not produce. Kept
        # explicit so a future multi-currency response is labeled correctly.
        result.is_fx_only_variance = abs(tested) < 0.005 and bool(result.translated_variance) and abs(result.translated_variance) >= 0.005

    if result.population_variance is not None and abs(result.population_variance) > result.tolerance_amount + 1e-9:
        issue(rules.TIER_2_GRADUATED,
              f"Balance in the confirmation request ({_fmt(result.population_balance, ccy)}) differs from GL at the "
              f"confirmation date ({_fmt(result.gl_confirmation_date, ccy)}) by {_fmt(result.population_variance, ccy)}, "
              f"beyond tolerance of {_fmt(result.tolerance_amount, ccy)} — variance requiring investigation.")
    if result.confirmed_variance is not None and not result.within_tolerance:
        translated = f" ({_fmt(result.translated_variance, fx.group_currency)} at the period-end rate)" if ccy.upper() != fx.group_currency and result.translated_variance is not None else ""
        issue(rules.TIER_2_GRADUATED,
              f"Confirmed balance ({_fmt(result.confirmed_balance, ccy)}) differs from GL at the confirmation date by "
              f"{_fmt(result.confirmed_variance, ccy)}{translated}, beyond tolerance of {_fmt(result.tolerance_amount, ccy)} "
              "— variance requiring investigation.")
    return result, issues


# ---------------------------------------------------------------------------
# Intercompany
# ---------------------------------------------------------------------------


def reconcile_intercompany(ic_row: dict, source_row: int, *, fx: FxTable, fx_rate_source: str,
                           rate_date: date | None, tolerance: tuple[float, float, str]) -> tuple[IntercompanyResult, list[ConsolidatedException]]:
    a, b = str(ic_row.get("Component A", "")).strip(), str(ic_row.get("Component B", "")).strip()
    bal_a, bal_b = _num(ic_row.get("Component A Balance")), _num(ic_row.get("Component B Balance"))
    ccy_a, ccy_b = str(ic_row.get("Currency A", "")).strip().upper(), str(ic_row.get("Currency B", "")).strip().upper()
    reference = f"{a} / {b}"
    issues: list[ConsolidatedException] = []

    rate_a, rate_b = fx.rate(ccy_a, rate_date), fx.rate(ccy_b, rate_date)
    translated_a = bal_a * rate_a if bal_a is not None and rate_a is not None else None
    translated_b = bal_b * rate_b if bal_b is not None and rate_b is not None else None
    local_variance = bal_a - bal_b if ccy_a == ccy_b and bal_a is not None and bal_b is not None else None
    variance = translated_a - translated_b if translated_a is not None and translated_b is not None else None

    abs_group, pct, basis = tolerance
    tolerance_amount = _tolerance_amount(abs_group, pct, basis, max(abs(translated_a or 0), abs(translated_b or 0)))
    within = abs(variance) <= tolerance_amount + 1e-9 if variance is not None else None

    if variance is None:
        cause = "Not assessed — a rate is missing for one side (see Tier 1 flag)."
        issues.append(ConsolidatedException(
            tier=rules.TIER_1_STRUCTURAL, sheet=config.SHEET_INTERCOMPANY, reference=reference,
            description=f"No FX rate for {ccy_a if rate_a is None else ccy_b} at {rate_date} — both sides cannot be "
                        "compared at the same rate date. No rate is assumed.",
            source_step="reconciliation", entity=a, topic="group"))
    elif within:
        cause = "Agrees within tolerance at the same-date rate — no follow-up proposed."
    elif ccy_a == ccy_b:
        cause = "Same-currency difference — possible unrecorded item or cut-off timing between components (proposed, not concluded)."
    else:
        cause = ("Difference remains after translating both sides at the same rate date — possible unrecorded item, "
                 "invoice-recognition lag, or a booking-rate difference (proposed, not concluded).")

    is_fx_only = bool(ccy_a != ccy_b and within and local_variance is None and variance is not None and abs(variance) >= 0.005)
    if is_fx_only:
        cause = "Difference is within tolerance once both sides are at the same rate — FX translation effect, not a balance difference (proposed)."

    if variance is not None and not within:
        issues.append(ConsolidatedException(
            tier=rules.TIER_2_GRADUATED, sheet=config.SHEET_INTERCOMPANY, reference=reference,
            description=(f"{a} records {_fmt(bal_a, ccy_a)}; {b} records {_fmt(bal_b, ccy_b)}. At the {rate_date} rate the "
                         f"sides differ by {_fmt(variance, fx.group_currency)}, beyond tolerance of "
                         f"{_fmt(tolerance_amount, fx.group_currency)} — variance requiring investigation before elimination."),
            source_step="reconciliation", entity=a, topic="group"))

    return IntercompanyResult(
        record_reference=reference, source_row=source_row,
        component_a=a, balance_a=bal_a, currency_a=ccy_a, rate_a=rate_a,
        component_b=b, balance_b=bal_b, currency_b=ccy_b, rate_b=rate_b,
        nature=str(ic_row.get("Nature of Balance", "")).strip(), rate_date=rate_date,
        translated_a=translated_a, translated_b=translated_b, variance=variance, local_variance=local_variance,
        tolerance_amount=tolerance_amount, within_tolerance=within, is_fx_only_variance=is_fx_only,
        likely_cause=cause, fx_rate_source=fx.cite([(ccy_a, rate_date), (ccy_b, rate_date)]) or fx_rate_source,
    ), issues


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------


def reconcile_all(intake_result, tracking) -> ReconciliationBatch:
    batch = ReconciliationBatch()
    engagement = intake_result.engagement
    group_ccy = str(engagement.get("Group Reporting Currency", "")).strip().upper()
    fx_rate_source = str(engagement.get("FX Rate Source & Convention", "")).strip()
    fx = FxTable(intake_result.fx_rates, group_ccy)
    period_end = _parse_date(engagement.get("Period-End Date"))
    conf_dates = {"bank": _parse_date(engagement.get("Confirmation Date (Bank)")),
                  "ar": _parse_date(engagement.get("Confirmation Date (AR)"))}
    rollforward = {"bank": str(engagement.get("Rollforward Required (Bank)", "")).strip().upper().startswith("Y"),
                   "ar": str(engagement.get("Rollforward Required (AR)", "")).strip().upper().startswith("Y")}

    if not fx_rate_source:
        batch.issues.append(ConsolidatedException(
            tier=rules.TIER_1_STRUCTURAL, sheet=config.SHEET_ENGAGEMENT_SETUP, reference="FX Rate Source & Convention",
            description="FX Rate Source is blank — no translated figure can be produced (every translation must cite its source).",
            source_step="reconciliation"))
        fx = FxTable(pd.DataFrame(), group_ccy)  # group-currency items only
    if intake_result.fx_rates is None or intake_result.fx_rates.empty:
        batch.assumptions.append("No FX Rates tab supplied — translated figures produced only for group-currency items; "
                                 "every other translation is gated (Tier 1) rather than assumed.")
    else:
        batch.assumptions.append(f"FX rates taken from the workbook's FX Rates tab; rate source cited as: {fx_rate_source}")

    tolerances = {}
    for kind, field_name, d_abs, d_pct in (
        ("bank", "Variance Tolerance — Bank", rules.DEFAULT_TOLERANCES.bank_absolute, rules.DEFAULT_TOLERANCES.bank_pct),
        ("ar", "Variance Tolerance — AR", rules.DEFAULT_TOLERANCES.ar_absolute, rules.DEFAULT_TOLERANCES.ar_pct),
    ):
        abs_amt, pct, basis, assumed = parse_tolerance(engagement.get(field_name, ""), d_abs, d_pct)
        tolerances[kind] = (abs_amt, pct, basis)
        if assumed:
            batch.assumptions.append(f"{field_name} could not be parsed from Engagement Setup — defaulted to "
                                     f"{abs_amt:,.0f} {group_ccy} or {pct:.2%}, whichever is {basis}; team to confirm.")

    gl_index = _gl_index(intake_result.gl_extract)
    for row in tracking.rows:
        if row.confirmation_type not in ("bank", "ar") or row.source_row is None:
            continue
        gl_row = _find_gl_row(gl_index, row.entity, row.account_ref, row.currency)
        result, issues = reconcile_bank_or_ar(
            row, gl_row, tolerance=tolerances[row.confirmation_type], fx=fx, fx_rate_source=fx_rate_source,
            confirmation_date=conf_dates[row.confirmation_type], period_end=period_end,
            rollforward_required=rollforward[row.confirmation_type],
        )
        batch.results.append(result)
        batch.issues.extend(issues)

    ic_tolerance = (rules.DEFAULT_TOLERANCES.intercompany_absolute, rules.DEFAULT_TOLERANCES.intercompany_pct,
                    rules.INTERCOMPANY_TOLERANCE_BASIS)
    if not intake_result.intercompany.empty:
        batch.assumptions.append(
            "Intercompany tolerance: Engagement Setup has no intercompany field — default "
            + (f"{ic_tolerance[0]:,.0f} {group_ccy} absolute" if ic_tolerance[2] == "absolute"
               else f"{ic_tolerance[0]:,.0f} {group_ccy} or {ic_tolerance[1]:.0%}, whichever is {ic_tolerance[2]}")
            + " (rules.py); team to confirm.")
        batch.assumptions.append(
            "Intercompany: no component subledger rows are in the GL extract, so each side's figure is taken as reported on "
            "the Intercompany tab. Both sides are compared at the period-end rate.")
    for idx, ic_row in intake_result.intercompany.iterrows():
        result, issues = reconcile_intercompany(ic_row.to_dict(), int(idx), fx=fx, fx_rate_source=fx_rate_source,
                                                rate_date=period_end, tolerance=ic_tolerance)
        batch.intercompany.append(result)
        batch.issues.extend(issues)

    return batch


def summarize_reconciliation(batch: ReconciliationBatch) -> str:
    lines = ["Confirmation Management Agent — Reconciliation Summary (Step 7)", "=" * 63]
    with_response = [r for r in batch.results if r.confirmed_variance is not None]
    beyond = [r for r in batch.results if r.within_tolerance is False]
    lines.append(f"Bank/AR records reconciled: {len(batch.results)} ({len(with_response)} with a confirmed balance)")
    lines.append(f"  Beyond tolerance: {len(beyond)}")
    for r in beyond:
        basis = "confirmed" if r.confirmed_variance is not None else "request"
        lines.append(f"    - {r.record_reference}: {_fmt(r.local_currency_variance, r.currency)} ({basis} vs GL)")
    lines.append(f"Intercompany pairs matched: {len(batch.intercompany)}")
    for ic in batch.intercompany:
        state = "within tolerance" if ic.within_tolerance else ("not assessed" if ic.within_tolerance is None else "BEYOND tolerance")
        lines.append(f"    - {ic.record_reference} ({ic.currency_a}/{ic.currency_b}): {_fmt(ic.variance)} — {state}")
    return "\n".join(lines)
