"""Build the Bangladesh sample engagement: Bonolota Knit Composite Ltd (FICTIONAL), FY2024-25.

    python scripts/bd_sample/build_bd_sample.py            # writes sample_engagement_bd/ + the answer key

A knit-garment exporter in Gazipur, reporting in BDT under IFRS as adopted in Bangladesh, audited under
the ISAs, with a 1 July 2024 - 30 June 2025 income year. Every company, bank, buyer, supplier and person
is invented. Seeded and deterministic: the same script gives the same workbooks.

What the sample exercises that the UK sample cannot:
  - the Friday-Saturday weekend (a Friday posting is flagged, a Sunday one is ordinary);
  - Bangladesh public holidays (Victory Day, Independence Day) from knowledge/calendars/;
  - a 30 June year-end (the period-end and post-close rules key off it, not 31 December);
  - BDT amounts, an Export Retention Quota (ERQ) account, a bKash merchant wallet, back-to-back LC
    payables, an EDF loan, festival bonus, WPPF, TDS/VDS payable and advance income tax.

The planted scenarios are written to tests/audit_prep/fixtures/bd_sample_answer_key.csv, never to Input/.
"""
from __future__ import annotations

import csv
import random
import sys
from datetime import date, timedelta
from pathlib import Path

import openpyxl
from openpyxl.styles import Font

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))   # script-only convenience; the package itself never does this
from audit_suite.core import calendars  # noqa: E402
from audit_suite.audit_prep.engagement_settings import write_settings_workbook  # noqa: E402

HOME = ROOT / "sample_engagement_bd"
B08 = HOME / "Input" / "08_Audit_Prep_Binder"
ANSWER_KEY = ROOT / "tests" / "audit_prep" / "fixtures" / "bd_sample_answer_key.csv"

SEED = 20250630
CLIENT = "Bonolota Knit Composite Ltd"
ENTITY = "BONOLOTA-BD-01"
FY_START, FY_END = date(2024, 7, 1), date(2025, 6, 30)
CUR = "BDT"
ROUND_UNIT = 100_000          # settings: round-amount test
LARGE_NO_DOC = 2_500_000      # settings: large entry with no supporting document

# ---------------------------------------------------------------------------------------------------
# Chart of accounts: (number, name, type, index, closing, prior). P&L "prior" is last year's total.
# J1010 (retained earnings) and the WPPF lines are computed below so the statements hold together.
# ---------------------------------------------------------------------------------------------------
COA = [
    ("A100", "Operating Bank - Brahmaputra Commercial Bank (BDT)", "Asset", "A", 68_450_000, 52_300_000),
    ("A110", "ERQ Account - Surma Trust Bank (USD, BDT equiv.)", "Asset", "A", 24_800_000, 18_600_000),
    ("A120", "bKash Merchant Wallet", "Asset", "A", 1_250_000, 980_000),
    ("A130", "Petty Cash", "Asset", "A", 450_000, 380_000),
    ("B200", "Trade Receivables - Export Buyers (BDT equiv.)", "Asset", "B", 412_600_000, 356_200_000),
    ("B210", "Trade Receivables - Local / Deemed Export", "Asset", "B", 86_400_000, 71_900_000),
    ("B290", "Allowance for Expected Credit Losses", "Contra-Asset", "B", 14_800_000, 11_200_000),
    ("C300", "Raw Materials - Yarn, Fabric & Accessories", "Asset", "C", 198_500_000, 176_400_000),
    ("C310", "Work in Progress", "Asset", "C", 64_300_000, 58_900_000),
    ("C320", "Finished Goods", "Asset", "C", 121_700_000, 104_300_000),
    ("C390", "Inventory Provision", "Contra-Asset", "C", 8_900_000, 7_400_000),
    ("D400", "Advance Income Tax (AIT deducted at source)", "Asset", "D", 38_600_000, 31_200_000),
    ("D410", "VAT Current Account (Mushak)", "Asset", "D", 6_800_000, 5_900_000),
    ("D420", "Advances, Deposits & Prepayments", "Asset", "D", 22_400_000, 19_800_000),
    ("E500", "Land & Buildings - Cost", "Asset", "E", 640_000_000, 640_000_000),
    ("E510", "Plant & Machinery - Cost", "Asset", "E", 912_500_000, 846_000_000),
    ("E520", "Furniture & Fixtures - Cost", "Asset", "E", 28_400_000, 26_100_000),
    ("E530", "Vehicles - Cost", "Asset", "E", 34_600_000, 31_800_000),
    ("E590", "Accumulated Depreciation", "Contra-Asset", "E", 486_300_000, 402_800_000),
    ("G700", "Trade Payables - Local Suppliers", "Liability", "G", 96_800_000, 84_500_000),
    ("G710", "Trade Payables - Import (Back-to-Back LC)", "Liability", "G", 214_600_000, 188_300_000),
    ("G720", "Accrued Expenses", "Liability", "G", 18_900_000, 15_600_000),
    ("G730", "Accrued Utilities (Gas & Electricity)", "Liability", "G", 7_450_000, 6_800_000),
    ("H800", "Accrued Salaries & Wages", "Liability", "H", 42_600_000, 38_900_000),
    ("H810", "Festival Bonus Payable", "Liability", "H", 9_800_000, 8_600_000),
    ("H820", "TDS / VDS Payable to NBR", "Liability", "H", 5_650_000, 4_900_000),
    ("H830", "Workers' Profit Participation Fund (WPPF) Payable", "Liability", "H", None, None),
    ("H840", "Provident Fund Payable", "Liability", "H", 3_950_000, 3_600_000),
    ("I900", "Term Loan - Surma Trust Bank", "Liability", "I", 380_000_000, 450_000_000),
    ("I910", "Export Development Fund (EDF) Loan", "Liability", "I", 168_400_000, 142_700_000),
    ("I920", "Lease Liability - Right of Use", "Liability", "I", 46_300_000, 52_100_000),
    ("I930", "Due to Director", "Liability", "I", 12_500_000, 15_000_000),
    ("J1000", "Share Capital (50,000,000 shares of Tk 10)", "Equity", "J", 500_000_000, 500_000_000),
    ("J1010", "Retained Earnings", "Equity", "J", None, None),
    ("K1100", "Revenue - Export Sales (FOB)", "Revenue", "K", 2_742_000_000, 2_486_000_000),
    ("K1110", "Revenue - Local / Deemed Export Sales", "Revenue", "K", 318_500_000, 291_200_000),
    ("K1120", "Export Cash Incentive", "Revenue", "K", 41_200_000, 37_300_000),
    ("L1200", "Cost of Materials", "Expense", "L", 1_826_400_000, 1_652_800_000),
    ("L1210", "Direct Wages", "Expense", "L", 412_700_000, 371_500_000),
    ("L1220", "Factory Overhead (Gas, Power, Generator)", "Expense", "L", 186_300_000, 168_900_000),
    ("L1230", "Freight, C&F and Port Charges", "Expense", "L", 58_600_000, 54_100_000),
    ("M1300", "Salaries & Allowances - Administration", "Expense", "M", 96_400_000, 88_200_000),
    ("M1310", "Rent & Facilities", "Expense", "M", 14_800_000, 14_200_000),
    ("M1320", "Professional & Consultancy Fees", "Expense", "M", 18_900_000, 9_600_000),
    ("M1330", "Depreciation Expense", "Expense", "M", 83_500_000, 76_200_000),
    ("M1340", "Travel & Conveyance", "Expense", "M", 7_900_000, 8_600_000),
    ("M1350", "Expected Credit Loss Expense", "Expense", "M", 3_600_000, 2_100_000),
    ("M1360", "WPPF Expense (5% of profit)", "Expense", "M", None, None),
    ("N1400", "Interest Income", "Revenue", "N", 2_300_000, 1_800_000),
    ("N1410", "Finance Cost", "Expense", "N", 64_800_000, 71_400_000),
    ("N1420", "Foreign Exchange (Gain) / Loss", "Expense", "N", -12_600_000, 8_300_000),
    ("O1500", "Current Tax Expense", "Expense", "O", 38_600_000, 34_900_000),
    ("P1600", "Due from Sister Concern - Bonolota Washing Ltd", "Asset", "P", 18_750_000, 12_400_000),
    ("Q1700", "Contingent Liability - Bank Guarantees (memo)", "Memo", "Q", 0, 0),
]
DIVIDEND = 120_000_000.00     # 24% cash dividend for FY2023-24, approved at the AGM on 18 Dec 2024


