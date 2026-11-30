"""Suite layer: manifest validation, orchestration in audit order, delegation,
fail-closed propagation, and the Suite Index. Uses a throwaway engagement home
built from the repository's sample engagement, so the repo's sample folders are never written."""
import json
import shutil
from pathlib import Path

import openpyxl
import pytest
import yaml

from audit_suite.cli import main as cli
from audit_suite.core import orchestrator as orch
from audit_suite.core.manifest import ManifestError, load_manifest
from audit_suite.core.paths import MODULE_FOLDERS, input_dir, output_dir, suite_output_dir, suite_working_dir, working_dir
from audit_suite.core.registry import REGISTRY


@pytest.fixture(scope="module")
def home(tmp_path_factory):
    h = tmp_path_factory.mktemp("suite") / "engagement"
    assert cli(["init", str(h), "--name", "Test Engagement", "--with-samples"]) == 0
    return h


def _set(home, module, **settings):
    p = home / "suite.yaml"
    data = yaml.safe_load(p.read_text(encoding="utf-8"))
    data["modules"][module].update(settings)
    p.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")


def test_init_writes_manifest_and_input_output_layout(home):
    m = load_manifest(home)
    assert m.name == "Test Engagement"
    assert all(m.enabled(k) for k in REGISTRY)
    for module, folder in MODULE_FOLDERS.items():
        assert (home / "Input" / folder).is_dir() and not list((home / "Input" / folder).rglob("README.md"))
        assert (home / "Output" / folder).is_dir() and not list((home / "Output" / folder).rglob("README.md"))
        assert (home / "Working" / folder).is_dir()
    assert (input_dir("leases", home) / "contracts").is_dir()
    guide = (home / "Folder_Guide.txt").read_text(encoding="utf-8")
    assert "Put in Input/06_Revenue_Contracts:" in guide and "Output/08_Audit_Prep_Binder" in guide


def test_init_without_samples_creates_empty_layout_and_blocks_cleanly(tmp_path):
    h = tmp_path / "Client_ABC"
    assert cli(["init", str(h)]) == 0
    assert sorted(p.name for p in (h / "Input").iterdir()) == sorted(MODULE_FOLDERS.values())
    assert (input_dir("leases", h) / "contracts").is_dir() and (input_dir("pbc", h) / "audit_programs").is_dir()
    res = orch.run(h, write_index=False)
    assert all(m.status == orch.BLOCKED for m in res.modules), [(m.module, m.status) for m in res.modules]
    # every block names the exact folder to fill
    assert all("Input/" in m.detail for m in res.modules)


def test_old_workspace_settings_get_a_helpful_error(tmp_path):
    (tmp_path / "suite.yaml").write_text("modules:\n  leases:\n    engagement: sample_engagement\n", encoding="utf-8")
    with pytest.raises(ManifestError, match="Input/05_Leases"):
        load_manifest(tmp_path)


def test_init_refuses_to_overwrite(home):
    assert cli(["init", str(home)]) == 1


def test_manifest_rejects_unknown_settings(tmp_path):
    (tmp_path / "suite.yaml").write_text("modules:\n  leases:\n    engagment: x\n", encoding="utf-8")
    with pytest.raises(ManifestError, match="unknown setting"):
        load_manifest(tmp_path)
    (tmp_path / "suite.yaml").write_text("modules:\n  payroll: {}\n", encoding="utf-8")
    with pytest.raises(ManifestError, match="unknown module"):
        load_manifest(tmp_path)


def test_missing_manifest_is_explained(tmp_path):
    with pytest.raises(ManifestError, match="audit-suite init"):
        load_manifest(tmp_path)


def test_fail_closed_tie_out_break_surfaces_as_halted(home):
    _set(home, "audit_prep", continue_on_tie_out_failure=False)
    res = orch.run(home, only=["audit_prep"])
    prep = next(m for m in res.modules if m.module == "audit_prep")
    assert prep.status == orch.HALTED
    assert "Tie-out break" in prep.detail


