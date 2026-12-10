"""Tests of the data quality rules of the medallion pipeline."""

import pytest

from quality_rules import build_quarantine_expr, build_schema_rules, get_rules
from schemas import CUSTOMER_SCHEMA, LABEL_SCHEMA, TRANSACTION_SCHEMA


SCHEMAS_BY_TABLE = {
    "customers": CUSTOMER_SCHEMA,
    "transactions": TRANSACTION_SCHEMA,
    "labels": LABEL_SCHEMA,
}


@pytest.mark.parametrize("table", SCHEMAS_BY_TABLE)
def test_table_rules_do_not_override_schema_rules(table):
    """Silver merges both sets with `|`, which would drop a repeated name."""
    schema_rules = build_schema_rules(SCHEMAS_BY_TABLE[table])

    assert not schema_rules.keys() & get_rules(table).keys()


@pytest.mark.parametrize("table", SCHEMAS_BY_TABLE)
def test_every_table_has_rules(table):
    assert get_rules(table)


def test_unknown_table_raises_a_clear_error():
    with pytest.raises(ValueError, match="'customer'"):
        get_rules("customer")


def test_schema_rules_check_rescued_data_and_every_column_type():
    schema = {"amount": "DECIMAL(18,2)", "currency": "STRING"}

    assert build_schema_rules(schema) == {
        "no_rescued_data": "_rescued_data IS NULL",
        "amount_has_valid_type": "_raw.`amount` IS NULL OR `amount` IS NOT NULL",
        "currency_has_valid_type": "_raw.`currency` IS NULL OR `currency` IS NOT NULL",
    }


def test_quarantine_expr_counts_a_null_rule_result_as_a_failure():
    rules = {"valid_a": "a > 0", "valid_b": "b IS NOT NULL"}

    assert build_quarantine_expr(rules) == (
        "NOT (COALESCE((a > 0), FALSE) AND COALESCE((b IS NOT NULL), FALSE))"
    )
