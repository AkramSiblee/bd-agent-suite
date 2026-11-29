"""Customs duty stack: CD + RD + SD + VAT + AIT + AT and total tax incidence (TTI).

Cascade [S: PwC WWTS Other taxes]: AV = CIF*(1+landing); CD, RD on AV; SD on AV+CD+RD;
VAT on AV+CD+RD+SD; AIT on AV; AT on AV+CD+RD+SD (VAT excluded unless at_includes_vat) [verify base].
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
            bd_licence.require("bd-tax-agent")
            return
    _s.stderr.write("LICENCE: the BD Agent Suite licence check is missing. Reinstall the agent.\n")
    raise SystemExit(3)


_bd_licence_check()
del _bd_licence_check
# --- end of licence check ---

from calc_common import load_rates, round2


def duty_stack(cif, cd=0.0, rd=0.0, sd=0.0, vat=None, ait=None, at=None, landing=None, at_includes_vat=False):
    c = load_rates()["customs_stack"]
    vat = c["vat"] if vat is None else vat
    ait = c["ait"] if ait is None else ait
    at = c["at"] if at is None else at
    landing = c["landing_charge"] if landing is None else landing
    av = cif * (1 + landing)
    cd_amt = av * cd
    rd_amt = av * rd
    sd_amt = (av + cd_amt + rd_amt) * sd
    vat_base = av + cd_amt + rd_amt + sd_amt
    vat_amt = vat_base * vat
    ait_amt = av * ait
    at_base = vat_base + (vat_amt if at_includes_vat else 0.0)
    at_amt = at_base * at
    total = cd_amt + rd_amt + sd_amt + vat_amt + ait_amt + at_amt
    return {
        "assessable_value": round2(av), "cd": round2(cd_amt), "rd": round2(rd_amt), "sd": round2(sd_amt),
        "vat": round2(vat_amt), "ait": round2(ait_amt), "at": round2(at_amt),
        "total_taxes": round2(total), "tti": round(total / av, 4) if av else 0.0,
        "landed_cost": round2(av + total),
        "recoverable_vat_note": "VAT and AT may be creditable to a VAT-registered importer; AIT is an income-tax credit [verify]",
    }


# Customs (De Minimis) Rules 2019 r.4(1)(a)-(b): BDT 2,000 raised to BDT 4,000 by SRO 228-Law/2025/50/Customs
# (29 May 2025, effective 2 Jun 2025) [V]. Reading (a) = consignment value, (b) = duty and taxes, both limits
# applying, and the non-commercial condition, from the Bangladesh Customs hub [V]; joint application [verify].
DE_MINIMIS = [("2025-06-02", 4000.0), ("2019-01-01", 2000.0)]


def de_minimis(value, duties_and_taxes, date="2026-07-01", commercial=False):
    """Whether a consignment enters free of duty and taxes under the De Minimis Rules 2019."""
    limit = next(lim for start, lim in DE_MINIMIS if date >= start)
    applies = (not commercial) and value <= limit and duties_and_taxes <= limit
    return {"limit": limit, "applies": applies,
            "tag": "[V] SRO 228/2025; joint value-and-duty test [verify]",
            "note": "Commercial consignments do not qualify." if commercial else ""}
