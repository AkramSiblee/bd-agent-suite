"""
Discount-rate hierarchy resolution (io-spec.md Section 1.4).

Tier 1 (rate implicit in the lease) and Tier 3 (risk-free election) are Phase 1 judgment calls --
if determinable, the extraction step derives and writes the numeric rate directly onto
`lease_record.discount_rate.rate`. This module's job is narrower and fully deterministic:

- Trust an already-supplied rate (Tier 1 or Tier 3) rather than re-deriving it.
- Resolve Tier 2 (IBR) by currency + lease term against the client-supplied rate table when
  Phase 1 left `rate` unset for an `ibr` tier.
- Never silently substitute a different tier or default to a nearby band -- a lease with no
  resolvable rate gets a structural flag, per the "explicit over silent" principle.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .schema import DiscountRateInfo, Flag, LeaseRecord


@dataclass
class RateBand:
    currency: str
    lo_years: float
    hi_years: float
    rate: float
    source: str


@dataclass
class ResolvedRate:
    rate: Optional[float]
    tier: str
    source: str
    flags: list[Flag] = field(default_factory=list)


def parse_term_band(band_label: str) -> tuple[float, float]:
    """'3-5 years' -> (3.0, 5.0). '0-3 years' -> (0.0, 3.0)."""
    core = band_label.lower().replace("years", "").replace("year", "").strip()
    lo_s, hi_s = core.split("-")
    return float(lo_s.strip()), float(hi_s.strip())


def lookup_band_rate(bands: list[RateBand], currency: str, term_years: float) -> Optional[RateBand]:
    candidates = [b for b in bands if b.currency == currency and b.lo_years < term_years <= b.hi_years]
    if not candidates:
        # exact-zero-term edge case: a lease with term_years == 0 falls in the lowest band's lo bound
        candidates = [b for b in bands if b.currency == currency and term_years == 0 and b.lo_years == 0]
    if not candidates:
        return None
    # narrowest band wins if bands overlap (shouldn't normally happen with a clean table)
    return min(candidates, key=lambda b: b.hi_years - b.lo_years)


def effective_term_years(record: LeaseRecord) -> Optional[float]:
    """Lease term used for the discount-rate term band: base term plus any renewal option
    concluded reasonably certain (Step 5 economic-penalty analysis already resolved this in
    Phase 1 -- this function does not re-run that judgment)."""
    if record.base_term_months is None:
        return None
    months = record.base_term_months
    for opt in record.options:
        if opt.option_type == "renewal" and opt.analysis and opt.analysis.conclusion == "reasonably_certain":
            months += opt.term_months or 0
    return months / 12.0


def resolve_discount_rate(
    record: LeaseRecord,
    ibr_bands: list[RateBand],
    risk_free_bands: list[RateBand],
) -> ResolvedRate:
    dr: Optional[DiscountRateInfo] = record.discount_rate
    flags: list[Flag] = []

    if dr is None:
        return ResolvedRate(
            rate=None, tier="none", source="none",
            flags=[Flag(code="NO_DISCOUNT_RATE",
                         description=f"{record.contract_id}: no discount-rate information supplied at all.")],
        )

    if dr.tier == "implicit":
        if dr.rate is None:
            flags.append(Flag(
                code="IMPLICIT_RATE_NOT_QUANTIFIED",
                description=f"{record.contract_id}: tier marked 'implicit' but no numeric rate was recorded "
                            f"during extraction.",
            ))
            return ResolvedRate(rate=None, tier="implicit", source="unresolved", flags=flags)
        return ResolvedRate(rate=dr.rate, tier="implicit", source=dr.reasoning, flags=flags)

    if dr.tier == "risk_free":
        if dr.rate is not None:
            return ResolvedRate(rate=dr.rate, tier="risk_free", source=dr.reasoning, flags=flags)
        term_years = effective_term_years(record)
        if term_years is None:
            flags.append(Flag(code="NO_LEASE_TERM_FOR_RATE_LOOKUP",
                               description=f"{record.contract_id}: cannot resolve a risk-free rate without a "
                                           f"lease term."))
            return ResolvedRate(rate=None, tier="risk_free", source="unresolved", flags=flags)
        band = lookup_band_rate(risk_free_bands, record.functional_currency, term_years)
        if band is None:
            flags.append(Flag(
                code="NO_RISK_FREE_BAND",
                description=f"{record.contract_id}: no risk-free rate band for "
                            f"{record.functional_currency} at {term_years:.1f} years.",
            ))
            return ResolvedRate(rate=None, tier="risk_free", source="unresolved", flags=flags)
        return ResolvedRate(rate=band.rate, tier="risk_free", source=band.source, flags=flags)

    if dr.tier == "ibr":
        if dr.rate is not None:
            return ResolvedRate(rate=dr.rate, tier="ibr", source=dr.reasoning, flags=flags)
        term_years = effective_term_years(record)
        if term_years is None:
            flags.append(Flag(code="NO_LEASE_TERM_FOR_RATE_LOOKUP",
                               description=f"{record.contract_id}: cannot resolve an IBR without a lease term."))
            return ResolvedRate(rate=None, tier="ibr", source="unresolved", flags=flags)
        band = lookup_band_rate(ibr_bands, record.functional_currency, term_years)
        if band is None:
            flags.append(Flag(
                code="NO_IBR_BAND",
                description=f"{record.contract_id}: no IBR band covers {record.functional_currency} at "
                            f"{term_years:.1f} years -- rate table is incomplete for this lease.",
            ))
            return ResolvedRate(rate=None, tier="ibr", source="unresolved", flags=flags)
        return ResolvedRate(rate=band.rate, tier="ibr", source=band.source, flags=flags)

    flags.append(Flag(code="UNKNOWN_RATE_TIER", description=f"{record.contract_id}: unrecognized tier '{dr.tier}'."))
    return ResolvedRate(rate=None, tier=dr.tier, source="unresolved", flags=flags)