def _complete_statements():
    """WPPF at 5% of profit before WPPF and tax; retained earnings and prior cash plugged so that the
    balance sheet balances in both years and retained earnings roll forward by profit less dividend."""
    acc = {a[0]: list(a) for a in COA}
    def pnl(col):
        rev = sum(a[col] for a in acc.values() if a[2] == "Revenue")
        exp = sum(a[col] for k, a in acc.items() if a[2] == "Expense" and k not in ("M1360", "O1500"))
        pbwt = rev - exp
        wppf = round(pbwt * 0.05 / 1000) * 1000
        return wppf, pbwt - wppf - acc["O1500"][col]
    wppf_cy, ni_cy = pnl(4)
    wppf_py, _ = pnl(5)
    acc["M1360"][4], acc["M1360"][5] = wppf_cy, wppf_py
    acc["H830"][4], acc["H830"][5] = wppf_cy, wppf_py           # the year's WPPF is paid after year-end
    def net_assets(col):
        sign = {"Asset": 1, "Contra-Asset": -1, "Liability": -1}
        return sum(sign[a[2]] * a[col] for a in acc.values() if a[2] in sign)
    re_cy = net_assets(4) - acc["J1000"][4]
    re_opening = re_cy - ni_cy + DIVIDEND
    acc["A100"][5] += re_opening - (net_assets(5) - acc["J1000"][5])
    acc["J1010"][4], acc["J1010"][5] = re_cy, re_opening
    assert net_assets(5) - acc["J1000"][5] == re_opening and acc["A100"][5] > 0
    return [tuple(a) for a in acc.values()], ni_cy


