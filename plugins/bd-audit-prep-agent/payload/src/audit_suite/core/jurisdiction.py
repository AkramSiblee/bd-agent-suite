"""One jurisdiction per engagement: check the Risk Assessment input against Engagement_Settings.xlsx.

The engagement's country, reporting framework and auditing standards are recorded in the binder's
settings (Input/08_Audit_Prep_Binder/Engagement_Settings.xlsx) and again in the risk-assessment
input workbook's Engagement Info tab. The knowledge base and every judgment step rely on them, so
they must agree. This module compares them. It never picks one: a disagreement goes to the
engagement team as a decision.

    python -m audit_suite.core.jurisdiction [--home ENGAGEMENT] [--out FILE]

writes the comparison as JSON (default: Working/01_Risk_Assessment/jurisdiction_check.json).
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from audit_suite.core.paths import input_dir, suite_home, working_dir

# Country names as clients write them -> the 2-letter codes Engagement_Settings uses.
COUNTRIES = {
    "canada": "CA", "united states": "US", "usa": "US", "u.s.": "US", "united kingdom": "GB", "uk": "GB",
    "england": "GB", "scotland": "GB", "wales": "GB", "mexico": "MX", "australia": "AU", "new zealand": "NZ",
    "india": "IN", "ireland": "IE", "south africa": "ZA", "singapore": "SG", "hong kong": "HK",
    "united arab emirates": "AE", "uae": "AE", "saudi arabia": "SA", "bangladesh": "BD", "pakistan": "PK",
    "people's republic of bangladesh": "BD", "dhaka": "BD", "chattogram": "BD", "chittagong": "BD",
}
# Reporting frameworks named in free text -> the category Engagement_Settings uses.
# Order matters: the more specific name first.
FRAMEWORKS = [
    ("ifrs for smes", "IFRS-for-SMEs"), ("ifrs-for-smes", "IFRS-for-SMEs"), ("ifrs", "IFRS"),
    ("us gaap", "US-GAAP"), ("us-gaap", "US-GAAP"), ("u.s. gaap", "US-GAAP"),
    ("aspe", "Local-GAAP"), ("psas", "Local-GAAP"), ("frs 102", "Local-GAAP"), ("frs 105", "Local-GAAP"),
    ("ipsas", "Local-GAAP"), ("local gaap", "Local-GAAP"),
    # Bangladesh: IFRS as adopted (formerly numbered BFRS / BAS by ICAB) is IFRS for this check.
    ("bfrs", "IFRS"), ("bas", "IFRS"),
]
AUDITING = [("pcaob", "US-PCAOB"), ("gaas", "US-GAAS"), ("au-c", "US-GAAS"), ("cas", "CAS"),
            ("isa (uk)", "ISA (UK)"), ("isa", "ISA"),
            ("bsa", "ISA")]   # Bangladesh Standards on Auditing (ICAB's adoption of the ISAs)


def _first(text: str, table) -> str | None:
    """The first entry whose name appears as a whole word ('cas' must not match 'Cascade')."""
    t = text.lower()
    for needle, value in (table.items() if isinstance(table, dict) else table):
        if re.search(r"(?<![a-z])" + re.escape(needle) + r"(?![a-z])", t):
            return value
    return None


def settings_jurisdiction(home: Path) -> dict | None:
    """Country, auditing standards and framework from the binder's engagement settings, if any."""
    folder = input_dir("audit_prep", home)
    xlsx, yml = folder / "Engagement_Settings.xlsx", folder / "engagement_config.yaml"
    if xlsx.is_file():
        from audit_suite.audit_prep.engagement_settings import read_settings_workbook
        try:
            raw = read_settings_workbook(xlsx)
        except Exception as e:  # an incomplete workbook is reported, not crashed on
            return {"source": xlsx.name, "error": str(e)}
        source = xlsx.name
    elif yml.is_file():
        import yaml
        raw = yaml.safe_load(yml.read_text(encoding="utf-8")) or {}
        source = yml.name
    else:
        return None
    return {"source": f"Input/08_Audit_Prep_Binder/{source}",
            "client": raw.get("client_name"),
            "country": str(raw.get("jurisdiction_country") or "").upper() or None,
            "auditing": raw.get("local_standards_variant") or raw.get("standards_framework"),
            "framework": raw.get("accounting_framework")}


