import json
from pathlib import Path

from audit_suite.core.paths import input_dir
import pytest

from audit_suite.audit_prep import io_utils
from audit_suite.audit_prep.pbc_tracker import run_pbc_tracker, RegexPBCParser, PBCItem
from audit_suite.audit_prep.llm_adapters import LLMPBCParser

DATA = input_dir("audit_prep")


@pytest.fixture(scope="module")
def raw_text():
    return io_utils.load_pbc_raw_text(DATA / "PBC_Request_List.txt")


def test_parses_30_of_31_items(raw_text):
    """Item 31 has no parseable due date ('due at fieldwork completion')
    and is correctly excluded rather than guessed at."""
    items = RegexPBCParser().parse(raw_text)
    assert len(items) == 30


def test_item_numbers_are_sequential_and_unique(raw_text):
    items = RegexPBCParser().parse(raw_text)
    numbers = [int(i.item_number) for i in items]
    assert numbers == sorted(numbers)
    assert len(set(numbers)) == len(numbers)


def test_workpaper_index_extracted_from_section_header(raw_text):
    items = RegexPBCParser().parse(raw_text)
    cash_items = [i for i in items if i.workpaper_index == "A"]
    assert len(cash_items) == 3  # items 6, 7, 8 under "A — Cash"
    assert all("bank" in i.description.lower() for i in cash_items)


def test_general_section_items_have_no_workpaper_index(raw_text):
    items = RegexPBCParser().parse(raw_text)
    general_items = [i for i in items if i.item_number in ("1", "2", "3", "4", "5")]
    assert all(i.workpaper_index == "" for i in general_items)


def test_due_dates_parsed_correctly(raw_text):
    items = RegexPBCParser().parse(raw_text)
    item1 = next(i for i in items if i.item_number == "1")
    assert item1.due_date == "2026-01-30"


def test_auto_link_matches_trial_balance_item(raw_text):
    items = run_pbc_tracker(raw_text)
    item1 = next(i for i in items if i.item_number == "1")
    assert "Module 1" in item1.fulfilling_artifact
    assert item1.status == "Provided"


def test_auto_link_flags_out_of_scope_inventory_gap(raw_text):
    """The Audit Prep Agent v1 has no dedicated inventory sub-ledger --
    this should surface as a gap, not be silently claimed as covered."""
    items = run_pbc_tracker(raw_text)
    inv_item = next((i for i in items if "inventory listing" in i.description.lower()), None)
    assert inv_item is not None
    assert "gap" in inv_item.fulfilling_artifact.lower()
    assert inv_item.status == "N/A - Out of Scope"


def test_items_without_a_keyword_match_stay_outstanding(raw_text):
    items = run_pbc_tracker(raw_text)
    board_minutes = next(i for i in items if "board minutes" in i.description.lower())
    assert board_minutes.status == "Outstanding"
    assert board_minutes.fulfilling_artifact == ""


def test_custom_parser_can_be_swapped_in(raw_text):
    class DummyParser:
        def parse(self, raw_text: str) -> list[PBCItem]:
            return [PBCItem(item_number="99", section="Test", description="x",
                             due_date="2026-01-01")]

    items = run_pbc_tracker(raw_text, parser=DummyParser())
    assert len(items) == 1
    assert items[0].item_number == "99"


def test_llm_pbc_parser_never_invents_items_not_verbatim_in_source(raw_text):
    """Mirrors RegexPBCParser's tested 'skip, don't invent' guarantee
    (test_parses_30_of_31_items): a candidate item is only kept if its
    description text actually appears in the source and it has a due date."""
    legitimate_desc = "Signed trial balance as at 31 December 2025, with comparative 31 December 2024, tied to the statutory accounts"
    assert legitimate_desc in raw_text  # sanity check the fixture text

    def fake_complete_fn(prompt: str) -> str:
        return json.dumps([
            {"item_number": "1", "section": "General", "description": legitimate_desc, "due_date": "2026-01-30"},
            {"item_number": "999", "section": "General", "description": "A completely invented request never in the source", "due_date": "2026-01-30"},
            {"item_number": "4", "section": "General", "description": "Board minutes for all meetings held during FY2025 and to date in 2026", "due_date": ""},
        ])

    items = LLMPBCParser(fake_complete_fn).parse(raw_text)
    descriptions = [i.description for i in items]
    assert legitimate_desc in descriptions
    assert "A completely invented request never in the source" not in descriptions
    # item 4 is legitimate text but has no due date -- dropped, matching the regex parser's item-31 behavior
    assert not any(i.item_number == "4" for i in items)


def test_llm_pbc_parser_handles_json_wrapped_in_prose():
    def fake_complete_fn(prompt: str) -> str:
        return 'Here is the extracted data:\n```json\n[{"item_number": "1", "section": "General", "description": "hello", "due_date": "2026-01-01"}]\n```'

    items = LLMPBCParser(fake_complete_fn).parse("hello world")
    assert len(items) == 1
    assert items[0].description == "hello"


def test_llm_pbc_parser_returns_empty_on_unparseable_response():
    items = LLMPBCParser(lambda prompt: "not json at all").parse("some raw text")
    assert items == []