# ---------------------------------------------------------------------------------------------------
# People (A7). Posting-capable roles use the keywords audit_prep.je_testing recognises.
# ---------------------------------------------------------------------------------------------------
USERS = [
    ("U01", "R. Chowdhury", "Chief Financial Officer", "JE Prepare, JE Approve (unlimited), Board Reporting"),
    ("U02", "S. Rahman", "Financial Controller", "JE Prepare, JE Approve, Payment Release, Bank Reconciliation"),
    ("U03", "M. Hossain", "Senior Accountant", "JE Prepare, JE Approve (limited), GL Reconciliation"),
    ("U04", "T. Islam", "Accounts Executive - Payables", "JE Prepare, Vendor Master Edit, Invoice Approval"),
    ("U05", "N. Akter", "Accounts Executive - Receivables", "JE Prepare, AR Posting, Customer Master Edit"),
    ("U06", "A. Karim", "Accounts Assistant - Payables", "Invoice Entry Only"),
    ("U07", "F. Begum", "Cash Officer", "Cash Application Only"),
    ("U08", "J. Uddin", "HR & Payroll Officer", "Payroll Processing, JE Prepare (payroll only)"),
    ("U09", "K. Sarker", "Commercial Manager (LC & Banking)", "LC Opening, Bank Liaison"),
    ("U10", "H. Ahmed", "Merchandising Director", "Buyer Order Approval, Pricing Authority"),
    ("U11", "P. Das", "Production Manager", "Inventory Approval, Production Scheduling"),
    ("U12", "Z. Haque", "IT Administrator", "System Access Admin, User Provisioning"),
    ("U13", "A. B. Mia", "Managing Director", "Board-level Approval, Non-routine Transaction Approval"),
    ("U14", "L. Siddiqui", "Independent Director (Audit Committee Chair)",
     "Governance Review Only - No Transactional Access"),
    ("SYSTEM-BATCH", "Automated Batch Process", "System",
     "Recurring Auto-Posting (depreciation, payroll accrual, FX revaluation)"),
]
PREPARERS = {  # by workpaper index: who normally posts there
    "A": ["U07", "U05", "U02"], "B": ["U05", "U07"], "C": ["U03", "U04"], "D": ["U03", "U04"],
    "E": ["U03", "U02"], "G": ["U04", "U06", "U03"], "H": ["U08", "U03"], "I": ["U02", "U03"],
    "J": ["U02"], "K": ["U05", "U03"], "L": ["U04", "U03"], "M": ["U03", "U04", "U08"],
    "N": ["U02", "U03"], "O": ["U03"], "P": ["U02"],
}
CONTRA_PREPARERS = ["U03", "U02"]   # senior finance only: anyone else posting here is planted
DESCRIPTIONS = {
    "A100": ["Supplier payment - BEFTN batch", "Customer receipt - local buyer", "Bank charges and excise duty"],
    "A110": ["Export proceeds realised to ERQ", "ERQ conversion to BDT operating account"],
    "A120": ["bKash collection - local fabric sales", "bKash disbursement - casual labour"],
    "A130": ["Petty cash replenishment", "Petty cash - factory conveyance"],
    "B200": ["Export invoice - Nordlicht Apparel GmbH", "Export invoice - Atlantic Basics Inc",
             "Export invoice - Kestrel Retail Group Ltd", "Export proceeds realised - LC settled"],
    "B210": ["Deemed export invoice - Meghdut Garments Ltd", "Local sale - fabric remnants", "Receipt - local LC"],
    "B290": ["ECL allowance - quarterly provision matrix update", "ECL allowance - write-back on recovery"],
    "C300": ["Yarn received - Chattogram Yarn Mills Ltd", "Accessories received - Tongi Trims Ltd",
             "Raw material issued to knitting"],
    "C310": ["WIP transfer - knitting to dyeing", "WIP transfer - sewing to finishing"],
    "C320": ["Finished goods transfer from production", "Finished goods shipped - export"],
    "C390": ["Inventory provision - slow-moving accessories review", "Inventory provision - release on sale"],
    "D400": ["AIT deducted on export proceeds (source tax)", "AIT adjusted against assessment"],
    "D410": ["Input VAT credit - Mushak 6.3", "VAT current account adjustment - Mushak 9.1 return"],
    "D420": ["Security deposit - gas connection", "Advance to C&F agent", "Prepaid insurance - factory"],
    "E510": ["Capitalised - circular knitting machines", "Capitalised - compactor and stenter upgrade"],
    "E520": ["Capitalised - office fit-out", "Capitalised - factory canteen furniture"],
    "E530": ["Capitalised - covered van", "Capitalised - staff bus"],
    "G700": ["Yarn purchase - Chattogram Yarn Mills Ltd", "Dyes and chemicals - Gazipur Dyeing & Chemicals Ltd",
             "Supplier payment - local", "Packing materials - Savar Cartons Ltd"],
    "G710": ["Back-to-back LC acceptance - imported fabric", "LC payment at maturity", "Import bill - accessories"],
    "G720": ["Accrual - audit and statutory fees", "Accrual - buyer compliance audit", "Accrual released on payment"],
    "G730": ["Gas bill accrual - Gazipur factory", "Electricity bill accrual - REB", "Utility bill paid"],
    "H800": ["Monthly wages accrual - factory", "Wages paid - factory (bank transfer)"],
    "H810": ["Festival bonus accrual - Eid-ul-Fitr", "Festival bonus accrual - Eid-ul-Adha", "Festival bonus paid"],
    "H820": ["TDS on supplier bills", "VDS on purchases and rent", "TDS / VDS deposited to treasury (A-challan)"],
    "H830": ["WPPF provision for the year", "WPPF paid to trustee - FY2023-24"],
    "H840": ["Provident fund contribution - employer and employee", "Provident fund remitted to trust"],
    "I900": ["Term loan instalment", "Term loan interest capitalised"],
    "I910": ["EDF loan drawn against import LC", "EDF loan repaid from export proceeds"],
    "I920": ["Lease payment - head office (IFRS 16)", "Lease interest unwinding"],
    "I930": ["Repayment of director's loan", "Director's loan - interest-free advance"],
    "J1010": ["Profit appropriation - quarter", "Cash dividend FY2023-24 (24%) approved at AGM"],
    "K1100": ["Export invoice - Nordlicht Apparel GmbH", "Export invoice - Atlantic Basics Inc",
              "Export invoice - Kestrel Retail Group Ltd", "Export invoice - Fjord Kids AS"],
    "K1110": ["Deemed export invoice - Meghdut Garments Ltd", "Local sale - fabric remnants"],
    "K1120": ["Export cash incentive claimed", "Export cash incentive received"],
    "L1200": ["Yarn consumed in production", "Dyes and chemicals consumed", "Accessories consumed"],
    "L1210": ["Direct wages - knitting", "Direct wages - sewing", "Overtime - shipment week"],
    "L1220": ["Gas bill - Gazipur factory", "Electricity - REB", "Generator diesel", "Factory maintenance"],
    "L1230": ["C&F charges - Chattogram port", "Freight - export shipment", "Inland transport - depot"],
    "M1300": ["Admin salaries - month", "Admin allowances - month"],
    "M1310": ["Head office rent - Gulshan", "Facilities and security"],
    "M1320": ["Statutory audit fee", "Tax advisory", "Buyer compliance certification fee"],
    "M1330": ["Monthly depreciation charge"],
    "M1340": ["Travel - buyer visit", "Conveyance - local"],
    "M1350": ["ECL expense - provision matrix update"],
    "M1360": ["WPPF expense - 5% of profit"],
    "N1400": ["Interest on FDR", "Interest on SND account"],
    "N1410": ["Interest - term loan", "Interest - EDF loan", "Bank charges on LC"],
    "N1420": ["FX revaluation - export receivables", "FX on export proceeds realised"],
    "O1500": ["Current tax provision - quarter", "Tax on export proceeds (final settlement)"],
    "P1600": ["Washing charges recharged to sister concern", "Advance to Bonolota Washing Ltd",
              "Receipt from Bonolota Washing Ltd"],
}