def risk_jurisdiction(home: Path) -> dict | None:
    """The same facts as written in the risk-assessment input workbook's Engagement Info tab."""
    import openpyxl
    for book in sorted(input_dir("risk_memo", home).glob("*.xlsx")):
        if book.name.startswith("~$"):
            continue
        wb = openpyxl.load_workbook(book, read_only=True, data_only=True)
        if "Engagement Info" not in wb.sheetnames:
            continue
        fields = {str(r[0]).strip(): str(r[1]).strip() for r in wb["Engagement Info"].iter_rows(values_only=True)
                  if r and r[0] and len(r) > 1 and r[1] not in (None, "")}
        juris, frame = fields.get("Group auditor jurisdiction", ""), fields.get("Reporting framework", "")
        return {"source": f"Input/01_Risk_Assessment/{book.name}", "client": fields.get("Client legal name"),
                "country_text": juris or None, "framework_text": frame or None,
                "country": _first(juris, COUNTRIES), "framework": _first(frame, FRAMEWORKS),
                "auditing": _first(juris, AUDITING)}
    return None


def check(home: Path | None = None) -> dict:
    """Compare the two. status: match | mismatch | incomplete | settings_missing | risk_input_missing."""
    home = Path(home or suite_home())
    s, r = settings_jurisdiction(home), risk_jurisdiction(home)
    out = {"settings": s, "risk_input": r, "differences": [], "notes": []}
    if r is None:
        out["status"] = "risk_input_missing"
        return out
    if s is None:
        out["status"] = "settings_missing"
        out["notes"].append("No Engagement_Settings.xlsx: the risk workbook's Engagement Info is the only record of "
                            "the jurisdiction. Add the settings so every module uses the same one.")
        return out
    if s.get("error"):
        out["status"] = "incomplete"
        out["notes"].append(f"Engagement settings could not be read: {s['error']}")
        return out
    if s.get("client") and r.get("client") and s["client"].strip().lower() != r["client"].strip().lower():
        out["differences"].append(f"Client: settings name '{s['client']}', risk workbook names '{r['client']}'.")
    if r.get("country") and s.get("country") and r["country"] != s["country"]:
        out["differences"].append(f"Country: settings say {s['country']}, risk workbook says "
                                  f"'{r['country_text']}' ({r['country']}).")
    elif not r.get("country"):
        out["notes"].append("Could not read a country from the risk workbook's 'Group auditor jurisdiction'.")
    if r.get("framework") and s.get("framework") and r["framework"] != s["framework"]:
        out["differences"].append(f"Reporting framework: settings say {s['framework']}, risk workbook says "
                                  f"'{r['framework_text']}'.")
    elif r.get("framework") == "Local-GAAP" and s.get("framework") == "Local-GAAP":
        out["notes"].append(f"Both name a local framework; confirm it is '{r['framework_text']}'.")
    if r.get("auditing") and s.get("auditing") and r["auditing"].lower() not in str(s["auditing"]).lower():
        out["notes"].append(f"Auditing standards labelled differently: settings '{s['auditing']}', risk workbook "
                            f"'{r['auditing']}'. Confirm which label the memo should cite.")
    out["status"] = "mismatch" if out["differences"] else "match"
    return out


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Check the risk-assessment jurisdiction against Engagement_Settings.xlsx.")
    p.add_argument("--home", type=Path, default=None)
    p.add_argument("--out", type=Path, default=None)
    a = p.parse_args(argv)
    home = Path(a.home or suite_home())
    result = check(home)
    out = a.out or working_dir("risk_memo", home) / "jurisdiction_check.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print(f"Jurisdiction check: {result['status'].upper()}")
    for d in result["differences"]:
        print(f"  DIFFERENCE  {d}")
    for n in result["notes"]:
        print(f"  NOTE        {n}")
    print(f"Wrote {out}")
    return 0     # a mismatch is a decision for the team, reported in the plan, not a failed step


if __name__ == "__main__":
    raise SystemExit(main())
