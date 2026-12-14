"""Tests of the behavioral features of the gold layer."""

from features import HISTORY_COLUMNS
from schemas import LABEL_SCHEMA, TRANSACTION_SCHEMA


def test_history_columns_are_contract_columns():
    """A renamed contract field shows up here, before the pipeline update fails."""
    contract_columns = TRANSACTION_SCHEMA.keys() | LABEL_SCHEMA.keys()

    assert set(HISTORY_COLUMNS) <= contract_columns