# ---------------------------------------------------------------------------------------------------
# Planted scenarios: (id, account, amount, D/C, posting date, preparer, description, doc ref, effective date,
# expected binder rule, what it shows). Dates are chosen so the weekday is the point.
# ---------------------------------------------------------------------------------------------------
PLANTED = [
    ("BD-R7-FRIDAY", "L1220", 186_420.55, "D", date(2024, 11, 15), "U03", "Generator diesel - Gazipur factory",
     "DOC-L1220-9001", None, "Rule7", "Friday posting: weekend in Bangladesh"),
    ("BD-R7-SATURDAY", "K1100", 2_413_880.40, "C", date(2025, 3, 8), "U05",
     "Export invoice EXP-2425-118 - Nordlicht Apparel GmbH", "DOC-K1100-9002", None, "Rule7",
     "Saturday posting: weekend in Bangladesh"),
    ("BD-R7-VICTORY-DAY", "G700", 312_640.10, "C", date(2024, 12, 16), "U04",
     "Yarn purchase - Chattogram Yarn Mills Ltd", "DOC-G700-9003", None, "Rule7",
     "Posted on Victory Day (16 December), a Monday"),
    ("BD-R7-INDEPENDENCE-DAY", "M1340", 48_730.25, "D", date(2025, 3, 26), "U03",
     "Travel - buyer visit", "DOC-M1340-9004", None, "Rule7", "Posted on Independence Day (26 March), a Wednesday"),
    ("BD-R3A-JUNE-TOPSIDE", "J1010", 1_846_275.50, "D", date(2025, 6, 29), "U01",
     "Prior-year WPPF correction", "DOC-J1010-9005", None, "Rule3a",
     "Top-side equity entry in the last days of a 30 June year (would be missed by a December-only rule)"),
    ("BD-R3B-BACKDATED", "G720", 1_128_400.75, "C", date(2025, 7, 8), "U03", "Accrual - audit and statutory fees",
     "DOC-G720-9006", date(2025, 6, 30), "Rule3b", "Posted 8 July 2025, backdated to 30 June 2025"),
    ("BD-R4-ROUND", "M1320", 5_000_000.00, "D", date(2025, 5, 12), "U02", "Buyer compliance certification fee",
     "DOC-M1320-9007", None, "Rule4", "Exact multiple of Tk 1,00,000"),
    ("BD-R5-GENERIC", "L1220", 392_118.60, "D", date(2025, 1, 20), "U03", "adjustment", "DOC-L1220-9008", None,
     "Rule5", "Generic description"),
    ("BD-R5-EMPTY", "G730", 214_330.45, "C", date(2025, 4, 21), "U03", "", "DOC-G730-9009", None, "Rule5",
     "Empty description"),
    ("BD-R8-NO-DOC", "M1320", 3_750_412.18, "D", date(2025, 6, 18), "U02", "Tax advisory", "", None, "Rule8",
     "Above Tk 25 lakh with no supporting document"),
    ("BD-R2-MERCH-DIRECTOR", "H810", 685_240.35, "C", date(2025, 3, 24), "U10",
     "Festival bonus accrual - Eid-ul-Fitr", "DOC-H810-9011", None, "Rule2",
     "Prepared by the Merchandising Director, who has no JE permission"),
    ("BD-R1-CONTRA-PRODUCTION", "C390", 418_760.30, "C", date(2025, 6, 24), "U11",
     "Inventory provision - slow-moving accessories review", "DOC-C390-9012", None, "Rule1",
     "Contra-asset adjusted by the Production Manager (also Rule2: no JE permission)"),
]
TRAPS = [   # entries a Saturday-Sunday calendar would get wrong, or that are allow-listed
    ("BD-TRAP-SUNDAY", "L1200", 274_519.80, "D", date(2025, 2, 2), "U04", "Yarn consumed in production",
     "DOC-L1200-9101", None, "none", "Sunday posting: an ordinary working day in Bangladesh, must not be flagged"),
    ("BD-TRAP-SUNDAY-2", "B200", 1_964_305.15, "D", date(2024, 9, 8), "U05",
     "Export invoice - Atlantic Basics Inc", "DOC-B200-9102", None, "none",
     "Sunday posting: an ordinary working day in Bangladesh, must not be flagged"),
]


def _working_days(rng, n, *, exclude_last=0):
    """n random Sunday-Thursday dates in the year that are not Bangladesh public holidays."""
    last = FY_END - timedelta(days=exclude_last)
    days = [FY_START + timedelta(days=i) for i in range((last - FY_START).days + 1)]
    ok = [d for d in days if calendars.is_business_day(d, "BD", with_holidays=True)]
    return sorted(rng.choice(ok) for _ in range(n))


def _contribution(acct_type, dc, amount):
    debit_normal = acct_type in ("Asset", "Expense")
    return amount if (dc == "D") == debit_normal else -amount


def _amount(rng, scale):
    return round(rng.uniform(0.35, 1.65) * scale + rng.random(), 2)


