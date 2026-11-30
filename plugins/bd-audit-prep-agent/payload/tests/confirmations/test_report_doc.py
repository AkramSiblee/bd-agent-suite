"""The Word findings report written next to the confirmation workpaper on every run."""
import datetime as dt

import docx
import pytest

from audit_suite.confirmations import main as conf_main
from audit_suite.confirmations.report_doc import REPORT_NAME
from audit_suite.core.paths import input_dir


@pytest.fixture(scope="module")
def report(tmp_path_factory):
    out = tmp_path_factory.mktemp("confrep")
    src = input_dir("confirmations")
    assert conf_main.run(src / "confirmation-management-input-package.xlsx", "workpaper",
                         responses=src / "sample-response-log.csv", dispatch_date=dt.date(2025, 12, 15),
                         as_of=dt.date(2026, 1, 30), out_path=out / "Workpaper.xlsx") == 0
    return docx.Document(out / REPORT_NAME)


def _text(d):
    return "\n".join([p.text for p in d.paragraphs] + [c.text for t in d.tables for r in t.rows for c in r.cells])


def test_summary_then_detail(report):
    heads = [p.text for p in report.paragraphs if p.style.name.startswith("Heading")]
    for h in ("1. Summary", "2. Items requiring escalation or input (Tier 0 and Tier 1)",
              "3. Graduated items for review (Tier 2)", "4. Differences from the GL", "5. Requests not drafted",
              "6. Next steps for the engagement team", "7. Basis, scope and limitations"):
        assert h in heads, h


def test_key_findings_reach_the_report(report):
    text = _text(report)
    assert "Escalate now" in text and "ctbank-verify.com" in text            # Tier 0 sender check
    assert "Recurring from prior year" in text and "Coastal Machine Works" in text
    assert "Knowledge register reviewed" in text and "never sends email" in text


def test_no_conclusion_wording(report):
    import re
    assert not re.search(r"\b(error|misstatement|misstated)\b", _text(report), re.I)
