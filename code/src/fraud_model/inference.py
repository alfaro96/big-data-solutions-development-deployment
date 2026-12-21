"""Transactions that batch inference scores and labels that it adds to them later."""

from datetime import datetime

from pyspark.sql import DataFrame
from pyspark.sql import functions as F

from columns import LABEL_COLUMN, TIMESTAMP_COLUMN


TRANSACTION_KEY = "transaction_id"
VALIDITY_COLUMN = "is_valid"

# Condition of the merges into the inference table, which has one row per
# transaction.
TRANSACTION_MATCH = f"target.{TRANSACTION_KEY} = source.{TRANSACTION_KEY}"


def select_transactions_to_score(
    spine: DataFrame, scored: DataFrame, start: datetime
) -> DataFrame:
    """Returns the valid transactions of `spine` from `start` on that `scored` lacks.

    `start` is the label maturity cutoff of the model: earlier transactions are in
    its training data. Invalid transactions are left out, because the model does
    not impute every feature and fails the whole batch at a null one. The anti
    join skips what an earlier run already scored, so a run only computes the
    features of new transactions.
    """
    return (
        spine.filter(F.col(VALIDITY_COLUMN) & (F.col(TIMESTAMP_COLUMN) >= start))
        .drop(VALIDITY_COLUMN)
        .join(scored.select(TRANSACTION_KEY), TRANSACTION_KEY, "left_anti")
    )


def select_labels(labels: DataFrame) -> DataFrame:
    """Returns one label per transaction, the source of the merge of the labels.

    A merge fails when two source rows match the same target row. The data
    contract delivers at least once and a label never changes, so keeping any
    one of the repeated rows of a transaction keeps its label.
    """
    return labels.select(TRANSACTION_KEY, LABEL_COLUMN).dropDuplicates(
        [TRANSACTION_KEY]
    )
