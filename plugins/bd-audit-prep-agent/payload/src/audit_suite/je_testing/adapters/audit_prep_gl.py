"""Feed the audit-prep engagement's GL into the JE engine, so the suite tests one
GL population once (the binder delegates JE testing to this module).

Reads an audit-prep engagement folder (A1/A2 workbook, optional A7 access log,
engagement_config.yaml) and writes a workbook in the JE engine's documented
input layout (IO Spec Section 4 column names + reference sheets), plus an
engagement config overlay derived from the audit-prep settings.

What it maps                         from
  GL_Journal_Entries                 A2 GL detail: D/C indicator -> debit/credit columns,
                                     supporting_doc_ref -> document reference
  Chart_of_Accounts                  A1 trial balance account_type -> Account_Category
  Preparer_Roster                    A7 ROLE_DEFINITION rows (role; JE Prepare permission)
  Holiday_Calendar                   core.calendars list for jurisdiction_country (knowledge/calendars/)
  Entity_Structure / Fiscal_Calendar engagement_config.yaml

What it never does: invent data. A single-sided GL extract (one line per entry,
no contra) stays single-sided -- the JE engine then discloses those entries as
unbalanced (E002) and rules that need both legs (R06) have nothing to pair. That
is the honest result for that extract; fabricating contra lines would not be.
"""
from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

import pandas as pd
import yaml

from audit_suite.core import calendars
from audit_suite.je_testing.config_utils import merge_configs

GL_SHEET = "GL_Journal_Entries"


def _entry_type(row) -> str:
    preparer = str(row.get("prepared_by") or "")
    desc = str(row.get("description") or "").lower()
    if preparer.upper() == "SYSTEM-BATCH" or "recurring" in desc:
        return "recurring"
    return "manual" if str(row.get("source_module") or "").startswith("Manual") else "system"


