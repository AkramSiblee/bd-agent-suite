"""Excise duty on bank balances and air tickets (Excise and Salt Act 1944 schedule) [S: PwC]."""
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

import csv
import os

from calc_common import REF, load_rates


def bank_balance_excise(balance):
    """Annual excise on the highest balance in the year (per account). Slabs to BDT 5 crore+ [V top / S-press middle]."""
    ex = load_rates()["excise"]["bank_balance"]
    if balance <= ex["exempt_up_to"]:
        return 0
    for upto, duty in ex["slabs"]:
        if upto is None or balance <= upto:
            return duty


def air_ticket_excise(route):
    t = load_rates()["excise"]["air_tickets"]
    if route not in t or route == "tag":
        raise ValueError("route must be one of domestic, saarc, other_asia, europe_us_rest")
    return t[route]



TRAVEL_ROUTES = ("air_americas_europe_africa_oceania_east_asia", "air_saarc", "air_other_countries",
                 "air_domestic", "land", "water")


def travel_tax(route, age=30, exempt=False):
    """Travel tax per passenger – Travel Tax Act 2003 s.3-4 as substituted by Finance Act 2023 [V].
    Half rate up to age 12; nil at age 5 or under and for s.4 exempt passengers (Hajj, UN, diplomats, ...)."""
    t = load_rates()["travel_tax"]
    if route not in t["bdt_per_passenger"]:
        raise ValueError("route must be one of %s" % ", ".join(TRAVEL_ROUTES))
    if exempt or age <= t["exempt_up_to_age"]:
        return 0
    amt = t["bdt_per_passenger"][route]
    return amt / 2 if age <= t["child_half_up_to_age"] else amt
