import sys
from pathlib import Path
from audit_suite.core.paths import PACKAGE_DIR


import pandas as pd
import pytest


@pytest.fixture
def base_config():
    import yaml
    config_path = PACKAGE_DIR / "je_testing" / "default_config.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


@pytest.fixture
def clean_je_headers():
    """A small, deliberately-clean population -- no rule should fire."""
    return pd.DataFrame([
        {"je_id": "JE-1", "entity_id": "ENT-01", "posting_date": pd.Timestamp("2026-02-10").date(),
         "posting_time": pd.Timestamp("2026-02-10 10:00:00").time(), "time_data_available": True,
         "preparer_id": "jalvarez", "approver_id": "swhitfield", "currency": "USD",
         "description": "AP invoice - vendor purchase", "entry_type": "system",
         "source_module": "AP", "period": "P08",
         "primary_debit_account": "5000", "primary_credit_account": "2000", "amount": 1200.00},
        {"je_id": "JE-2", "entity_id": "ENT-01", "posting_date": pd.Timestamp("2026-02-11").date(),
         "posting_time": pd.Timestamp("2026-02-11 11:00:00").time(), "time_data_available": True,
         "preparer_id": "mchen", "approver_id": "swhitfield", "currency": "USD",
         "description": "AR invoice - customer shipment", "entry_type": "system",
         "source_module": "AR", "period": "P08",
         "primary_debit_account": "1100", "primary_credit_account": "4000", "amount": 980.50},
    ])
