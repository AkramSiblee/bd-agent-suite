"""RJSC filings for a corporate transaction: the deadline list and fees, built on calc_company_law.

Functions
- corpfile_events(transaction)                      -> RJSC events a transaction triggers
- corpfile_deadlines(transaction, event_date, ...)  -> [{filing, form, section, due, source}]
- corpfile_fees(transaction, company_type, authorised_capital=None, transfer_price=None, documents=None)

Deadlines are the Companies Act 1994 periods in calc_company_law.DEADLINES [V]; AGM dates use
calc_company_law.agm_deadline [V]. Fees: RJSC fee pages (26 Jul 2023) [V-office]; stamp duty on share transfers
1.5% (Stamp Act Sch. I via calc_land) [V]. Fees on capital increases are [verify].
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

import calc_company_law as cl
import calc_land as _land

TRANSACTIONS = {
    "incorporation_private": ["registered_office", "director_consent", "director_particulars", "first_agm"],
    "incorporation_public": ["registered_office", "director_consent", "director_particulars", "first_agm"],
    "incorporation_opc": ["registered_office", "director_consent", "director_particulars", "opc_accounts"],
    "allotment": ["allotment", "share_certificates"],
    "share_transfer": ["share_certificates", "refusal_of_transfer"],
    "director_appointment": ["director_consent", "director_particulars"],
    "director_resignation": ["director_particulars"],
    "special_resolution": ["special_resolution"],
    "authorised_capital_increase": ["authorised_capital_increase"],
    "registered_office_change": ["registered_office"],
    "agm_annual": ["annual_return_after_agm", "accounts_after_agm", "auditor_acceptance"],
}
LABELS = {
    "incorporation_private": "incorporation of a private limited company",
    "incorporation_public": "incorporation of a public limited company",
    "incorporation_opc": "incorporation of a one person company",
    "allotment": "allotment of shares", "share_transfer": "transfer of shares",
    "director_appointment": "appointment of a director", "director_resignation": "resignation of a director",
    "special_resolution": "special resolution", "authorised_capital_increase": "increase of authorised capital",
    "registered_office_change": "change of registered office", "agm_annual": "AGM and annual filings",
}


def corpfile_events(transaction):
    if transaction not in TRANSACTIONS:
        raise ValueError("transaction must be one of %s" % sorted(TRANSACTIONS))
    return list(TRANSACTIONS[transaction])


def _date(d):
    return cl._date(d) if d is not None else None


def corpfile_deadlines(transaction, event_date, incorporation_date=None, financial_year_end=None):
    """event_date: the date of the transaction (incorporation, allotment, appointment, resolution, AGM ...).
    For first_agm the incorporation date is the event date; opc_accounts needs financial_year_end."""
    ev = _date(event_date)
    out = []
    for e in corpfile_events(transaction):
        if e == "first_agm":
            r = cl.agm_deadline(incorporation_date or ev)
            out.append({"filing": "First annual general meeting", "form": "-", "section": "s.81(1)",
                        "due": r["latest"].isoformat(), "source": "calc_company_law.agm_deadline [V]"})
        elif e == "opc_accounts":
            if financial_year_end is None:
                out.append({"filing": "OPC financial statements to RJSC", "form": "Financial statements",
                            "section": "s.392I(1)", "due": None, "source": "enter financial_year_end_date"})
            else:
                r = cl.filing_deadline("opc_accounts_after_year_end", financial_year_end)
                out.append({"filing": "OPC financial statements to RJSC", "form": r["form"], "section": r["section"],
                            "due": r["due"].isoformat(), "source": "calc_company_law.filing_deadline [V]"})
        else:
            r = cl.filing_deadline(e, ev)
            note = " (RJSC page: 15 days) [verify]" if e == "director_particulars" else ""
            out.append({"filing": r["what"] + note, "form": r["form"], "section": r["section"],
                        "due": r["due"].isoformat(), "source": "calc_company_law.filing_deadline [V]"})
    return out


def corpfile_fees(transaction, company_type="private", authorised_capital=None, transfer_price=None,
                  documents=None, days_late=0):
    """RJSC fees for the transaction. Returns {"items": [(label, amount or None)], "total": float, "notes": [...]}.
    None = not determinable here [verify]."""
    items, notes = [], []
    if transaction.startswith("incorporation_"):
        if authorised_capital is None:
            items.append(("Registration fees and stamp duty (enter authorised capital)", None))
        else:
            r = cl.rjsc_registration_cost(company_type, authorised_capital, documents=documents)
            items += [("Name clearance", r["name_clearance"]), ("Memorandum stamp duty", r["moa_stamp"]),
                      ("Articles stamp duty", r["aoa_stamp"]), ("Filing fees", r["filing_fee"]),
                      ("Fee on authorised capital", r["capital_fee"])]
            notes.append(r["note"])
    else:
        n = documents or len(corpfile_events(transaction))
        per = cl.filing_fee(days_late)
        items.append(("RJSC filing fee x %d document(s)" % n, per["total"] * n))
        if per["late_fee"]:
            notes.append("Late fee included; it does not remove the fine for the default (s.350).")
    if transaction == "share_transfer":
        if transfer_price is None:
            items.append(("Stamp duty on the transfer instrument (enter the price)", None))
        else:
            items.append(("Stamp duty on the transfer instrument (1.5%)", _land.stamp_duty("share_transfer", transfer_price)))
    if transaction == "authorised_capital_increase":
        items.append(("RJSC fee on the capital increase", None))
        notes.append("Fee on an increase of authorised capital: RJSC practice not confirmed [verify].")
    total = round(sum(a for _, a in items if a is not None), 2)
    return {"items": items, "total": total, "notes": notes}


def corpfile_label(transaction):
    return LABELS.get(transaction, transaction)


if __name__ == "__main__":
    for r in corpfile_deadlines("allotment", _dt.date(2026, 7, 1)):
        print(r)
