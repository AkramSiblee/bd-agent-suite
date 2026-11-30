"""Answer keys are QA fixtures. Everything in an Input/ folder is treated as client evidence and
can be read by a judgment step, so no answer key, or pointer to one, may sit there (CLAUDE.md,
non-negotiable 5). This scans the sample engagement and the empty template."""
import re

import openpyxl
import pytest
from docx import Document

from audit_suite.core.paths import BD_SAMPLE_HOME, ENGAGEMENTS_DIR, SAMPLE_HOME, TEMPLATE_NAME

ROOTS = [SAMPLE_HOME / "Input", BD_SAMPLE_HOME / "Input", ENGAGEMENTS_DIR / TEMPLATE_NAME / "Input"]
KEY_NAME = re.compile(r"answer.?key|test.?scenarios?", re.I)
KEY_TEXT = re.compile(r"answer.?key|readme_test_scenarios|for build-team validation only|expected agent handling|"
                      r"test case type|note for reviewer|for the agent to identify|agent's job|expected to surface|"
                      r"intentionally omitted|deliberately seeded|seeded anomaly|planted issues", re.I)
# Columns that label each planted row with its answer (e.g. test_flag = "RULE4-ROUND-DOLLAR", sod_flag = "SOD-01").
KEY_COLUMN = re.compile(r"^(test|sod|scenario|expected|qa)_?(flag|id|case|tag|answer|result)s?$|answer", re.I)


def _files():
    return [p for root in ROOTS if root.is_dir() for p in sorted(root.rglob("*"))
            if p.is_file() and not p.name.startswith((".", "~$"))]


@pytest.mark.parametrize("path", _files(), ids=lambda p: p.name)
def test_no_answer_key_in_input(path):
    assert not KEY_NAME.search(path.stem), f"answer-key file in Input: {path}"
    if path.suffix.lower() == ".xlsx":
        wb = openpyxl.load_workbook(path, read_only=True)
        for ws in wb.worksheets:
            assert not KEY_NAME.search(ws.title), f"answer-key tab '{ws.title}' in {path.name}"
            header = next(ws.iter_rows(max_row=1, values_only=True), ()) or ()
            bad = [h for h in header if isinstance(h, str) and KEY_COLUMN.search(h.strip())]
            assert not bad, f"answer-label column(s) {bad} in {path.name}/{ws.title}"
            for row in ws.iter_rows(values_only=True):
                text = " ".join(str(v) for v in row if isinstance(v, str))
                assert not KEY_TEXT.search(text), f"answer-key text in {path.name}/{ws.title}: {text[:80]}"
    elif path.suffix.lower() == ".docx":
        doc = Document(str(path))
        text = "\n".join(p.text for p in doc.paragraphs)
        text += "\n".join(c.text for t in doc.tables for r in t.rows for c in r.cells)
        assert not KEY_TEXT.search(text), f"answer-key text in {path.name}"
    elif path.suffix.lower() in {".txt", ".csv", ".md"}:
        assert not KEY_TEXT.search(path.read_text(encoding="utf-8", errors="ignore")), path.name
