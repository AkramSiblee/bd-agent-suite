"""The drafted confirmation requests reach the team as a Word file (the suite never sends and never runs live, so
without it the letters existed only in memory), and the team's Response Log is picked up without configuration."""
import datetime as dt
import shutil

import docx
import pytest

from audit_suite.confirmations import main as conf_main
from audit_suite.confirmations.templates import _money
from audit_suite.core.paths import input_dir


@pytest.fixture(scope="module")
def run_dir(tmp_path_factory):
    out = tmp_path_factory.mktemp("conf")
    src = input_dir("confirmations")
    rc = conf_main.run(src / "confirmation-management-input-package.xlsx", "workpaper",
                       responses=src / "sample-response-log.csv", dispatch_date=dt.date(2025, 12, 15),
                       as_of=dt.date(2026, 1, 20), out_path=out / "Workpaper.xlsx")
    assert rc == 0
    return out


def _text(path):
    d = docx.Document(path)
    return "\n".join([p.text for p in d.paragraphs] + [c.text for t in d.tables for r in t.rows for c in r.cells])


def test_letters_file_holds_every_drafted_request_marked_draft(run_dir):
    text = _text(run_dir / "Confirmation_Letters_2025-12-15.docx")
    assert "DRAFT CONFIRMATION REQUESTS - NOT SENT" in text and "letterhead" in text
    assert "Bank confirmations" in text and "Accounts receivable confirmations" in text and "Legal letters" in text
    assert "Not drafted - fix before sending" in text                      # blocked records listed with the reason
    assert "88,900.00" in text and "USD 88900" not in text                  # amounts formatted


def test_reminders_file_for_unanswered_requests(run_dir):
    path = run_dir / "Confirmation_Reminders_2026-01-20.docx"
    assert path.exists()
    text = _text(path)
    assert "REMINDERS - NOT SENT" in text and "Negative AR confirmations are never chased" in text


def test_money_formatting():
    assert _money(88900) == "88,900.00" and _money("1,234.5") == "1,234.50" and _money("N/A") == "N/A"


def test_response_log_is_picked_up_without_configuration(tmp_path):
    from audit_suite.core.manifest import load_manifest, write_template
    from audit_suite.core.registry import REGISTRY
    home = tmp_path / "eng"
    shutil.copytree(input_dir("confirmations"), home / "Input" / "04_Confirmations")
    write_template(home, "T")
    m = load_manifest(home)
    plan = REGISTRY["confirmations"].plan(home, dict(m.modules["confirmations"]), m)
    argv = plan.steps[0].argv
    assert "--responses" in argv and argv[argv.index("--responses") + 1].endswith("sample-response-log.csv")