def build(data_dir: Path, out_workbook: Path, out_config: Path, settings: Path | None = None) -> dict:
    """`settings` is the audit-prep engagement settings as YAML (the suite exports it there from
    Engagement_Settings.xlsx); by default, engagement_config.yaml in data_dir."""
    data_dir = Path(data_dir)
    cfg = yaml.safe_load(Path(settings or data_dir / "engagement_config.yaml").read_text(encoding="utf-8"))
    files = cfg.get("input_files", {})
    tbgl = data_dir / files.get("trial_balance_and_gl_workbook", "A1_A2_TrialBalance_and_GLDetail.xlsx")
    tb = pd.read_excel(tbgl, sheet_name=files.get("trial_balance_sheet", "A1_Trial_Balance"))
    gl = pd.read_excel(tbgl, sheet_name=files.get("gl_detail_sheet", "A2_GL_Detail"))
    entity = cfg.get("entity_id", "ENTITY-01")
    currency = cfg.get("functional_currency", "UNK")

    is_debit = gl["debit_credit"].astype(str).str.upper().str.startswith("D")
    posting = pd.to_datetime(gl["posting_date"])
    je = pd.DataFrame({
        "Document Number": gl["entry_id"].astype(str),
        "Line Item": gl.groupby("entry_id").cumcount() + 1,
        "Posting Date": posting.dt.date,
        "Created By": gl["prepared_by"],
        "Approved By": gl["approved_by"],
        "GL Account": gl["account_number"].astype(str),
        "Debit Amt": gl["amount"].where(is_debit, 0.0).astype(float),
        "Credit Amt": gl["amount"].where(~is_debit, 0.0).astype(float),
        "Currency Code": currency,
        "Text": gl["description"],
        "Doc Type": gl.apply(_entry_type, axis=1),
        "Module": gl["source_module"],
        "Fiscal Period": posting.dt.strftime("%Y-%m"),
        "Company Code": entity,
        "Supporting Doc Ref": gl["supporting_doc_ref"],
    })
    coa = pd.DataFrame({"Account_Code": tb["account_number"].astype(str), "Account_Name": tb["account_name"],
                        "Account_Category": tb["account_type"]})
    entities = pd.DataFrame([{"Company_Code": entity, "Entity_ID": entity, "Entity_Name": cfg.get("client_name", entity),
                              "Country": cfg.get("jurisdiction_country", ""), "Currency": currency,
                              "Acquisition_Date": None}])
    fy_start, fy_end = pd.Timestamp(cfg["fiscal_period_start"]), pd.Timestamp(cfg["fiscal_period_end"])
    months = pd.period_range(fy_start, fy_end, freq="M")
    fiscal = pd.DataFrame({"Fiscal_Period": [str(m) for m in months],
                           "Period_Start": [m.start_time.date() for m in months],
                           "Period_End": [m.end_time.date() for m in months]})
    sheets = {GL_SHEET: je, "Chart_of_Accounts": coa, "Entity_Structure": entities, "Fiscal_Calendar": fiscal}

    notes = []
    access = data_dir / files.get("access_log_workbook", "A7_Access_Activity_Log.xlsx")
    if access.is_file():
        log = pd.read_excel(access, sheet_name=files.get("access_log_sheet", 0))
        roles = log[log["action_type"].astype(str).str.upper() == "ROLE_DEFINITION"]
        sheets["Preparer_Roster"] = pd.DataFrame({
            "Preparer_ID": roles["user_id"], "Name": roles["name"], "Entity_ID": entity, "Role": roles["role"],
            "Department": "", "Normally_Posts_JEs": roles["permission_scope"].astype(str).str.contains(
                "JE Prepare", case=False).map({True: "Y", False: "N"})})
    else:
        notes.append("No A7 access log: Preparer_Roster omitted, so R11(b) and R15 will report NOT PERFORMED.")
    country = cfg.get("jurisdiction_country")
    known = calendars.holidays(country)
    if known:
        sheets["Holiday_Calendar"] = pd.DataFrame({"Date": sorted(known), "Holiday_Name": [known[d] for d in sorted(known)],
                                                   "Applies_To": "Both"})
    note = calendars.calendar_note(country)
    if note:
        notes.append(note.replace("weekends only", "R04 checks weekends only"))

    out_workbook = Path(out_workbook); out_workbook.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(out_workbook) as xw:
        for name, df in sheets.items():
            df.to_excel(xw, sheet_name=name, index=False)

    jt = cfg.get("je_testing", {})
    mat = cfg.get("materiality", {})
    overlay = {
        "performance_materiality": mat.get("performance"),
        "period_end_dates": [m.end_time.date().isoformat() for m in months],
        "large_entry_no_doc_threshold": jt.get("large_entry_no_doc_threshold"),
    }
    overlay = {k: v for k, v in overlay.items() if v is not None}
    out_config = Path(out_config); out_config.parent.mkdir(parents=True, exist_ok=True)
    out_config.write_text("# Derived from the audit-prep engagement_config.yaml by audit_suite.je_testing.adapters.audit_prep_gl\n"
                          + yaml.safe_dump(overlay, sort_keys=False), encoding="utf-8")
    single_sided = int((je.groupby("Document Number").size() == 1).sum())
    if single_sided:
        notes.append(f"{single_sided} of {je['Document Number'].nunique()} entries are single-line (no contra leg in the "
                     "extract); the JE engine will disclose them as unbalanced (E002) and R06 cannot pair accounts.")
    return {"workbook": out_workbook, "config_overlay": out_config, "sheet": GL_SHEET, "notes": notes,
            "entries": int(je["Document Number"].nunique())}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Convert an audit-prep engagement GL into JE-engine input.")
    p.add_argument("--data-dir", required=True, type=Path, help="audit-prep engagement folder (A1/A2, A7, engagement_config.yaml)")
    p.add_argument("--settings", type=Path, default=None,
                   help="audit-prep engagement settings as YAML (default: engagement_config.yaml in --data-dir)")
    p.add_argument("--out-dir", required=True, type=Path, help="where to write the JE input workbook and config")
    p.add_argument("--base-config", required=True, type=Path, help="JE default config (config/default_config.yaml)")
    p.add_argument("--engagement-config", type=Path, default=None,
                   help="optional JE overlay with engagement-specific values (related-party accounts, restricted accounts ...)")
    a = p.parse_args(argv)
    res = build(a.data_dir, a.out_dir / "je_input.xlsx", a.out_dir / "derived_config.yaml", a.settings)
    merge_configs(a.base_config, res["config_overlay"], a.engagement_config, out=a.out_dir / "config_used.yaml")
    print(f"JE input: {res['workbook']} ({res['entries']} entries, sheet {res['sheet']})")
    print(f"Config:   {a.out_dir / 'config_used.yaml'}")
    for n in res["notes"]:
        print(f"Note: {n}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
