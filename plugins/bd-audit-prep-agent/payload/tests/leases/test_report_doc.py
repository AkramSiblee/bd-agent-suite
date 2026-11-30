"""The Word findings report written next to the lease workbook on every Phase 2 run (summary, then detail), and the
Phase 1 flags it depends on reaching the results."""
import re
import shutil
from datetime import date

import docx
import pytest

from audit_suite.core.paths import input_dir, working_dir
from audit_suite.leases import pipeline
from audit_suite.leases.report_doc import REPORT_NAME


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    out = tmp_path_factory.mktemp("lease_out")
    xlsx = pipeline.run(date(2026, 6, 30), input_root=input_dir("leases"), out_root=out)
    return out, docx.Document(out / REPORT_NAME)


def _text(d):
    return "\n".join([p.text for p in d.paragraphs] + [c.text for t in d.tables for r in t.rows for c in r.cells])


def test_report_is_written_beside_the_workbook(run):
    out, _ = run
    assert (out / "Lease_Abstraction_Output.xlsx").exists() and (out / REPORT_NAME).exists()


def test_report_has_summary_then_detail(run):
    _, d = run
    heads = [p.text for p in d.paragraphs if p.style.name.startswith("Heading")]
    for h in ("1. Summary", "2. Lease-by-lease results", "3. Key judgments made in reading the contracts",
              "4. Documents held back, excluded, or explained without a record", "5. Comparison with the client's schedule",
              "6. Data and decisions needed from the engagement team", "7. Basis, scope and limitations"):
        assert h in heads, h


def test_phase1_flags_and_held_back_reasons_reach_the_report(run):
    _, d = run
    text = _text(d)
    assert "RE-007 held back" in text and "CAD" in text                 # exclusion reason
    assert "IBR band missing" in text.title() or "Ibr Band Missing" in text  # Phase 1 structural flag
    assert "Portfolio Approach" in text and "short-term exemption" in text.lower()   # Phase 1 judgment flags
    assert "Knowledge register reviewed" in text and "position at 2026-06-30" in text


def test_report_states_no_conclusions(run):
    _, d = run
    own = "\n".join(p.text for p in d.paragraphs[:6])
    assert "not a conclusion" in own
    assert not re.search(r"\bmisstatement\b", _text(d), re.I)


def test_sections_return_to_portrait_after_the_landscape_table(run):
    _, d = run
    widths = [round(s.page_width.cm) for s in d.sections]
    assert widths[0] < widths[1] and widths[-1] == widths[0]