def _gl(accounts, rng):
    lines = []   # dicts without entry_id
    by_acct = {}
    for row in PLANTED + TRAPS:
        by_acct.setdefault(row[1], []).append(row)
    for num, name, typ, idx, closing, prior in accounts:
        if typ == "Memo":
            continue
        required = closing if typ in ("Revenue", "Expense") else closing - prior
        fixed = [dict(account_number=num, amount=r[2], debit_credit=r[3], posting_date=r[4], prepared_by=r[5],
                      description=r[6], supporting_doc_ref=r[7], effective_date=r[8]) for r in by_acct.get(num, [])]
        if num == "J1010":   # dividend is a real, round, legitimate entry (flagged by the round-amount rule)
            fixed.append(dict(account_number=num, amount=DIVIDEND, debit_credit="D", posting_date=date(2024, 12, 18),
                              prepared_by="U02", description="Cash dividend FY2023-24 (24%) approved at AGM",
                              supporting_doc_ref="DOC-J1010-AGM", effective_date=None))
        if num in ("E590", "M1330"):   # twelve allow-listed batch postings on each month's last day
            months = [date(FY_START.year + (FY_START.month + i - 1) // 12, (FY_START.month + i - 1) % 12 + 1, 1)
                      for i in range(12)]
            ends = [(m.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1) for m in months]
            base = round(required / 12, 2)
            amounts = [base] * 11 + [round(required - base * 11, 2)]
            for d, amt in zip(ends, amounts):
                lines.append(dict(account_number=num, amount=amt, debit_credit="C" if num == "E590" else "D",
                                  posting_date=d, prepared_by="SYSTEM-BATCH", description="Monthly depreciation charge",
                                  supporting_doc_ref=f"DEP-{d:%Y%m}", effective_date=None))
            continue
        if required == 0 and not fixed:
            continue
        done = sum(_contribution(typ, f["debit_credit"], f["amount"]) for f in fixed)
        rest = required - done
        n = rng.randint(5, 9)
        scale = max(abs(rest) / n, 50_000)
        pool = CONTRA_PREPARERS if typ == "Contra-Asset" else PREPARERS[idx]
        dates = _working_days(rng, n, exclude_last=4 if typ == "Equity" else 0)
        normal = "D" if typ in ("Asset", "Expense") else "C"
        other = "C" if normal == "D" else "D"
        for attempt in range(50):
            rand = []
            for i, d in enumerate(dates[:-1]):
                dc = normal if (rest >= 0) == (rng.random() > 0.18) else other
                rand.append(dict(account_number=num, amount=_amount(rng, scale), debit_credit=dc, posting_date=d,
                                 prepared_by=rng.choice(pool), description=rng.choice(DESCRIPTIONS[num]),
                                 supporting_doc_ref=f"DOC-{num}-{rng.randint(1000, 8999)}", effective_date=None))
            gap = round(rest - sum(_contribution(typ, r["debit_credit"], r["amount"]) for r in rand), 2)
            last = abs(gap)
            if last >= 1 and round(last * 100) % (ROUND_UNIT * 100) != 0:
                break
        rand.append(dict(account_number=num, amount=last, debit_credit=normal if gap >= 0 else other,
                         posting_date=dates[-1], prepared_by=rng.choice(pool), description=rng.choice(DESCRIPTIONS[num]),
                         supporting_doc_ref=f"DOC-{num}-{rng.randint(1000, 8999)}", effective_date=None))
        lines += fixed + rand
    lines.sort(key=lambda r: (r["posting_date"], r["account_number"], r["amount"]))
    for i, r in enumerate(lines, 1):
        r["entry_id"] = f"JE-2425-{i:04d}"
    return lines


def _book(path, sheets):
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for title, header, rows in sheets:
        ws = wb.create_sheet(title)
        ws.append(header)
        for c in ws[1]:
            c.font = Font(bold=True)
        for r in rows:
            ws.append(list(r))
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = min(max(len(str(c.value or "")) for c in col) + 2, 60)
    wb.properties.creator = "Audit Prep Agent - BD sample generator"
    wb.save(path)


def _split(rng, total, parts):
    """`parts` positive amounts with paisa that sum exactly to `total`."""
    weights = [rng.uniform(0.5, 1.5) for _ in range(parts)]
    amts = [round(total * w / sum(weights), 2) for w in weights]
    amts[-1] = round(total - sum(amts[:-1]), 2)
    return amts


def _subledgers(acc, rng):
    aging = ["Current", "1-30", "31-60", "61-90", "90+"]
    ar_customers = {
        "B200": [("Nordlicht Apparel GmbH", 3), ("Atlantic Basics Inc", 3), ("Kestrel Retail Group Ltd", 2),
                 ("Fjord Kids AS", 2), ("Maple Lane Outfitters Ltd", 2)],
        "B210": [("Meghdut Garments Ltd", 3), ("Rupkatha Fashions Ltd", 2), ("Ashulia Sweaters Ltd", 2)],
    }
    ar_rows, customer_totals, n = [], {}, 0
    for gl, custs in ar_customers.items():
        target = acc[gl][4] - (432_000.00 if gl == "B210" else 0)   # planted: B210 sub-ledger short by Tk 4.32 lakh
        cust_totals = _split(rng, target, len(custs))
        for (cust, k), ct in zip(custs, cust_totals):
            customer_totals[cust] = ct
            for amt in _split(rng, ct, k):
                n += 1
                d = FY_END - timedelta(days=rng.randint(3, 150))
                ar_rows.append(("AR", f"SI-BD-{n:04d}", gl, amt, d.isoformat(), cust, "Open", rng.choice(aging[:4])))
    ap_vendors = {
        "G700": ["Chattogram Yarn Mills Ltd", "Gazipur Dyeing & Chemicals Ltd", "Savar Cartons Ltd", "Tongi Trims Ltd",
                 "Narayanganj Thread Co"],
        "G710": ["Hangzhou Fine Fabrics Co (via LC)", "Ludhiana Knit Yarns Pvt (via LC)",
                 "Izmir Cotton Traders (via LC)", "Penang Accessories Sdn Bhd (via LC)"],
    }
    ap_rows, vendor_totals, n = [], {}, 0
    for gl, vendors in ap_vendors.items():
        for v, vt in zip(vendors, _split(rng, acc[gl][4], len(vendors))):
            vendor_totals[v] = vt
            for amt in _split(rng, vt, 2):
                n += 1
                d = FY_END - timedelta(days=rng.randint(2, 110))
                ap_rows.append(("AP", f"AP-BD-{n:04d}", gl, amt, d.isoformat(), v, "Open", rng.choice(aging[:3])))
    fa_items = {
        "E500": [("Gazipur factory land (3.2 acres)", "Land & Buildings", "2012-08-01", 0, 0),
                 ("Gazipur factory building - knitting & dyeing", "Land & Buildings", "2013-03-01", 20, 0),
                 ("Gazipur factory building - sewing & finishing", "Land & Buildings", "2016-06-01", 20, 0)],
        "E510": [("Circular knitting machines (48)", "Plant & Machinery", "2017-01-15", 10, 0),
                 ("Dyeing machines and boiler", "Plant & Machinery", "2018-05-10", 10, 0),
                 ("Sewing lines (12)", "Plant & Machinery", "2019-09-01", 8, 0),
                 ("Compactor and stenter upgrade", "Plant & Machinery", "2025-02-15", 10, 0),
                 ("Effluent treatment plant", "Plant & Machinery", "2020-11-01", 15, 0)],
        "E520": [("Office and canteen furniture", "Furniture & Fixtures", "2018-01-01", 10, 0),
                 ("Head office fit-out - Gulshan", "Furniture & Fixtures", "2021-07-01", 10, 0)],
        "E530": [("Covered vans (4)", "Vehicles", "2020-03-01", 5, 0), ("Staff buses (3)", "Vehicles", "2024-10-01", 5, 0)],
    }
    fa_rows, n = [], 0
    dep_weights = []
    for gl, items in fa_items.items():
        costs = _split(rng, acc[gl][4], len(items)) if gl != "E500" else [180_000_000.00, 290_000_000.00, 170_000_000.00]
        for (desc, cat, acq, life, _), cost in zip(items, costs):
            n += 1
            dep_weights.append((n, gl, desc, cat, acq, life, cost))
    depreciable = [w for w in dep_weights if w[5]]
    deps = _split(rng, acc["E590"][4], len(depreciable))
    dep_by = {w[0]: d for w, d in zip(depreciable, deps)}
    for n, gl, desc, cat, acq, life, cost in dep_weights:
        ad = dep_by.get(n, 0.0)
        fa_rows.append(("FixedAssets", f"FA-BD-{n:03d}", gl, desc, cat, acq, cost, ad, round(cost - ad, 2), str(life),
                        "Gulshan HO" if "Gulshan" in desc else "Gazipur factory"))
    payroll = [("H800", "Accrued wages and salaries - June 2025"), ("H810", "Festival bonus payable - Eid-ul-Adha 2025"),
               ("H820", "TDS / VDS payable - June 2025 deductions"), ("H830", "WPPF payable - FY2024-25"),
               ("H840", "Provident fund payable - June 2025")]
    pr_rows = [("Payroll", f"PR-ACCR-{i:03d}", gl, float(acc[gl][4]), FY_END.isoformat(), desc, "Accrued", "Current")
               for i, (gl, desc) in enumerate(payroll, 1)]
    monthly = _split(rng, acc["L1210"][4] + acc["M1300"][4], 12)
    for i, amt in enumerate(monthly, 1):
        m = FY_START.month + i - 1
        y, m = FY_START.year + (m - 1) // 12, (m - 1) % 12 + 1
        pr_rows.append(("Payroll", f"PR-COST-{y}{m:02d}", "L1210+M1300", amt, date(y, m, 25).isoformat(),
                        f"Payroll cost summary {y}-{m:02d}", "Posted", "Current"))
    return ar_rows, ap_rows, fa_rows, pr_rows, customer_totals, vendor_totals


def build(home: Path = HOME, answer_key: Path = ANSWER_KEY):
    """Write the sample's Input/08 workbooks under `home` and the answer key to `answer_key`."""
    b08 = Path(home) / "Input" / "08_Audit_Prep_Binder"
    answer_key = Path(answer_key)
    rng = random.Random(SEED)
    accounts, ni = _complete_statements()
    acc = {a[0]: a for a in accounts}
    gl = _gl(accounts, rng)
    b08.mkdir(parents=True, exist_ok=True)

    tb_rows = [(n, nm, t, i, c, p, CUR, ENTITY) for n, nm, t, i, c, p in accounts]
    gl_rows = [(r["entry_id"], r["account_number"], r["posting_date"].isoformat(),
                r["effective_date"].isoformat() if r["effective_date"] else None, r["amount"], r["debit_credit"],
                r["description"], r["prepared_by"], None, "GL", r["supporting_doc_ref"]) for r in gl]
    _book(b08 / "A1_A2_TrialBalance_and_GLDetail.xlsx", [
        ("A1_Trial_Balance", ["account_number", "account_name", "account_type", "workpaper_index", "ending_balance",
                              "prior_period_balance", "currency", "entity_id"], tb_rows),
        ("A2_GL_Detail", ["entry_id", "account_number", "posting_date", "effective_date", "amount", "debit_credit",
                          "description", "prepared_by", "approved_by", "source_module", "supporting_doc_ref"], gl_rows),
    ])

    ar, ap, fa, pr, cust, vend = _subledgers(acc, rng)
    sl_header = ["sub_ledger_type", "item_id", "gl_account_number", "amount", "transaction_date", "counterparty",
                 "status", "aging_bucket"]
    _book(b08 / "A3_SubLedgers.xlsx", [
        ("AP_SubLedger", sl_header, ap), ("AR_SubLedger", sl_header, ar),
        ("FixedAssets_Register", ["sub_ledger_type", "item_id", "gl_account_number", "description", "category",
                                  "acquisition_date", "cost", "accumulated_depreciation", "net_book_value",
                                  "useful_life_years", "location"], fa),
        ("Payroll_SubLedger", sl_header, pr),
    ])

    narratives = {
        "B200": "Export receivables up Tk 5.6 crore: two large June shipments to Nordlicht Apparel GmbH were invoiced "
                "in the last fortnight of the year; LC terms 90 days at sight.",
        "E510": "Tk 6.65 crore of additions: compactor and stenter upgrade commissioned February 2025 (board approval "
                "BM-2024-11), financed partly from the term loan.",
        "I900": "Term loan reduced by Tk 7 crore of scheduled instalments; no rescheduling during the year per the bank "
                "confirmation.",
        "I910": "EDF borrowing rises with import LC volume; each drawdown is repaid from the matching export proceeds.",
        "J1010": f"Roll-forward: opening + profit for the year Tk {ni / 1e7:,.2f} crore - 24% cash dividend for FY2023-24 "
                 "(Tk 12 crore, AGM 18 Dec 2024) = closing.",
        "K1100": "Export sales up 10.3% on volume from the Kestrel Retail Group programme; average FOB price broadly flat.",
        "M1320": "Professional fees nearly doubled: buyer compliance certification and tax advisory in FY2024-25. "
                 "Obtain the engagement letters.",
        "N1420": "FX moved from a Tk 83 lakh loss to a Tk 1.26 crore gain as the Taka weakened against the USD on "
                 "export receivables.",
        "H830": "WPPF at 5% of net profit before WPPF and tax, payable to the trustee after the year-end (Bangladesh "
                "Labour Act 2006).",
    }
    _book(b08 / "A5_PriorYear_Workpapers.xlsx", [
        ("A5_PriorYear_Workpapers", ["account_number", "prior_period_ending_balance", "prior_period_narrative"],
         [(n, p, narratives.get(n)) for n, _, t, _, _, p in accounts if t != "Memo"]),
    ])

    def tk(x):
        return f"BDT {x:,.2f}"
    a100 = acc["A100"][4]
    conf = [
        ("BankStatement", "Brahmaputra Commercial Bank PLC - Operating A/C", a100 + 1_386_250.00, FY_END.isoformat(), None,
         "Firm bank confirmation letter (no national standard form)",
         f"GL balance {tk(a100)}; difference BDT 1,386,250.00 = 4 outstanding cheques issued 2025-06-26 to local suppliers."),
        ("BankStatement", "Surma Trust Bank PLC - ERQ A/C (USD)", acc["A110"][4], FY_END.isoformat(), None,
         "Firm bank confirmation letter (no national standard form)", "Ties exactly to GL A110 at the 30 June 2025 rate."),
        ("BankStatement", "bKash Merchant Wallet - statement", acc["A120"][4], FY_END.isoformat(), None,
         "MFS provider statement downloaded by the auditor", "Ties exactly to GL A120."),
        ("ARConfirmation", "Nordlicht Apparel GmbH", cust["Nordlicht Apparel GmbH"], FY_END.isoformat(), "Positive",
         "Firm-drafted positive confirmation letter",
         "EXCEPTION: no response received after 2 follow-up requests (2025-07-21, 2025-08-04) -- alternative "
         "procedures required (subsequent export proceeds realised in ERQ account)."),
        ("ARConfirmation", "Atlantic Basics Inc", round(cust["Atlantic Basics Inc"] - 1_215_600.00, 2), FY_END.isoformat(),
         "Positive", "Firm-drafted positive confirmation letter",
         f"EXCEPTION: customer confirmed {tk(round(cust['Atlantic Basics Inc'] - 1_215_600.00, 2))} vs. GL "
         f"{tk(cust['Atlantic Basics Inc'])} -- BDT 1,215,600.00 disputed re: short-shipment claim on EXP-2425-131."),
        ("ARConfirmation", "Kestrel Retail Group Ltd", cust["Kestrel Retail Group Ltd"], FY_END.isoformat(), "Positive",
         "Firm-drafted positive confirmation letter", "Confirmed without exception."),
        ("ARConfirmation", "Fjord Kids AS", cust["Fjord Kids AS"], FY_END.isoformat(), "Positive",
         "Firm-drafted positive confirmation letter", "Confirmed without exception."),
        ("ARConfirmation", "Rupkatha Fashions Ltd", cust["Rupkatha Fashions Ltd"], FY_END.isoformat(), "Negative",
         "Firm-drafted negative confirmation letter",
         f"EXCEPTION: no response (silence presumed agreement per negative-confirmation convention) BUT balance is "
         f"{tk(cust['Rupkatha Fashions Ltd'])}, above the BDT 6,000,000.00 individually-significant threshold -- "
         "flagged as a control gap; alternative procedures recommended."),
        ("APConfirmation", "Hangzhou Fine Fabrics Co (via LC)", vend["Hangzhou Fine Fabrics Co (via LC)"],
         FY_END.isoformat(), "Positive", "Firm-drafted positive confirmation letter",
         "EXCEPTION: no response received -- alternative procedures required (LC maturity payments after year-end)."),
        ("APConfirmation", "Chattogram Yarn Mills Ltd", vend["Chattogram Yarn Mills Ltd"], FY_END.isoformat(), "Positive",
         "Firm-drafted positive confirmation letter", "Confirmed without exception."),
        ("APConfirmation", "Gazipur Dyeing & Chemicals Ltd", vend["Gazipur Dyeing & Chemicals Ltd"], FY_END.isoformat(),
         "Positive", "Firm-drafted positive confirmation letter", "Confirmed without exception."),
    ]
    _book(b08 / "A6_Bank_AR_AP_Confirmations.xlsx", [
        ("A6_Confirmations", ["document_type", "counterparty", "stated_balance", "as_of_date", "response_type",
                              "confirmation_protocol", "note"], conf)])

    u06 = next(r for r in gl if r["account_number"] == "G700" and r["prepared_by"] == "U06")
    planted_id = {p[0]: next(r["entry_id"] for r in gl if r["account_number"] == p[1] and r["amount"] == p[2])
                  for p in PLANTED}
    actions = [
        ("U04", "T. Islam", None, None, "2024-10-09 10:12", "VENDOR_EDIT",
         "Edited bank details for vendor: Gazipur Dyeing & Chemicals Ltd"),
        ("U04", "T. Islam", None, None, "2024-10-10 15:40", "INVOICE_APPROVAL",
         "Approved invoice AP-BD-0003 (Gazipur Dyeing & Chemicals Ltd) BDT 1,842,600.00"),
        ("U02", "S. Rahman", None, None, "2025-06-26 16:05", "JE_APPROVAL", "Approved year-end accruals batch (G720)"),
        ("U02", "S. Rahman", None, None, "2025-06-26 17:20", "PAYMENT_RELEASE",
         "Released supplier payment run PR-2425-52 (BDT 31,840,000.00)"),
        ("U02", "S. Rahman", None, None, "2025-07-06 11:30", "BANK_RECONCILIATION",
         "Performed June bank reconciliation - Operating A/C"),
        ("U06", "A. Karim", None, None, f"{u06['posting_date']} 11:02", "INVOICE_ENTRY",
         f"Entered invoice {u06['entry_id']} (Savar Cartons Ltd) BDT {u06['amount']:,.2f}"),
        ("U06", "A. Karim", None, None, f"{u06['posting_date']} 11:05", "INVOICE_APPROVAL",
         f"Approved own entry {u06['entry_id']} -- role has no approval authority per DOA matrix"),
        ("U10", "H. Ahmed", None, None, "2025-03-24 19:12", "JE_PREPARE",
         f"Prepared {planted_id['BD-R2-MERCH-DIRECTOR']} (H810 festival bonus accrual) BDT 685,240.35 -- outside normal role"),
        ("U11", "P. Das", None, None, "2025-06-24 18:40", "JE_PREPARE",
         f"Prepared {planted_id['BD-R1-CONTRA-PRODUCTION']} (C390 inventory provision) BDT 418,760.30 -- outside normal role"),
        ("U01", "R. Chowdhury", None, None, "2025-06-29 21:05", "JE_APPROVAL",
         f"Approved {planted_id['BD-R3A-JUNE-TOPSIDE']} (J1010 top-side retained earnings adjustment) BDT 1,846,275.50"),
        ("N/A", "N/A", None, None, "2025-03-02 08:15", "SYSTEM_ACCESS_CHANGE",
         "IT Administrator (U12) granted U10 temporary 'JE Prepare' access, revoked 2025-03-27"),
    ]
    _book(b08 / "A7_Access_Activity_Log.xlsx", [
        ("A7_Access_Activity_Log", ["user_id", "name", "role", "permission_scope", "action_timestamp", "action_type",
                                    "action_detail"],
         [(u, n, r, s, None, "ROLE_DEFINITION", None) for u, n, r, s in USERS] + actions)])

    settings = {
        "engagement_id": "ENG-2025-BKC-001", "client_name": CLIENT, "entity_id": ENTITY,
        "jurisdiction_country": "BD", "fiscal_period_start": FY_START, "fiscal_period_end": FY_END,
        "comparative_period": "PriorYear", "functional_currency": CUR,
        "standards_framework": "ISA", "local_standards_variant": "", "accounting_framework": "IFRS",
        "workpaper_index_scheme": "Standard", "amount_sign_convention": "DebitCreditPair",
        "materiality": {"overall": 14_000_000, "performance": 10_000_000, "clearly_trivial": 700_000},
        "sampling": {"confidence_level": 0.95, "expected_error_rate": 0.01},
        "sampling_defaults": {"tolerable_misstatement_pct_of_performance_materiality": 1, "random_seed": SEED},
        "confirmations": {"individually_significant_threshold": 6_000_000},
        "je_testing": {"round_dollar_threshold": ROUND_UNIT, "large_entry_no_doc_threshold": LARGE_NO_DOC,
                       "manual_je_approval_threshold": 1_500_000, "allow_listed_preparers": ["SYSTEM-BATCH"],
                       "allow_listed_descriptions_contains": ["monthly depreciation charge"]},
        "variance_narrative": {"flag_if_abs_variance_gte": 10_000_000, "flag_if_pct_variance_gte": 0.25},
        "input_files": {"pbc_request_list": "PBC_Request_List.txt"},
    }
    write_settings_workbook(settings, b08 / "Engagement_Settings.xlsx")

    (b08 / "PBC_Request_List.txt").write_text(PBC_LIST, encoding="utf-8")

    answer_key.parent.mkdir(parents=True, exist_ok=True)
    with answer_key.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["scenario", "kind", "account_or_party", "amount", "posting_date", "expected", "what_it_shows"])
        for p in PLANTED + TRAPS:
            w.writerow([p[0], "JE", p[1], f"{p[2]:.2f}", p[4].isoformat(), p[9], p[10]])
        w.writerow(["BD-DIVIDEND-ROUND", "JE", "J1010", f"{DIVIDEND:.2f}", "2024-12-18", "Rule4",
                    "A legitimate, board-approved round dividend: flagged for the reviewer to clear, not a variance"])
        w.writerow(["BD-ALLOW-LISTED-DEPRECIATION", "JE", "M1330/E590", "", "month-ends", "none",
                    "24 SYSTEM-BATCH depreciation postings, some on a Friday or Saturday: allow-listed, never flagged"])
        w.writerow(["BD-RECON-B210", "Reconciliation", "B210", "432000.00", "", "difference",
                    "AR sub-ledger Tk 4.32 lakh below the GL: unrecorded credit note"])
        w.writerow(["BD-SOD-U02", "SoD", "U02", "", "", "flagged", "JE approval + payment release + bank reconciliation"])
        w.writerow(["BD-SOD-U04", "SoD", "U04", "", "", "flagged", "Vendor bank-detail edit then invoice approval, same vendor"])
        w.writerow(["BD-SOD-U06", "SoD", "U06", "", "", "flagged", "Approved own invoice entry"])
        w.writerow(["BD-CONF-NORDLICHT", "Confirmation", "Nordlicht Apparel GmbH", "", "", "NoResponse-Positive", ""])
        w.writerow(["BD-CONF-ATLANTIC", "Confirmation", "Atlantic Basics Inc", "1215600.00", "", "AmountDisagreement", ""])
        w.writerow(["BD-CONF-RUPKATHA", "Confirmation", "Rupkatha Fashions Ltd", "", "",
                    "NegativeConfirmationOnSignificantBalance", "Text names BDT, not GBP"])
        w.writerow(["BD-CONF-HANGZHOU", "Confirmation", "Hangzhou Fine Fabrics Co (via LC)", "", "", "NoResponse-Positive", ""])
        w.writerow(["BD-TIEOUT-CLEAN", "Tie-out", "all", "", "", "PASS",
                    "Every account ties: the BD sample runs the full binder without an override"])
    print(f"Wrote {b08} ({len(gl)} GL lines) and {answer_key}")


