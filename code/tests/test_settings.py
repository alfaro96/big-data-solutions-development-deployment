"""Tests of the names and parameters shared by the pipeline layers."""

import settings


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
