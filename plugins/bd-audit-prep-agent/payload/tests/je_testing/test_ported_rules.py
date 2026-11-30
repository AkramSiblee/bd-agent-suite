"""R13-R15 were ported from the audit-prep module's JE rules when JE testing was
consolidated into this engine. Each must (a) fire with a stated reason, (b) stay
quiet on clean entries, and (c) say NOT PERFORMED -- never pass silently -- when
the data or configuration it needs is missing."""
import pandas as pd

from audit_suite.je_testing.ingestion import apply_mapping
from audit_suite.je_testing.rule_engine import ALL_RULE_IDS, RULE_REGISTRY, build_je_headers
from audit_suite.je_testing.rules import r13_related_party, r14_large_no_doc_ref, r15_restricted_account_role


def _ctx(config, **extra):
    return {"config": config, "reference_tables": {}, "data_completeness_notes": [], **extra}


def test_registry_and_ids_cover_r13_to_r15():
    assert {r13_related_party, r14_large_no_doc_ref, r15_restricted_account_role} <= set(RULE_REGISTRY)
    assert ALL_RULE_IDS[-1] == "R15" and len(ALL_RULE_IDS) == 15


# ---- R13 ------------------------------------------------------------------------
def test_r13_not_performed_until_configured(base_config):
    ctx = _ctx(base_config)
    hdr = pd.DataFrame([{"je_id": "JE-1", "amount": 100.0, "account_codes": ["1600"], "description": "intercompany loan"}])
    assert r13_related_party.evaluate(hdr, ctx) == []
    assert any("R13" in n and "NOT PERFORMED" in n for n in ctx["data_completeness_notes"])


def test_r13_flags_account_name_and_keyword_with_reasons(base_config):
    cfg = {**base_config, "related_party_accounts": ["1600"], "related_party_names": ["Northwind Holdings"],
           "related_party_keywords": ["intercompany"]}
    hdr = pd.DataFrame([
        {"je_id": "ACCT", "amount": 1.0, "account_codes": ["1600", "1000"], "description": "funding", "counterparty": None},
        {"je_id": "NAME", "amount": 1.0, "account_codes": ["4000"], "description": "sale", "counterparty": "Northwind Holdings Ltd"},
        {"je_id": "KW", "amount": 1.0, "account_codes": ["5000"], "description": "Intercompany recharge", "counterparty": None},
        {"je_id": "CLEAN", "amount": 1.0, "account_codes": ["5000"], "description": "office supplies", "counterparty": "Staples"},
    ])
    flags = {f["je_id"]: f for f in r13_related_party.evaluate(hdr, _ctx(cfg))}
    assert set(flags) == {"ACCT", "NAME", "KW"}
    assert "1600" in flags["ACCT"]["trigger_values"]["reasons"][0]
    assert "northwind holdings" in flags["NAME"]["trigger_values"]["reasons"][0]
    assert all(f["rule_id"] == "R13" and f["weight"] == cfg["rule_weights"]["R13"] for f in flags.values())


# ---- R14 ------------------------------------------------------------------------
def test_r14_not_performed_without_document_reference_column(base_config):
    ctx = _ctx(base_config, available_optional_fields=set())
    hdr = pd.DataFrame([{"je_id": "JE-1", "amount": 999999.0, "document_reference": None}])
    assert r14_large_no_doc_ref.evaluate(hdr, ctx) == []
    assert any("R14" in n and "no supporting-document reference column" in n for n in ctx["data_completeness_notes"])


def test_r14_flags_only_large_entries_with_blank_reference(base_config):
    cfg = {**base_config, "large_entry_no_doc_threshold": 50000}
    hdr = pd.DataFrame([
        {"je_id": "BIG-BLANK", "amount": 75000.0, "document_reference": None},
        {"je_id": "BIG-REF", "amount": 75000.0, "document_reference": "INV-1001"},
        {"je_id": "SMALL-BLANK", "amount": 400.0, "document_reference": None},
        {"je_id": "BIG-CREDIT", "amount": -80000.0, "document_reference": "  "},
    ])
    flags = r14_large_no_doc_ref.evaluate(hdr, _ctx(cfg, available_optional_fields={"document_reference"}))
    assert {f["je_id"] for f in flags} == {"BIG-BLANK", "BIG-CREDIT"}


# ---- R15 ------------------------------------------------------------------------
ROSTER = pd.DataFrame([{"Preparer_ID": "ctrl1", "Role": "Financial Controller"},
                       {"Preparer_ID": "clerk1", "Role": "AP Clerk"}])
COA = pd.DataFrame([{"Account_Code": "1590", "Account_Category": "Contra-Asset"},
                    {"Account_Code": "5000", "Account_Category": "Expense"}])


def test_r15_flags_unauthorised_role_on_restricted_category(base_config):
    ctx = _ctx(base_config, reference_tables={"preparer_roster_sheet": ROSTER, "chart_of_accounts_sheet": COA})
    hdr = pd.DataFrame([
        {"je_id": "CLERK-CONTRA", "preparer_id": "clerk1", "account_codes": ["1590", "5000"]},
        {"je_id": "CTRL-CONTRA", "preparer_id": "ctrl1", "account_codes": ["1590", "5000"]},
        {"je_id": "UNKNOWN-CONTRA", "preparer_id": "ghost", "account_codes": ["1590"]},
        {"je_id": "CLERK-EXPENSE", "preparer_id": "clerk1", "account_codes": ["5000", "2000"]},
    ])
    flags = {f["je_id"]: f for f in r15_restricted_account_role.evaluate(hdr, ctx)}
    assert set(flags) == {"CLERK-CONTRA", "UNKNOWN-CONTRA"}
    assert flags["CLERK-CONTRA"]["trigger_values"]["role"] == "AP Clerk"
    assert flags["UNKNOWN-CONTRA"]["trigger_values"]["role"] == "not on roster"


def test_r15_not_performed_without_roster(base_config):
    ctx = _ctx(base_config, reference_tables={"chart_of_accounts_sheet": COA})
    assert r15_restricted_account_role.evaluate(pd.DataFrame([{"je_id": "X", "preparer_id": "a", "account_codes": ["1590"]}]), ctx) == []
    assert any("R15" in n and "Preparer_Roster" in n for n in ctx["data_completeness_notes"])


# ---- ingestion carries the optional fields through to JE headers ----------------
def test_optional_columns_auto_detected_and_carried_to_headers():
    raw = pd.DataFrame([
        {"Document Number": "J1", "Posting Date": "2026-01-05", "Created By": "u1", "GL Account": "1000",
         "Debit Amt": 100.0, "Credit Amt": 0.0, "Text": "x", "Supporting Doc Ref": "", "Counterparty": "Acme"},
        {"Document Number": "J1", "Posting Date": "2026-01-05", "Created By": "u1", "GL Account": "2000",
         "Debit Amt": 0.0, "Credit Amt": 100.0, "Text": "x", "Supporting Doc Ref": "INV-9", "Counterparty": ""},
    ])
    mapped, issues, report = apply_mapping(raw, {})
    assert {"document_reference", "counterparty"} <= set(mapped.columns)
    mapped["posting_date"] = pd.to_datetime(mapped["posting_date"]).dt.date
    hdr = build_je_headers(mapped)
    assert hdr.loc[0, "document_reference"] == "INV-9"      # first non-blank across lines
    assert hdr.loc[0, "counterparty"] == "Acme"
    assert hdr.loc[0, "account_codes"] == ["1000", "2000"]