def test_full_run_in_audit_order_with_delegation(home):
    _set(home, "audit_prep", continue_on_tie_out_failure=True)
    res = orch.run(home)
    by = {m.module: m for m in res.modules}
    assert [m.module for m in res.modules] == ["risk_memo", "fraud_risk", "pbc", "confirmations", "leases",
                                                "revenue", "je_testing", "audit_prep"]
    assert by["confirmations"].status == orch.COMPLETED and by["confirmations"].outputs
    assert by["pbc"].status == orch.AWAITING           # chase drafting is analyst-led by design
    assert by["fraud_risk"].status == orch.COMPLETED   # demo uses the sample's worked-example judgment
    assert any(p.name.endswith("FraudBrainstorming_Memo.docx") for p in by["fraud_risk"].outputs)
    assert by["revenue"].status == orch.AWAITING       # five-step review is done in Claude Code
    assert by["je_testing"].status == orch.COMPLETED
    assert any(p.name == "flagged_jes_workpaper.xlsx" for p in by["je_testing"].outputs)
    assert by["audit_prep"].status == orch.COMPLETED
    # JE testing is NOT delegated: the binder's built-in JE testing stays the system of record.
    assert by["audit_prep"].detail.startswith("Confirmation/PBC steps delegated to: confirmations, pbc.")
    assert "je" not in by["audit_prep"].detail.lower().split("delegated to:")[1]
    # the binder records that the dedicated modules did those steps
    binder = next(p for p in by["audit_prep"].outputs if p.suffix == ".xlsx")
    wb = openpyxl.load_workbook(binder)
    assert wb["01_PBC_Tracker"].cell(2, 1).value.startswith("DELEGATED")
    assert wb["Confirmation_Exceptions"].cell(2, 1).value.startswith("DELEGATED")
    assert not str(wb["JE_Testing_Exceptions"].cell(2, 1).value or "").startswith("DELEGATED")
    assert wb["JE_Testing_Exceptions"].max_row > 2          # built-in JE results are in the binder
    # every deliverable lands in that module's Output folder
    for m in res.modules:
        assert all(output_dir(m.module, home) in p.parents for p in m.outputs), m.module
    # the index exists (in Output/00_Suite_Index) and registers hashed inputs
    assert res.index_path.parent == suite_output_dir(home)
    idx = openpyxl.load_workbook(res.index_path)
    assert {"Suite_Index", "Run_Log", "Input_Register"} <= set(idx.sheetnames)
    hashes = [r[3] for r in idx["Input_Register"].iter_rows(min_row=2, values_only=True)]
    assert hashes and all(len(h) == 64 for h in hashes)


def test_disabled_dedicated_module_means_no_delegation(home):
    _set(home, "pbc", enabled=False)
    try:
        res = orch.run(home, only=["pbc", "confirmations", "audit_prep"])
        prep = next(m for m in res.modules if m.module == "audit_prep")
        assert prep.status == orch.COMPLETED
        assert "delegated to: confirmations." in prep.detail      # PBC ran built-in instead
        binder = next(p for p in prep.outputs if p.suffix == ".xlsx")
        assert not str(openpyxl.load_workbook(binder)["01_PBC_Tracker"].cell(2, 1).value or "").startswith("DELEGATED")
    finally:
        _set(home, "pbc", enabled=True)


def test_blocked_when_inputs_missing(home, tmp_path):
    contracts = input_dir("leases", home) / "contracts"
    hidden = contracts.with_name("contracts_moved")
    contracts.rename(hidden)
    try:
        res = orch.run(home, only=["leases"], write_index=False)
        lease = next(m for m in res.modules if m.module == "leases")
        assert lease.status == orch.BLOCKED and "Input/05_Leases" in lease.detail
    finally:
        hidden.rename(contracts)


def test_missing_extra_is_reported_not_crashed(home, monkeypatch):
    monkeypatch.setattr(REGISTRY["leases"], "requires", ("definitely_not_installed_pkg",))
    res = orch.run(home, only=["leases"], write_index=False)
    lease = next(m for m in res.modules if m.module == "leases")
    assert lease.status == orch.NOT_INSTALLED and "[leases]" in lease.detail


def test_status_command(home, capsys):
    assert cli(["status", "--home", str(home)]) == 0
    out = capsys.readouterr().out
    assert "audit_prep" in out and "READY" in out


def test_je_module_can_read_the_audit_prep_gl(home):
    """source: audit_prep_gl converts the binder's GL via the adapter and runs the 15-rule screen.
    (The sample GL is single-sided, which the JE engine discloses -- see docs/je_testing.)"""
    fixture = Path(__file__).parents[1] / "je_testing" / "fixtures" / "meridian_audit_prep_engagement.yaml"
    shutil.copy2(fixture, working_dir("je_testing", home) / "meridian_overlay.yaml")
    _set(home, "je_testing", source="audit_prep_gl", engagement_config="meridian_overlay.yaml")
    try:
        res = orch.run(home, only=["je_testing"], write_index=False)
        je = next(m for m in res.modules if m.module == "je_testing")
        assert je.status == orch.COMPLETED, je.detail
        assert [s.label for s in je.steps][1].startswith("Convert the audit-prep GL")
        log = je.steps[-1].log.read_text(encoding="utf-8")
        assert "R14 (large entry without document reference)" not in log   # doc refs mapped, so R14 ran
    finally:
        _set(home, "je_testing", source="file", engagement_config=None)
        (working_dir("je_testing", home) / "meridian_overlay.yaml").unlink()


