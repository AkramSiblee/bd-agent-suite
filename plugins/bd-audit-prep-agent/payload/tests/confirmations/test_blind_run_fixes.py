"""Regressions for the findings of the blind QA run on 2026-11-05 (tests/confirmations/fixtures/
Meridian_blind_run_2026-11-05.md): related parties under another spelling, prior-year exceptions, oral and
unevidenced replies, negative replies stating a different balance, unsolicited replies, request-vs-GL differences,
per-rate FX sources, currency mismatches, reply details on the letters, legal letter content, undraftable requests,
the remembered dispatch date and the renamed input workbook."""
import csv
import datetime as dt
import shutil

import docx
import openpyxl
import pytest

from audit_suite.confirmations import main as conf_main
from audit_suite.confirmations import rules
from audit_suite.confirmations.intake import load_all
from audit_suite.confirmations.matching import normalize_name, related_party_match
from audit_suite.core.paths import input_dir

SRC = input_dir("confirmations")
BOOK = SRC / "confirmation-management-input-package.xlsx"
LOG = SRC / "sample-response-log.csv"
DISPATCH, AS_OF = dt.date(2025, 12, 15), dt.date(2026, 1, 30)


def _run(tmp_path, book=BOOK, log=LOG):
    out = tmp_path / "out"
    assert conf_main.run(book, "workpaper", responses=log, dispatch_date=DISPATCH, as_of=AS_OF,
                         out_path=out / "Workpaper.xlsx") == 0
    wb = openpyxl.load_workbook(out / "Workpaper.xlsx")
    letters = docx.Document(out / f"Confirmation_Letters_{DISPATCH.isoformat()}.docx")
    return wb, "\n".join(p.text for p in letters.paragraphs), out


def _sheet_text(ws):
    return "\n".join(" | ".join(str(v) for v in r if v is not None) for r in ws.iter_rows(values_only=True))


def _tracker_status(wb, tab, ref):
    ws = wb[tab]
    rows = list(ws.iter_rows(values_only=True))
    hdr_i = next(i for i, r in enumerate(rows) if r and "Status" in [str(x) for x in r])
    hdr = [str(x) for x in rows[hdr_i]]
    return [r[hdr.index("Status")] for r in rows[hdr_i + 1:] if r and any(str(x) == ref or str(x).endswith(ref) for x in r if x)]


def _with_log(tmp_path, extra_rows, drop=()):
    rows = list(csv.DictReader(LOG.open(encoding="utf-8")))
    rows = [r for r in rows if r["Record Reference"] not in drop] + extra_rows
    path = tmp_path / "responses.csv"
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in w.fieldnames})
    return path


def _edit_book(tmp_path, fn):
    path = tmp_path / "book.xlsx"
    shutil.copy(BOOK, path)
    wb = openpyxl.load_workbook(path)
    fn(wb)
    wb.save(path)
    return path


@pytest.fixture(scope="module")
def sample(tmp_path_factory):
    return _run(tmp_path_factory.mktemp("sample"))


# --- related parties --------------------------------------------------------------------------------------------
@pytest.mark.parametrize("listed", ["Vantage Point Holdings, L.L.C.", "VANTAGE POINT HOLDINGS LTD.",
                                    "The Vantage Point Holdings Company", "Vantage-Point Holdings"])
def test_related_party_found_under_another_spelling(tmp_path, listed):
    def edit(wb):
        ws = wb["Related Party List"]
        for r in range(4, ws.max_row + 1):
            if str(ws.cell(r, 2).value).startswith("Vantage"):
                ws.cell(r, 2, listed)
    result = load_all(_edit_book(tmp_path, edit))
    assert any(i.reference == "Vantage Point Holdings LLC" and "Related Party List" in i.description for i in result.issues)


def test_name_normalisation_and_no_false_match():
    assert normalize_name("Smith Family Trading Pty. Ltd.") == "smith family trading"
    assert related_party_match("Northgate Distribution PLC", ["Northgate Holdings"]) is None


