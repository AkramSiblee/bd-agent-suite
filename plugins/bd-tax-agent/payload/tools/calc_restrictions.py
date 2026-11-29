"""Business restrictions – sector lists, import controls, competition penalties, land ceiling.

Sources read 12 Nov 2026 [V]:
- National Industrial Policy 2022 (জাতীয় শিল্পনীতি ২০২২), Bangladesh Gazette Extraordinary 29 Sep 2022,
  Ministry of Industries notification of 25 Sep 2022: paras 3.2.14-3.2.15; Appendix 6 (reserved, 4
  items) and Appendix 7 (controlled, 22 items).
- Import Policy Order 2026-2029 (আমদানি নীতি আদেশ ২০২৬-২০২৯), SRO 308-Law/2026 of 23 Aug 2026 under the
  Imports and Exports (Control) Act 1950 s.3(1), consolidated to 24 Sep 2026: para 3, para 31(2),
  para 32, Appendix 1 Part Ka (controlled) and Part Kha (prohibited, 28 items).
- Competition Act 2012 (প্রতিযোগিতা আইন, ২০১২; bdlaws act-1098): ss.15, 16, 20, 21, 22, 29.
- Land Reform Act 2023 (ভূমি সংস্কার আইন, ২০২৩; act-1455): s.4 (60 standard-bigha ceiling on
  agricultural land; 1 standard bigha = 33 decimals), s.5 (benami transactions).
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
import re

RESERVED = [
    "Arms, ammunition and other defence equipment and machinery",
    "Nuclear power",
    "Security printing and minting",
    "Forestation and mechanised extraction within the boundary of reserved forests",
]

CONTROLLED = [
    "Deep-sea fishing by mechanised trawlers",
    "Private-sector bank / financial institution",
    "Private-sector insurance company",
    "Private-sector power generation, transmission and distribution",
    "Natural gas / oil exploration, extraction and supply",
    "Coal exploration, extraction and supply",
    "Other natural mineral exploration, extraction and supply",
    "Large infrastructure (flyover, elevated expressway, monorail, economic zone, ICD/container freight station, etc.)",
    "Crude oil refinery (as fuel) / used lube oil recycling or refining",
    "Medium and large industries using domestic natural gas / condensate / other minerals as raw material",
    "Telecommunication services (mobile/cellular and land phone)",
    "Satellite channel",
    "Cargo / passenger airline",
    "Sea-going shipping",
    "Sea port / deep-sea port",
    "VoIP and IP telephone",
    "Industries dependent on heavy minerals extracted from beach sand",
    "Explosives (including flammable solids, oxidisers, toxic substances) manufacturing",
    "Acid manufacturing",
    "Chemical fertiliser manufacturing",
    "Industrial sludge and fertiliser or any material made from sludge",
    "Stone crusher",
]

KEYWORDS_RESERVED = {"arms": 0, "ammunition": 0, "defence": 0, "military": 0, "nuclear": 1,
                     "security printing": 2, "mint": 2, "currency printing": 2, "reserved forest": 3}
KEYWORDS_CONTROLLED = {
    "trawler": 0, "deep sea fishing": 0, "deep-sea fishing": 0, "bank": 1, "financial institution": 1,
    "nbfi": 1, "leasing": 1, "insurance": 2, "power": 3, "electricity": 3, "gas": 4, "oil exploration": 4,
    "coal": 5, "mining": 6, "mineral": 6, "flyover": 7, "expressway": 7, "monorail": 7,
    "economic zone developer": 7, "icd": 7, "container depot": 7, "refinery": 8, "lube oil": 8,
    "telecom": 10, "mobile operator": 10, "satellite": 11, "tv channel": 11, "airline": 12,
    "aviation": 12, "shipping": 13, "port": 14, "voip": 15, "ip telephone": 15, "beach sand": 16,
    "explosive": 17, "acid": 18, "fertiliser": 19, "fertilizer": 19, "sludge": 20, "stone crush": 21,
}


def sector_check(activity):
    """Screen an activity against Industrial Policy 2022 Appendix 6 (reserved) and 7 (controlled).
    Keyword match only – a hit means 'read the list and the sector law', a miss is not clearance."""
    a = activity.lower()

    def hit(k):
        return re.search(r"\b" + re.escape(k) + r"(?:s|es)?\b", a) is not None

    for k, i in KEYWORDS_RESERVED.items():
        if hit(k):
            return {"status": "reserved", "item": RESERVED[i],
                    "note": "reserved for public investment for national security (para 3.2.14)"}
    for k, i in KEYWORDS_CONTROLLED.items():
        if hit(k):
            return {"status": "controlled", "item": CONTROLLED[i],
                    "note": "private sector allowed only with the relevant ministry/regulator approval or NOC "
                            "(para 3.2.15.1)"}
    return {"status": "open", "item": None,
            "note": "not on the reserved/controlled lists; sector licences may still apply"}


PROHIBITED_IMPORT_KEYWORDS = [
    ("map", "maps/charts/globes not showing Bangladesh's boundary per the Survey Department"),
    ("horror comic", "horror comics, obscene or subversive literature and media"),
    ("used computer", "reconditioned office equipment, used computers and used electronics"),
    ("used electronic", "reconditioned office equipment, used computers and used electronics"),
    ("photocopier", "reconditioned office equipment (photocopier, typewriter, telex, phone, fax)"),
    ("pork", "live swine and all swine products (unless the Order provides otherwise)"),
    ("swine", "live swine and all swine products (unless the Order provides otherwise)"),
    ("sludge", "industrial sludge and fertiliser or material made from it"),
    ("waste", "all kinds of waste (unless the Order provides otherwise)"),
    ("horn", "horns above the Noise Pollution (Control) Rules 2025 level"),
    ("ddt", "POPs pesticides/chemicals under the Stockholm Convention"),
    ("pcb", "POPs pesticides/chemicals under the Stockholm Convention"),
    ("casino", "gambling / casino equipment"),
    ("poppy", "raw poppy seed (HS 12.07)"),
    ("cannabis", "ganja / bhang (HS 12.11)"),
    ("cyclamate", "sodium cyclamate (HS 29.29)"),
    ("polythene bag", "polypropylene / polyethylene bags (HS 39.23, 63.05)"),
    ("polyethylene bag", "polypropylene / polyethylene bags (HS 39.23, 63.05)"),
    ("two-stroke", "two-stroke three-wheelers and their chassis"),
    ("gas syringe", "gas syringes (HS 90.18)"),
    ("used motorcycle", "used / second-hand motorcycles"),
    ("meat and bone meal", "meat and bone meal (MBM) in any form (HS 23.01)"),
    ("used electric vehicle", "all used electric vehicles"),
    ("used ev", "all used electric vehicles"),
    ("gill net", "all gill nets (current nets)"),
    ("current net", "all gill nets (current nets)"),
]


def import_check(goods):
    """Screen goods against Import Policy Order 2026-29 Appendix 1 Part Kha (prohibited) by keyword.
    A miss is not clearance: check Part Ka (controlled) and the HS code."""
    g = goods.lower()
    for k, item in PROHIBITED_IMPORT_KEYWORDS:
        if k in g:
            return {"status": "prohibited", "item": item}
    return {"status": "not_on_prohibited_keyword_list",
            "note": "check Appendix 1 Part Ka (controlled) and paras 24-33 of the Order"}


def used_machinery_importable(kind, age_years):
    """Import Policy Order 2026-29 para 31(2) and para 32 age limits."""
    limits = {"plant_machinery": 10, "cargo_passenger_ship": 15, "midwater_trawler": 5,
              "longline_purse_seine_trawler": 20, "hydraulic_crane": 5, "reconditioned_generator": 5,
              "car": 5, "truck": 5}
    if kind == "electric_vehicle":
        return {"ok": False, "limit": 0, "note": "used EVs cannot be imported (para 32(1))"}
    lim = limits[kind]
    note = ""
    if kind in ("plant_machinery",):
        note = "pre-shipment certificate of minimum 10-year remaining economic life with the bill of lading"
    return {"ok": age_years <= lim, "limit": lim, "note": note}


def competition_penalty_cap(avg_turnover_3y, cartel_profit=None):
    """Competition Act 2012 s.20: anti-competitive agreement / abuse of dominance – up to 10% of the
    average turnover of the last 3 financial years. Cartel (s.15) – 3x the profit from the agreement
    or 10% of average turnover, whichever is higher. Plus up to BDT 1 lakh per day of non-payment."""
    cap = 0.10 * avg_turnover_3y
    if cartel_profit is not None:
        cap = max(3 * cartel_profit, cap)
    return {"max_penalty": cap, "daily_default_fine_max": 100_000,
            "review_deposit_10pct": 0.10, "appeal_deposit_25pct": 0.25}


STANDARD_BIGHA_DECIMALS = 33
AGRI_CEILING_BIGHA = 60


def agricultural_land_ceiling(current_decimals, proposed_decimals, exempt_use=False):
    """Land Reform Act 2023 s.4: an owner or family may not acquire agricultural land beyond 60 standard
    bighas (1,980 decimals). Exemptions (with Government approval, by rules) include land for an
    industry's own raw materials, 100% export-oriented agro-processing, industrial set-up or expansion
    and tea/coffee/rubber/fruit gardens."""
    ceiling = AGRI_CEILING_BIGHA * STANDARD_BIGHA_DECIMALS
    after = current_decimals + proposed_decimals
    return {"ceiling_decimals": ceiling, "after": after,
            "ok": exempt_use or after <= ceiling,
            "excess": 0 if exempt_use else max(0, after - ceiling)}


def ipo_valid_until():
    """IPO 2026-29 runs to 31 Dec 2029 and continues until a new order is issued (para 1(3))."""
    return _dt.date(2029, 12, 31)


# Sector ownership caps (business_restrictions.md §1.6). Tags: V = statute read; S = press/office.
OWNERSHIP_RULES = {
    "bank": {"per_holder_cap_pct": 10, "approval_above_pct": 5, "foreign_cap_pct": None,
             "rule": "Bank Company Act s.14A (max 10% per person/company/family, direct or indirect); "
                     "s.14B (>5% needs Bangladesh Bank prior approval); s.31 licence", "tag": "V"},
    "finance_company": {"per_holder_cap_pct": 15, "approval_above_pct": None, "foreign_cap_pct": "set by Bangladesh Bank",
                        "rule": "Finance Company Act 2023 s.10(1)", "tag": "V"},
    "insurance": {"per_holder_cap_pct": None, "approval_above_pct": None, "foreign_cap_pct": "set by Government",
                  "rule": "Insurance Act 2010 s.22 (foreign sponsor limit by Government) [verify #49]", "tag": "V"},
    "telecom_access": {"foreign_cap_pct": 85, "rule": "Telecom Network and Licensing Policy 2025 (press) [verify #50]", "tag": "S"},
    "telecom_infrastructure": {"foreign_cap_pct": 65, "rule": "Telecom Network and Licensing Policy 2025 (press) [verify #50]", "tag": "S"},
    "telecom_international": {"foreign_cap_pct": 49, "rule": "Telecom Network and Licensing Policy 2025 (press) [verify #50]", "tag": "S"},
    "shipping": {"min_citizen_pct_exclusive": 50, "foreign_cap_pct": 50, "foreign_cap_exclusive": True,
                 "rule": "Merchant Shipping Ordinance 1983 s.2(3): >50% shares/votes by citizens, majority of directors and "
                         "chairman or MD citizens", "tag": "V"},
    "newspaper": {"foreign_cap_pct": 0, "rule": "Printing Presses and Publications Act 1973 s.12: proprietor, printer, "
                                                "publisher must be citizens", "tag": "V"},
    "airline_gsa": {"foreign_cap_pct": 0, "rule": "Civil Aviation Act 2017 s.9(4): foreign operator's GSA 100% owned by "
                                                  "Bangladeshi citizens (or own office, 2026 Ordinance)", "tag": "V"},
    "power": {"foreign_cap_pct": 100, "rule": "No ownership cap in Electricity Act 2018; licence needed", "tag": "V"},
    "pharmaceutical": {"foreign_cap_pct": 100, "rule": "No ownership cap; DGDA licence and product registration", "tag": "V"},
}


def ownership_rule(sector):
    """Return the ownership rule for a sector key in OWNERSHIP_RULES (KeyError if not covered)."""
    return OWNERSHIP_RULES[sector]


def bank_shareholding_check(pct):
    """Bank Company Act ss.14A-14B: >10% prohibited; >5% needs Bangladesh Bank prior approval."""
    return {"allowed": pct <= 10, "needs_bb_approval": 5 < pct <= 10}


def finance_company_shareholding_check(pct, foreign_limit_pct=None):
    """Finance Company Act 2023 s.10(1): >15% per person/related party/family prohibited; the foreign
    limit is whatever Bangladesh Bank sets (pass it if known)."""
    ok = pct <= 15 and (foreign_limit_pct is None or pct <= foreign_limit_pct)
    return {"allowed": ok, "per_holder_cap_pct": 15}
