"""Data quality rules of the medallion pipeline, by table.

Each rule maps its name, shown in the pipeline data quality metrics, to a SQL
predicate that a valid row satisfies. Required fields, domains and ranges are
those of the landing zone data contract (`code/docs/data-contract.md`).
"""

from .customers import CUSTOMER_RULES
from .labels import LABEL_RULES
from .transactions import TRANSACTION_RULES


_RULES_BY_TABLE = {
    "customers": CUSTOMER_RULES,
    "transactions": TRANSACTION_RULES,
    "labels": LABEL_RULES,
}


def get_rules(table: str) -> dict[str, str]:
    """Returns the data quality rules of a table.

    A table without rules raises a `ValueError` that lists the valid ones.
    """
    try:
        return _RULES_BY_TABLE[table]
    except KeyError:
        raise ValueError(
            f"No data quality rules for {table!r}; expected one of "
            f"{sorted(_RULES_BY_TABLE)}"
        ) from None


def build_schema_rules(schema: dict[str, str]) -> dict[str, str]:
    """Builds the rules that fail when a row does not fit `schema`.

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


def build_quarantine_expr(rules: dict[str, str]) -> str:
    """Builds a SQL predicate that is true when a row fails any of the rules.

    In SQL a rule on a null column can evaluate to NULL instead of FALSE, and
    a row whose predicate is NULL matches neither `is_quarantined = true` nor
    `is_quarantined = false`, so it would be lost without a trace. Counting a
    NULL result as a failure sends every row either to the valid records or
    to the quarantine table.
    """
    checks = " AND ".join(f"COALESCE(({rule}), FALSE)" for rule in rules.values())
    return f"NOT ({checks})"