def test_legal_matter_naming_a_related_party_is_flagged(tmp_path):
    def edit(wb):
        ws = wb["Legal Confirmation Population"]
        ws.cell(4, 4, "Contract dispute with Vantage Point Holdings over supply terms")
    result = load_all(_edit_book(tmp_path, edit))
    assert any("Matter description names 'Vantage Point Holdings LLC'" in i.description for i in result.issues)


# --- prior year ------------------------------------------------------------------------------------------------
def test_prior_year_exceptions_are_linked_and_open_ones_reach_eqcr(sample):
    wb, _, _ = sample
    sched = _sheet_text(wb["Exception Schedule"])
    assert "Prior-year confirmation exception (still open / expected to recur)" in sched
    assert "Coastal Machine Works" in sched and "This year: Coastal Machine Works" in sched
    assert "Recurring from prior year: Coastal Machine Works" in _sheet_text(wb["Cover"])


# --- replies ---------------------------------------------------------------------------------------------------
def test_oral_reply_and_unevidenced_platform_reply_are_not_relied_on(tmp_path):
    log = _with_log(tmp_path, [
        {"Record Reference": "Continental Trust Bank / SWAP-1187", "Currency": "USD", "Response Received Date": "2026-01-10",
         "Response Channel": "Phone", "Confirmed Balance": "-18400"},
        {"Record Reference": "Barclays Bank UK / USD-DEP-2291", "Currency": "USD", "Response Received Date": "2026-01-10",
         "Response Channel": "Platform", "Confirmed Balance": "95000"}])
    wb, _, _ = _run(tmp_path, log=log)
    assert all("Clean" not in str(s) for s in _tracker_status(wb, "Bank Tracker", "SWAP-1187"))
    assert all("Clean" not in str(s) for s in _tracker_status(wb, "Bank Tracker", "USD-DEP-2291"))
    sched = _sheet_text(wb["Exception Schedule"])
    assert "not a written confirmation" in sched and "no matching row in the e-confirmation platform export" in sched


def test_negative_reply_stating_another_balance_is_a_disagreement(tmp_path):
    log = _with_log(tmp_path, [{"Record Reference": "Desert Ridge Equipment LLC", "Currency": "USD",
                                "Response Received Date": "2026-01-10", "Response Channel": "Email",
                                "Sender Email": "ar@desertridgeequip.com", "Confirmed Balance": "15000"}])
    wb, _, _ = _run(tmp_path, log=log)
    assert all("Clean" not in str(s) for s in _tracker_status(wb, "AR Tracker", "Desert Ridge Equipment LLC"))


def test_unsolicited_reply_is_escalated(sample):
    wb, _, _ = sample
    rows = [r for r in wb["Exception Schedule"].iter_rows(values_only=True) if r and "Pinnacle Commerce Bank / 55-0192" in [str(x) for x in r]]
    assert rows and any("TIER 0" in " ".join(str(x) for x in r).upper() for r in rows)


def test_request_that_differed_from_gl_is_not_clean(sample):
    wb, _, _ = sample
    assert all("Clean" not in str(s) for s in _tracker_status(wb, "AR Tracker", "Harborview Industrial Parts LLC"))


# --- FX and currency -------------------------------------------------------------------------------------------
def test_each_translation_cites_its_own_rate_source(sample):
    wb, _, _ = sample
    assert "(illustrative)" in _sheet_text(wb["Reconciliation Detail"])


def test_rate_without_a_source_is_not_used(tmp_path):
    def edit(wb):
        ws = wb["FX Rates"]
        for r in range(4, ws.max_row + 1):
            if ws.cell(r, 1).value == "GBP":
                ws.cell(r, 4).value = None
    wb, _, _ = _run(tmp_path, book=_edit_book(tmp_path, edit))
    assert "No sourced FX rate supplied for GBP" in _sheet_text(wb["Exception Schedule"])


