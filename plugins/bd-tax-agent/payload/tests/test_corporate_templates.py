"""Corporate (RJSC) templates: spec consistency, legal-review header, form numbers limited to the KB list."""
import os
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "corporate"))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import build_templates as bt  # noqa: E402
import intake  # noqa: E402
from corp_comm_specs import COMM_TEMPLATES  # noqa: E402
from template_specs import REVIEW_NOTE, TEMPLATES  # noqa: E402

KNOWN_FORMS = {"I", "III", "IV", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIV", "XV", "XVIII", "XIX", "XXVIII",
               "23B", "117"}


def _texts(t):
    for b in t["blocks"]:
        for part in b[1:]:
            for s in (part if isinstance(part, list) else [part]):
                if isinstance(s, str):
                    yield s


def test_ids_unique_and_prefixed():
    ids = [t["id"] for t in TEMPLATES]
    assert len(ids) == len(set(ids)) == 21
    assert len({i[:2] for i in ids}) == len(ids)


def test_only_markers_use_company_types():
    for t in TEMPLATES:
        for b in t["blocks"]:
            if b and isinstance(b[-1], dict):
                assert set(b[-1]["only"]) <= set(intake.COMPANY_TYPES), t["id"]


def test_form_numbers_are_known():
    for t in TEMPLATES + COMM_TEMPLATES:
        for s in _texts(t):
            for f in re.findall(r"Form ([0-9]+[A-Z]?|[IVXL]+)\b", s):
                assert f in KNOWN_FORMS, (t["id"], f)


def test_review_header_and_build():
    assert "legal counsel" in REVIEW_NOTE
    import docx
    tmp = tempfile.mkdtemp()
    ids = bt.build(tmp)
    assert len(ids) == 21
    d = docx.Document(os.path.join(tmp, "07_share_transfer_instrument.docx"))
    assert "legal counsel" in d.sections[0].header.paragraphs[0].text
    assert "Preparer note" in "\n".join(p.text for p in d.paragraphs)  # templates keep notes
    assert "{{transferor_name}}" in "\n".join(p.text for p in d.paragraphs)
    assert "07_share_transfer_instrument.docx" in open(os.path.join(tmp, "README.md"), encoding="utf-8").read()
    assert len(bt.build_comms(os.path.join(tmp, "c"))) == 3


def test_field_list_excludes_derived_and_covers_templates():
    names = [k for k, _ in intake.field_list()]
    assert "company_name" in names and "transferor_name" in names and "secure_upload_link" in names
    assert not intake.DERIVED & set(names)


def test_no_personal_names_in_specs():
    # templates hold placeholders only - no sample people, firms or addresses
    for t in TEMPLATES + COMM_TEMPLATES:
        for s in _texts(t):
            assert "Ltd." not in s and "Dhaka-1" not in s, t["id"]
