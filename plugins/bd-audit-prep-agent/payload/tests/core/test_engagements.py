"""The product ships an engagements/ folder where a firm keeps one folder per client.
These tests pin the promises made to the firm: a bare client name finds its folder,
the template can be copied by hand and works, the template itself is never run,
and nothing a firm puts in engagements/ can be committed."""
import shutil
import subprocess

import pytest

from audit_suite import cli
from audit_suite.core import orchestrator as orch
from audit_suite.core import paths
from audit_suite.core.manifest import load_manifest

TEMPLATE = paths.ENGAGEMENTS_DIR / paths.TEMPLATE_NAME


@pytest.fixture
def engagements(tmp_path, monkeypatch):
    d = tmp_path / "engagements"
    shutil.copytree(TEMPLATE, d / paths.TEMPLATE_NAME)
    monkeypatch.setattr(paths, "ENGAGEMENTS_DIR", d)
    monkeypatch.setattr(cli, "ENGAGEMENTS_DIR", d)
    return d


def test_template_has_every_input_and_output_folder():
    for folder in paths.MODULE_FOLDERS.values():
        assert (TEMPLATE / "Input" / folder).is_dir()
        assert (TEMPLATE / "Output" / folder).is_dir()
        assert not list((TEMPLATE / "Input" / folder).rglob("README.md"))
        assert not list((TEMPLATE / "Output" / folder).rglob("README.md"))
    assert (TEMPLATE / "Folder_Guide.txt").is_file()
    assert (TEMPLATE / "Input" / "05_Leases" / "contracts").is_dir()
    assert (TEMPLATE / "Input" / "03_PBC_Requests" / "audit_programs").is_dir()
    assert load_manifest(TEMPLATE).enabled("audit_prep")


def test_bare_client_name_resolves_inside_engagements(engagements, tmp_path):
    assert paths.resolve_engagement("Client_ABC_FY2026") == (engagements / "Client_ABC_FY2026").resolve()
    other = tmp_path / "elsewhere" / "Client_X"
    assert paths.resolve_engagement(str(other)) == other.resolve()


def test_init_with_a_client_name_creates_it_in_engagements(engagements, capsys):
    assert cli.main(["init", "Client_ABC_FY2026", "--name", "Client ABC FY2026"]) == 0
    home = engagements / "Client_ABC_FY2026"
    assert (home / "Folder_Guide.txt").is_file()
    assert (home / "Input" / "08_Audit_Prep_Binder").is_dir()
    assert cli.main(["list"]) == 0
    assert "Client_ABC_FY2026" in capsys.readouterr().out


def test_a_hand_copied_template_runs_and_asks_for_documents(engagements):
    copy = engagements / "Client_Copied_FY2026"
    shutil.copytree(engagements / paths.TEMPLATE_NAME, copy)     # what a firm does in File Explorer
    res = orch.run(copy, write_index=False)
    assert all(m.status == orch.BLOCKED for m in res.modules)    # .gitkeep placeholders are not documents
    assert all("Input/" in m.detail for m in res.modules)
    # the client's copy holds nothing but folders until documents go in
    assert not [p for p in (copy / "Input").rglob("*") if p.is_file()]
    assert not [p for p in (copy / "Output").rglob("*") if p.is_file() and "00_Suite_Index" not in p.parts]


def test_the_template_itself_is_never_initialised_or_run(engagements):
    assert cli.main(["init", paths.TEMPLATE_NAME, "--force"]) == 1
    assert cli.main(["run", "--home", paths.TEMPLATE_NAME]) == 2


@pytest.mark.skipif(shutil.which("git") is None or not (paths.REPO_ROOT / ".git").exists(),
                    reason="needs the git checkout")
def test_client_documents_can_never_be_committed():
    def ignored(rel):
        return subprocess.run(["git", "-C", str(paths.REPO_ROOT), "check-ignore", "-q", rel]).returncode == 0
    # documents in a client folder, and documents accidentally dropped into the template
    assert ignored("engagements/Client_ABC_FY2026/Input/07_JE_Testing/gl_export.xlsx")
    assert ignored("engagements/Client_ABC_FY2026/Output/08_Audit_Prep_Binder/Audit_Evidence_Binder.xlsx")
    assert ignored("engagements/Client_ABC_FY2026/suite.yaml")
    assert ignored(f"engagements/{paths.TEMPLATE_NAME}/Input/05_Leases/contracts/lease.pdf")
    # the empty template's skeleton stays in the product
    assert not ignored("engagements/README.md")
    assert not ignored(f"engagements/{paths.TEMPLATE_NAME}/suite.yaml")
    assert not ignored(f"engagements/{paths.TEMPLATE_NAME}/Folder_Guide.txt")
    assert not ignored(f"engagements/{paths.TEMPLATE_NAME}/Input/05_Leases/contracts/.gitkeep")