def test_currency_mismatch_with_gl_blocks_the_letter(tmp_path):
    def edit(wb):
        ws = wb["Bank Confirmation Population"]
        for r in range(4, ws.max_row + 1):
            if ws.cell(r, 5).value == "USD-DEP-2291":
                ws.cell(r, 7, "GBP")
    _, letters, _ = _run(tmp_path, book=_edit_book(tmp_path, edit))
    assert "GBP 95,000.00" not in letters


# --- letters ---------------------------------------------------------------------------------------------------
def test_letters_carry_reply_details_and_client_signatory(sample):
    _, letters, _ = sample
    assert "Our auditors' reply details:" in letters and "Fennimore & Okafor LLP" in letters
    assert "confirmations@fennimore-okafor.example" in letters and "For and on behalf of Meridian Supply Co." in letters
    assert "enclosed envelope" not in letters and "Dear Sirs" not in letters and "Audit Practices Board" not in letters
    assert "No reply to us directly satisfies" not in letters


def test_legal_letters_by_jurisdiction_and_bring_down_date(sample):
    _, letters, _ = sample
    assert "Joint Policy Statement of the Canadian Bar Association" in letters        # Canadian component
    assert "unasserted possible claim" in letters                                       # US component
    assert "evaluation of the likelihood of an unfavourable outcome" in letters
    assert "USD 450,000.00" in letters
    assert "Date: 2026-02-10" in letters                                                # bring-down at the cutoff


def test_letters_without_reply_details_say_so(tmp_path):
    def edit(wb):
        ws = wb["Engagement Setup"]
        for r in range(5, ws.max_row + 1):
            if ws.cell(r, 2).value in ("Audit Firm Name", "Auditor Reply Email"):
                ws.cell(r, 3).value = None
    _, letters, _ = _run(tmp_path, book=_edit_book(tmp_path, edit))
    assert "[AUDITOR REPLY EMAIL — complete before sending]" in letters


def test_request_for_an_unsupported_jurisdiction_reaches_the_exception_schedule(tmp_path):
    def edit(wb):
        ws = wb["Bank Confirmation Population"]
        ws.cell(5, 2, "AU-ASA")
    wb, _, _ = _run(tmp_path, book=_edit_book(tmp_path, edit))
    sched = _sheet_text(wb["Exception Schedule"])
    assert "Request not drafted: No bank confirmation form for jurisdiction 'AU-ASA'" in sched
    assert "Jurisdiction enum" not in sched


# --- dates and file names --------------------------------------------------------------------------------------
def test_dispatch_date_is_remembered_between_runs(tmp_path):
    out = tmp_path / "o" / "Workpaper.xlsx"
    assert conf_main.run(BOOK, "dispatch", dispatch_date=DISPATCH, out_path=out) == 0
    assert conf_main.run(BOOK, "dispatch", out_path=out) == 0
    assert (out.parent / f"Confirmation_Letters_{DISPATCH.isoformat()}.docx").exists()
    assert '"dispatch_date": "2025-12-15"' in (out.parent / "dispatch_state.json").read_text(encoding="utf-8")


def test_input_workbook_under_another_name_is_found(tmp_path):
    from audit_suite.core.manifest import load_manifest, write_template
    from audit_suite.core.registry import REGISTRY
    home = tmp_path / "eng"
    inp = home / "Input" / "04_Confirmations"
    inp.mkdir(parents=True)
    shutil.copy(BOOK, inp / "Confirmation_Input_Package.xlsx")
    shutil.copy(LOG, inp / "Confirmation_Response_Log.csv")
    write_template(home, "T")
    m = load_manifest(home)
    plan = REGISTRY["confirmations"].plan(home, dict(m.modules["confirmations"]), m)
    assert plan.steps and str(inp / "Confirmation_Input_Package.xlsx") in plan.steps[0].argv
    assert any(a.endswith("Confirmation_Response_Log.csv") for a in plan.steps[0].argv)