PBC_LIST = """# Prepared-By-Client (PBC) Request List
**Client:** Bonolota Knit Composite Ltd (fictional sample)
**Engagement:** Statutory audit under the Companies Act 1994 — year ended 30 June 2025
**Requested by:** Engagement team, [Audit Firm], per the ISAs as adopted in Bangladesh
**Fieldwork start date:** 2025-08-17

Please provide the items below via the shared portal by the due date shown. Item numbers correspond to our workpaper index. Amounts in Bangladesh Taka (BDT).

---

**General**
1. Signed trial balance as at 30 June 2025, with comparative 30 June 2024 — due 2025-07-24
2. General ledger detail (all accounts) for FY2024-25, in exportable format — due 2025-07-24
3. Prior-year audit file schedules and the FY2023-24 audited financial statements (DVS reference) — due 2025-07-24
4. Board and AGM minutes for FY2024-25 and to date, including the dividend resolution of 18 December 2024 — due 2025-07-31
5. RJSC filings: latest annual return (Schedule X) and Form XII for any director changes — due 2025-07-31
6. TIN, BIN (VAT registration), trade licence, IRC/ERC and Bonded Warehouse licence — due 2025-07-31

**A — Cash and bank**
7. Bank statements for all accounts (BDT, ERQ and FC) as at 30 June 2025 — due 2025-07-24
8. Bank confirmation authorisation letters (we will send confirmations directly) — due 2025-07-17
9. Bank reconciliations for all accounts as at 30 June 2025, with the outstanding cheque list — due 2025-07-31
10. bKash merchant wallet statement for the year and the agreement with the MFS provider — due 2025-07-31

**B — Receivables**
11. Export receivables ageing by buyer and LC/contract, with proceeds realised after year-end — due 2025-07-24
12. Export documents for June 2025 shipments (EXP forms, bills of lading, commercial invoices) — due 2025-07-31
13. Expected credit loss provision matrix and calculation — due 2025-07-31
14. Customer confirmation authorisation letters — due 2025-07-17

**C — Inventory**
15. Inventory listing by store and category as at 30 June 2025, and the bond register reconciliation — due 2025-07-24
16. Stock count instructions and count sheets (we attended the count on 2025-06-30) — due 2025-07-17
17. Slow-moving and obsolete inventory analysis supporting the provision — due 2025-07-31

**D — Tax and VAT**
18. Income tax return for the income year 2023-24 (acknowledgement slip) and assessment orders — due 2025-07-31
19. Advance income tax schedule: AIT deducted on export proceeds, with certificates — due 2025-07-31
20. VAT returns (Mushak 9.1) for July 2024 to June 2025 and the VAT current account reconciliation — due 2025-07-31
21. TDS and VDS deposit challans for the year, with the withholding tax return — due 2025-07-31

**E — Fixed assets**
22. Fixed asset register and roll-forward for the year, by category — due 2025-07-24
23. Capital expenditure approvals over BDT 50,00,000 (compactor and stenter upgrade) — due 2025-07-31

**G/H — Payables, accruals and payroll**
24. Local supplier ageing and the import (back-to-back LC) liability schedule with LC numbers — due 2025-07-24
25. Payroll registers for June 2025, festival bonus calculations (Eid-ul-Fitr and Eid-ul-Adha) — due 2025-07-31
26. WPPF calculation, trust deed and evidence of payment to the trustee for FY2023-24 — due 2025-07-31
27. Provident fund trust reconciliation and remittance evidence — due 2025-07-31

**I — Borrowings and leases**
28. Term loan and EDF loan sanction letters, repayment schedules and the bank's CIB report — due 2025-07-31
29. Lease agreements and the IFRS 16 lease liability calculation — due 2025-07-31

**P — Related parties**
30. Schedule of transactions and balances with Bonolota Washing Ltd and the directors, with board approvals — due 2025-07-31
"""

if __name__ == "__main__":
    build()
