"""Commercial disputes, enforcement and insolvency – deadlines and thresholds.

Sources (bdlaws, read 12 Nov 2026) [V]:
- Arbitration Act 2001 (act-850): s.3 (applies to arbitrations seated in Bangladesh; ss.45-47 to foreign
  awards), s.7A interim measures (High Court Division for international commercial arbitration),
  s.42 set-aside application within 60 days of receiving the award, s.44 enforcement as a decree,
  s.45-46 foreign awards (New York Convention grounds), s.48 appeals.
- Commercial Courts Act 2026 (Act 23 of 2026, 10 Apr 2026, act-1652): s.6(2) appeal to HCD within 60 days;
  s.7 pre-suit mediation where rules exist; s.9(5) max 3 adjournments; s.9(6) final hearing within 90 days;
  s.10 summary judgment hearing within 15 days.
- Artha Rin Adalat Ain 2003 (act-901): s.12 sale of pledged/lien security before suit; s.22 mediation;
  s.34 civil detention up to 6 months; s.41 appeal – decree > BDT 50 lakh to HCD in 60 days, otherwise
  District Judge in 30 days, 50% deposit (less 10% already deposited under s.19(3)); FI plaintiff exempt.
- Bankruptcy Act 1997 (act-812): s.4 District Judge; s.12(1) creditor petition needs debt >= BDT 5 lakh
  and an act of bankruptcy within 1 year.
- Companies Act 1994 (act-788): s.241 grounds for winding up by the court; s.242 deemed inability to pay –
  debt over BDT 5,000 unpaid 3 weeks after a written demand; s.245 who may petition.
- Negotiable Instruments (Amendment) Act 2026 (act-1694): s.141(c) – cheque over BDT 5 lakh tried by the
  Joint Sessions Judge, otherwise by a Magistrate.
- CPC s.44A: decrees of superior courts of notified reciprocating territories executed by District Court.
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

import datetime as _dt

LAKH = 100_000


def _date(d):
    return d if isinstance(d, _dt.date) else _dt.date.fromisoformat(str(d))


def award_set_aside_deadline(award_received):
    """Arbitration Act s.42: apply within 60 days of receiving the award (District Judge for domestic,
    High Court Division for international commercial arbitration seated in Bangladesh)."""
    return _date(award_received) + _dt.timedelta(days=60)


def arbitration_forum(international, seated_in_bangladesh=True):
    if not seated_in_bangladesh:
        return "Foreign award: enforce under ss.45-46 as a decree (District Judge court) [verify forum]"
    return ("High Court Division (s.7A interim; s.42(2) set-aside)" if international
            else "District Judge court (s.7A interim; s.42(1) set-aside)")


def commercial_court_appeal_deadline(judgment_date):
    """Commercial Courts Act 2026 s.6(2): appeal or revision to HCD within 60 days."""
    return _date(judgment_date) + _dt.timedelta(days=60)


def artha_rin_appeal(decree_amount, already_deposited_10pct=False, appellant_is_fi=False):
    """Artha Rin Adalat Ain s.41: forum, time and deposit for a defendant's appeal."""
    forum, days = (("High Court Division", 60) if decree_amount > 50 * LAKH
                   else ("District Judge", 30))
    if appellant_is_fi:
        deposit = 0
    else:
        deposit = 0.5 * decree_amount - (0.10 * decree_amount if already_deposited_10pct else 0)
    return {"forum": forum, "days": days, "deposit": deposit}


def company_statutory_demand(debt, demand_served):
    """Companies Act s.242(1)(a): a debt over BDT 5,000 unpaid (or unsecured to the creditor's
    satisfaction) 3 weeks after a written demand at the registered office -> deemed unable to pay."""
    ok = debt > 5_000
    return {"eligible": ok,
            "deemed_unable_to_pay_from": _date(demand_served) + _dt.timedelta(weeks=3) if ok else None}


def bankruptcy_creditor_petition(debt, act_of_bankruptcy_date, petition_date):
    """Bankruptcy Act s.12(1): debt (alone or joint creditors) >= BDT 5 lakh and an act of bankruptcy
    within the year before the petition."""
    a, p = _date(act_of_bankruptcy_date), _date(petition_date)
    within = (p - a).days <= 365 and p >= a
    return {"eligible": debt >= 5 * LAKH and within, "debt_ok": debt >= 5 * LAKH, "within_1_year": within}


def cheque_case_court(face_value):
    """NI Act s.141(c) as substituted 2026: > BDT 5 lakh -> (Metropolitan) Joint Sessions Judge."""
    return "Joint Sessions Judge" if face_value > 5 * LAKH else "Magistrate (first class / Metropolitan)"