def test_tie_out_halt_carries_structured_decision_then_override_resolves_it(home):
    """The /run-engagement loop relies on suite_status.json: a halt names the untied account and
    its difference; recording an explicit approval in the overrides file then lets the run complete."""
    _set(home, "audit_prep", continue_on_tie_out_failure=False, tie_out_overrides=None)
    res = orch.run(home, only=["audit_prep"])
    status = json.loads((suite_working_dir(home) / "suite_status.json").read_text(encoding="utf-8"))
    prep = next(m for m in status["modules"] if m["module"] == "audit_prep")
    assert prep["status"] == orch.HALTED
    na = prep["next_action"]
    assert na["kind"] == "decision" and na["untied_accounts"] == [{"account_number": "G710", "difference": 4231.18}]
    ov = working_dir("audit_prep", home) / "tie_out_overrides.yaml"
    assert na["overrides_file"] == ov.as_posix()
    ov.write_text(yaml.safe_dump({"overrides": [{"account_number": "G710", "accepted_difference": 4231.18,
                                                 "reason": "test approval", "authorized_by": "Test Reviewer"}]}),
                  encoding="utf-8")
    try:
        _set(home, "audit_prep", tie_out_overrides="tie_out_overrides.yaml")
        res = orch.run(home, only=["audit_prep"], write_index=False)
        assert next(m for m in res.modules if m.module == "audit_prep").status == orch.COMPLETED
    finally:
        _set(home, "audit_prep", tie_out_overrides=None, continue_on_tie_out_failure=True)
        ov.unlink()


def test_status_json_lists_next_actions(home):
    orch.run(home, only=["leases", "revenue"], write_index=False)
    status = json.loads((suite_working_dir(home) / "suite_status.json").read_text(encoding="utf-8"))
    by = {m["module"]: m for m in status["modules"]}
    assert by["revenue"]["next_action"]["name"] == "/review-contract"
    assert sorted(by["revenue"]["next_action"]["pending"]) == ["package-a-helix-cloud-saas", "package-b-atlas-epc"]
    # Phase 1 is complete in the sample (2026-11-05): every contract has a record or a reason in abstraction_log.json.
    assert by["leases"]["status"] == orch.COMPLETED, by["leases"]


def test_abstraction_log_explains_documents_without_their_own_record(home):
    """A document without its own record counts as handled only with a non-blank reason in abstraction_log.json."""
    wd = working_dir("leases", home)
    log = wd / "abstraction_log.json"
    original = log.read_text(encoding="utf-8")
    moved = wd / "EQ-018.json.hold"
    (wd / "lease_records" / "EQ-018.json").rename(moved)
    entries = json.loads(original)
    entries.pop("RE-002-CPI-NOTICE")
    entries.update({"EQ-018": "   "})                                     # a blank reason does not count
    log.write_text(json.dumps(entries), encoding="utf-8")
    try:
        orch.run(home, only=["leases"], write_index=False)
        lease = next(m for m in json.loads((suite_working_dir(home) / "suite_status.json").read_text(encoding="utf-8"))["modules"]
                     if m["module"] == "leases")
        pending = lease["next_action"]["pending"]
        assert sorted(pending) == ["EQ-018", "RE-002-CPI-NOTICE"]
    finally:
        moved.rename(wd / "lease_records" / "EQ-018.json")
        log.write_text(original, encoding="utf-8")


CLIENT_FORMATS = {".xlsx", ".xls", ".xlsm", ".docx", ".doc", ".pdf", ".pptx", ".csv", ".txt"}


def test_input_and_output_hold_only_office_documents(home):
    """Input/ and Output/ are what the client and the team open: Excel, Word, PDF, PowerPoint,
    CSV and text only. Settings, logs, status JSON and handoff files belong in Working/."""
    orch.run(home)
    stray = [p.relative_to(home).as_posix() for top in ("Input", "Output") for p in (home / top).rglob("*")
             if p.is_file() and p.suffix.lower() not in CLIENT_FORMATS]
    assert not stray, stray
    assert (suite_working_dir(home) / "suite_status.json").is_file()
    assert list((suite_working_dir(home) / "logs").glob("*.log"))
