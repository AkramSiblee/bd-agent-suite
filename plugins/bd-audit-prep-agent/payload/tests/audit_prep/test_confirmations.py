import json
from pathlib import Path

from audit_suite.core.paths import input_dir
import pytest

from audit_suite.audit_prep import io_utils
from audit_suite.audit_prep.confirmations import run_confirmation_tracking, extract_confirmation_from_document
from audit_suite.audit_prep.llm_adapters import load_confirmations_from_documents

DATA = input_dir("audit_prep")


@pytest.fixture(scope="module")
def records():
    return io_utils.load_confirmations(DATA / "A6_Bank_AR_AP_Confirmations.xlsx")


def test_four_exceptions_found(records):
    exceptions, clean = run_confirmation_tracking(records, individually_significant_threshold=60000)
    assert len(exceptions) == 4
    assert len(clean) == len(records) - 4


def test_positive_no_response_flagged(records):
    exceptions, _ = run_confirmation_tracking(records, individually_significant_threshold=60000)
    types = [e.exception_type for e in exceptions]
    assert types.count("NoResponse-Positive") == 2  # one AR, one AP


def test_amount_disagreement_flagged(records):
    exceptions, _ = run_confirmation_tracking(records, individually_significant_threshold=60000)
    disagreements = [e for e in exceptions if e.exception_type == "AmountDisagreement"]
    assert len(disagreements) == 1
    assert disagreements[0].counterparty == "Kensington Fabrications"


def test_negative_confirmation_significant_balance_flagged(records):
    exceptions, _ = run_confirmation_tracking(records, individually_significant_threshold=60000)
    gap = [e for e in exceptions if e.exception_type == "NegativeConfirmationOnSignificantBalance"]
    assert len(gap) == 1
    assert gap[0].counterparty == "Dortmund Maschinenbau GmbH"


def test_smaller_negative_confirmations_not_flagged(records):
    exceptions, clean = run_confirmation_tracking(records, individually_significant_threshold=60000)
    flagged_counterparties = {e.counterparty for e in exceptions}
    assert "Grantham Steelworks" not in flagged_counterparties
    assert "Oakfield Precision Co" not in flagged_counterparties


def test_routine_bank_reconciling_items_not_flagged(records):
    """Outstanding cheques / deposits in transit are normal, not exceptions."""
    exceptions, _ = run_confirmation_tracking(records, individually_significant_threshold=60000)
    bank_exceptions = [e for e in exceptions if e.document_type == "BankStatement"]
    assert len(bank_exceptions) == 0


def test_threshold_is_configurable(records):
    """A much higher threshold should suppress the negative-confirmation gap."""
    exceptions, _ = run_confirmation_tracking(records, individually_significant_threshold=500000)
    types = [e.exception_type for e in exceptions]
    assert "NegativeConfirmationOnSignificantBalance" not in types


def test_extract_confirmation_from_document_stub_still_raises():
    """The deterministic-core module's stub is untouched -- the real
    implementation lives only in llm_adapters.py, so confirmations.py stays
    free of any anthropic import."""
    with pytest.raises(NotImplementedError):
        extract_confirmation_from_document(b"fake bytes", "BankStatement", "GB")


def test_load_confirmations_from_documents_with_fake_vision_fn(tmp_path):
    (tmp_path / "confirm1.png").write_bytes(b"\x89PNG-fake-content")
    (tmp_path / "not_a_confirmation.txt").write_text("ignore me")

    def fake_vision_complete_fn(prompt: str, content_block: dict) -> str:
        assert content_block["type"] == "image_url"
        assert content_block["image_url"]["url"].startswith("data:image/png;base64,")
        return json.dumps({
            "document_type": "ARConfirmation", "counterparty": "Acme Ltd",
            "stated_balance": 12345.67, "as_of_date": "2025-12-31",
            "response_type": "Positive", "note": "",
        })

    records = load_confirmations_from_documents(tmp_path, "GB", fake_vision_complete_fn)
    assert len(records) == 1  # the .txt file is ignored
    assert records[0].counterparty == "Acme Ltd"
    assert records[0].stated_balance == 12345.67
    assert records[0].confirmation_protocol == "LLM-extracted"


def test_load_confirmations_from_documents_rejects_pdf_with_clear_message(tmp_path):
    """OpenAI's Chat Completions vision input only accepts images, not raw
    PDF bytes -- this must fail with an actionable message, not silently
    mishandle the file or send garbage to the API."""
    (tmp_path / "confirm1.pdf").write_bytes(b"%PDF-fake-content")

    def fake_vision_complete_fn(prompt: str, content_block: dict) -> str:
        raise AssertionError("should never be called for a .pdf input")

    with pytest.raises(ValueError, match="not raw PDF bytes"):
        load_confirmations_from_documents(tmp_path, "GB", fake_vision_complete_fn)
