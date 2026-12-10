"""
Exposes the main rule retrieval function `get_rules` used by the Lakeflow
pipelines.

This encapsulates the logic of aggregating rules from different business
domains, keeping the main pipeline script clean and focused purely on data
flow.
"""


###############################################################################
# Imports
###############################################################################

# Specific rule generation functions from our local domain modules
from .customers import get_customer_rules
from .transactions import get_transaction_rules
from .labels import get_label_rules


###############################################################################
# Functions
###############################################################################


def _get_all_rules_as_list_of_dict():
    """
    Returns the complete catalog of data quality rules for the entire project,
    combining customers, transactions, and labels into a single list.
    """
    all_rules = []
    all_rules.extend(get_customer_rules())
    all_rules.extend(get_transaction_rules())
    all_rules.extend(get_label_rules())

    return all_rules


def get_rules(tag):
    """
    Loads data quality rules from the central repository matching the
    given tag.

    Returns a dictionary formatted specifically for the `@dp.expect_all`
    decorator, where the key is the rule name and the value is the SQL
    constraint.
    """
    return {
        row["name"]: row["constraint"]
        for row in _get_all_rules_as_list_of_dict()
        if row["tag"] == tag
    }


def build_quarantine_expr(rules: dict[str, str]) -> str:
    """
    Builds a SQL predicate that is true when a row fails any of the rules.

    In SQL a rule on a null column can evaluate to NULL instead of FALSE, and
    a row whose predicate is NULL matches neither `is_quarantined = true` nor
    `is_quarantined = false`, so it would be lost without a trace. Counting a
    NULL result as a failure sends every row either to the valid records or
    to the quarantine table.
    """
    checks = " AND ".join(f"COALESCE(({rule}), FALSE)" for rule in rules.values())
    return f"NOT ({checks})"


def build_schema_rules(schema: dict[str, str]) -> dict[str, str]:
    """
    Builds the rules that fail when a row does not fit `schema`.

    Auto Loader stores in `_rescued_data` the fields that are not in the schema
    of the source files or differ from it only in letter case, so a row with
    rescued data has lost values. Silver casts with `try_cast`, which returns
    NULL instead of failing, and keeps the original strings in the `_raw`
    struct: a value that was present in `_raw` but is NULL after the cast did
    not match the declared type, which one rule per column detects.
    """
    type_rules = {
        f"{column}_has_valid_type": f"_raw.`{column}` IS NULL OR `{column}` IS NOT NULL"
        for column in schema
    }
    return {"no_rescued_data": "_rescued_data IS NULL"} | type_rules
