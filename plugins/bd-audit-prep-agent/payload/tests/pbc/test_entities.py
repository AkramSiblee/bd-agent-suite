"""Entities come from the engagement's Entity Roster, never from code. These tests use a client that
has nothing to do with the sample, to prove the PBC module works for any firm's client."""
import json

import pytest

from audit_suite.pbc import utils

ROSTER = [
    {"entity": "Harbourview Foods Ltd.", "component_type": "Parent / Group Lead"},
    {"entity": "Harbourview Foods (UK) Limited", "component_type": "Significant Component"},
    {"entity": "Harbourview Logistics GmbH", "component_type": "Significant Component", "aliases": "HVL; DE Logistics"},
    {"entity": "Coastal Dairy Co-operative Inc.", "component_type": "Insignificant Component"},
]


@pytest.fixture(autouse=True)
def roster(monkeypatch):
    monkeypatch.setattr(utils, "load_roster", lambda path=None: ROSTER)


def test_spelling_variants_resolve_to_the_roster_name():
    assert utils.canonical_entity("harbourview logistics gmbh") == "Harbourview Logistics GmbH"
    assert utils.canonical_entity("Harbourview Logistics") == "Harbourview Logistics GmbH"
    assert utils.canonical_entity("HVL") == "Harbourview Logistics GmbH"            # alias
    assert utils.canonical_entity("Coastal Dairy Co-operative") == "Coastal Dairy Co-operative Inc."
    assert utils.canonical_entity("Meridian Europe GmbH") is None                  # the sample's client is not known


def test_short_names_drop_the_shared_word_only_when_every_entity_has_it():
    markers = utils.entity_markers()
    # "Harbourview" is not shared by Coastal Dairy, so names stay whole (minus legal suffix)
    assert markers["Harbourview Logistics GmbH"][0] == "Harbourview Logistics"
    assert "HVL" in markers["Harbourview Logistics GmbH"]


def test_audit_program_file_names_map_to_entities():
    assert utils.entity_from_filename("Harbourview_Logistics_GmbH_Program.xlsx") == "Harbourview Logistics GmbH"
    assert utils.entity_from_filename("HVL audit program 2027.docx") == "Harbourview Logistics GmbH"
    assert utils.entity_from_filename("Parent_Company_Program.docx") == "Harbourview Foods Ltd."
    assert utils.entity_from_filename("Coastal-Dairy-Co-operative.pdf") == "Coastal Dairy Co-operative Inc."
    assert utils.entity_from_filename("Misc_Requests.docx") is None                # unclear: flagged, never guessed


def test_extraction_reads_every_program_and_flags_unidentified_entities(tmp_path, monkeypatch):
    from audit_suite.pbc import extract_pbc_items as ex
    monkeypatch.setattr(ex, "AUDIT_DIR", tmp_path)
    for name in ("Harbourview_Logistics_GmbH_Program.xlsx", "Misc_Requests.docx", "~$lock.docx", "notes.txt"):
        (tmp_path / name).write_bytes(b"")
    found = dict((p.name, e) for p, e in ex.audit_programs())
    assert found == {"Harbourview_Logistics_GmbH_Program.xlsx": "Harbourview Logistics GmbH", "Misc_Requests.docx": None}


def test_wrapped_or_punctuated_headers_keep_their_column():
    """A PDF header cell 'Confidentialit\ny' or an Excel 'Vendor/Specialist' used to drop the column - a lost
    Confidentiality column would let a Restricted item be chased."""
    from audit_suite.pbc.extract_pbc_items import header_key
    assert header_key("Confidentialit\ny") == "confidentiality"
    assert header_key("Vendor/Specialist") == "vendor_specialist"
    assert header_key("Suggested\nOwner") == "suggested_owner"
    assert header_key("Item ID") == "item_id" and header_key("PBC Item Description") == "pbc_item_description"
