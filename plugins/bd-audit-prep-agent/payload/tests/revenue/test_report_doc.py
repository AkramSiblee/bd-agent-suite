"""The Word findings summary across reviewed revenue packages (Output/06/Revenue_Findings_Summary.docx)."""
import json

import docx

from audit_suite.revenue.report_doc import REPORT_NAME, build_report

MEMO = {
    "contract_id": "pkg-x",
    "documents": [{"file": "01-msa.txt", "role": "MSA", "structural_function": "primary"}],
    "parties": {"entity": "Vendor Co", "customer": "Customer Ltd"},
    "term": {"start": "2025-01-01", "end": "2027-12-31"},
    "open_items": [{"description": "OI-1: SOW not provided", "referenced_in": "MSA s3"}],
    "performance_obligations": [
        {"po_id": "PO-1", "description": "Subscription", "distinct": True, "material_right": False, "confidence": "High",
         "rationale": "r", "standard_ref": "IFRS 15.22", "clause_ref": "MSA s2"},
        {"po_id": "PO-2", "description": "Implementation", "distinct": True, "material_right": False, "confidence": "Low",
         "rationale": "depends on SOW", "standard_ref": "IFRS 15.27", "clause_ref": "OF s2"}],
    "transaction_price": {"fixed": 1000000, "variable_components": [
        {"type": "Credit payable to customer", "estimation_method": "most_likely_amount", "amount": -50000,
         "constraint_applied": False}]},
    "allocation": [], "recognition": [{"po_id": "PO-1", "pattern": "over_time", "method": "ratable", "confidence": "High"}],
    "red_flags": [{"category": "Side letters", "severity": "Significant", "clause_ref": "SL s1", "excerpt": "...",
                   "standard_ref": "IFRS 15.10", "suggested_response": "Confirm with customer"},
                  {"category": "Warranty", "severity": "Informational", "clause_ref": "MSA s8", "excerpt": "...",
                   "standard_ref": "IFRS 15.B28", "suggested_response": "Document"}],
}


def test_summary_written_from_reviews(tmp_path):
    wd, out = tmp_path / "wd", tmp_path / "out"
    wd.mkdir()
    (wd / "pkg-x.json").write_text(json.dumps(MEMO), encoding="utf-8")
    (wd / "portfolio-rollup.json").write_text(json.dumps({"contracts_reviewed": 1, "red_flag_heatmap": {"Side letters": 1},
                                                          "risk_stratified_list": [{"contract_id": "pkg-x", "risk_score": 4}]}),
                                              encoding="utf-8")
    path = build_report(wd, out)
    assert path == out / REPORT_NAME
    d = docx.Document(path)
    text = "\n".join([p.text for p in d.paragraphs] + [c.text for t in d.tables for r in t.rows for c in r.cells])
    heads = [p.text for p in d.paragraphs if p.style.name.startswith("Heading")]
    assert {"1. Summary", "2. Contract by contract", "3. Red flags across the portfolio",
            "4. Basis, scope and limitations"} <= set(heads)
    assert "pkg-x, Significant:" in text and "Confirm with customer" in text
    assert "Escalated for human review (Low confidence)" in text and "Implementation" in text
    assert "OI-1: SOW not provided" in text and "Knowledge register reviewed" in text


def test_no_reviews_no_report(tmp_path):
    assert build_report(tmp_path, tmp_path / "out") is None
