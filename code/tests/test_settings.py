"""Tests of the names and parameters shared by the pipeline layers."""

import re

import settings
from quality_rules import get_rules


TABLE_NAMES = {
    constant: value
    for constant, value in vars(settings).items()
    if constant.endswith("_TABLE")
}


def test_table_names_are_unique():
    assert len(set(TABLE_NAMES.values())) == len(TABLE_NAMES)


def test_table_names_match_their_constants():
    """A constant names its table, so a typo in either one shows up here."""
    for constant, value in TABLE_NAMES.items():
        assert constant == f"{value.upper()}_TABLE"


def test_income_groups_cover_the_contract_brackets_once():
    """A bracket outside every group would get a null `income_group`."""
    grouped_brackets = [
        bracket
        for brackets in settings.INCOME_BRACKETS_BY_GROUP.values()
        for bracket in brackets
    ]
    contract_brackets = re.findall(
        r"'([^']*)'", get_rules("customers")["valid_income_bracket"]
    )

    assert sorted(grouped_brackets) == sorted(contract_brackets)
