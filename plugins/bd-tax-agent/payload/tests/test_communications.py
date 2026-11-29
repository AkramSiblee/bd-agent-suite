"""Client communication templates: they build, placeholders are consistent, and no Canadian terms leak in."""
import importlib.util
import os
import re
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(ROOT, "tools", "communications", "build_communications.py")
OUT = os.path.join(ROOT, "templates", "communications")


def _mod():
    spec = importlib.util.spec_from_file_location("build_communications", TOOL)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _docx_text(path):
    from docx import Document
    d = Document(path)
    parts = [p.text for p in d.paragraphs]
    for t in d.tables:
        for row in t.rows:
            parts += [c.text for c in row.cells]
    return "\n".join(parts)


def test_build_to_temp_folder():
    m = _mod()
    with tempfile.TemporaryDirectory() as tmp:
        paths = m.build_all(tmp)
        names = sorted(os.path.basename(p) for p in paths)
        assert names == ["01_client_intake_questionnaire.docx", "02_engagement_letter.docx",
                         "03_document_request_lists.docx", "04_email_templates.docx", "README.md"]
        for p in paths:
            assert os.path.getsize(p) > 0


def test_shipped_files_present_and_match_spec():
    m = _mod()
    for ds in m.S.DOCUMENTS:
        path = os.path.join(OUT, ds["file"])
        assert os.path.isfile(path), "rebuild: python tools/communications/build_communications.py"
        found = set(re.findall(r"\{\{([a-z0-9_]+)\}\}", _docx_text(path)))
        assert found == set(m.placeholders(ds)), ds["file"]


def test_placeholders_well_formed():
    m = _mod()
    for ds in m.S.DOCUMENTS:
        for t in m._texts(ds):
            stripped = m.PLACEHOLDER.sub("", t)
            assert "{" not in stripped and "}" not in stripped, t


def test_readme_lists_every_placeholder():
    m = _mod()
    readme = open(os.path.join(OUT, "README.md"), encoding="utf-8").read()
    for ds in m.S.DOCUMENTS:
        assert ds["file"] in readme
        for p in m.placeholders(ds):
            assert "`%s`" % p in readme


def test_no_canadian_terms():
    m = _mod()
    banned = [r"\bCRA\b", r"\bT2\b", r"\bT1\b", r"\bGST\b", r"\bHST\b", r"\bprovince", r"\bprovincial", r"\bCanad",
              r"\bCBCA\b", r"\bNUANS\b", r"\bSIN\b", r"\bRRSP\b", r"\bCCPC\b", r"\bminute book\b"]
    for ds in m.S.DOCUMENTS:
        text = "\n".join(m._texts(ds))
        for pat in banned:
            assert not re.search(pat, text, re.I), (ds["file"], pat)


def test_both_years_named_where_yearly():
    m = _mod()
    for ds in (m.S.ENGAGEMENT, m.S.REQUESTS):
        names = m.placeholders(ds)
        assert "income_year" in names and "assessment_year" in names
