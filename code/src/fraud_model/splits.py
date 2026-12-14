"""Label, temporal split and class weights of the training set."""

from datetime import datetime, time

from dateutil.relativedelta import relativedelta
from pyspark.sql import DataFrame
from pyspark.sql import functions as F

from columns import CLASS_WEIGHT_COLUMN, LABEL_COLUMN, TIMESTAMP_COLUMN
from settings import LABEL_MATURITY, TEST_WINDOW_MONTHS, VALIDATION_WINDOW_MONTHS


def cast_label_to_double(dataset: DataFrame) -> DataFrame:
    """Casts the `BOOLEAN` label to the `DOUBLE` that Spark ML classifiers need.

    Training and evaluation both call it right after loading the training set, so
    the label has the same type everywhere.
    """
    return dataset.withColumn(LABEL_COLUMN, F.col(LABEL_COLUMN).cast("double"))


def split_boundaries(label_horizon: datetime) -> tuple[datetime, datetime, datetime]:
    """Returns where validation starts, where test starts and where test ends.

    Test ends at the label maturity cutoff: `LABEL_MATURITY` before
    `label_horizon`, the last `label_available_at` of the data, moved back to
    midnight, so every earlier transaction has its final label. Training is
    everything before validation.
    """
    cutoff = datetime.combine((label_horizon - LABEL_MATURITY).date(), time())
    test_start = cutoff - relativedelta(months=TEST_WINDOW_MONTHS)
    validation_start = test_start - relativedelta(months=VALIDATION_WINDOW_MONTHS)
    return validation_start, test_start, cutoff


def split_by_time(
    dataset: DataFrame, boundaries: tuple[datetime, datetime, datetime]
) -> tuple[DataFrame, DataFrame, DataFrame]:
    """Splits `dataset` into training, validation and test by `transaction_at`.

    The `boundaries` come from `split_boundaries`. Each partition is a half-open
    interval, so a transaction falls in exactly one of them and none falls after
    the cutoff.
    """
    validation_start, test_start, cutoff = boundaries
    transaction_at = F.col(TIMESTAMP_COLUMN)
    return (
        dataset.filter(transaction_at < validation_start),
        dataset.filter(
            (transaction_at >= validation_start) & (transaction_at < test_start)
        ),
        dataset.filter((transaction_at >= test_start) & (transaction_at < cutoff)),
    )


def class_weights(class_counts: dict[bool, int]) -> dict[bool, float]:
    """Returns the inverse-frequency weight of each class from its row count.

    Each weight is the rows over twice the rows of the class, so both classes
    weigh the same in the loss.

    Raises:
        ValueError: If a class has no rows or there are rows without a label.
    """
    if set(class_counts) != {True, False}:
        msg = f"Class weights need fraud and legitimate rows only: {class_counts}"
        raise ValueError(msg)
    total = sum(class_counts.values())
    return {label: total / (2 * count) for label, count in class_counts.items()}


def add_class_weights(dataset: DataFrame) -> DataFrame:
    """Adds `CLASS_WEIGHT_COLUMN` with the weight of the class of each row.

    The weights are computed on `dataset` itself, so they only use the data
    that is trained on.
    """
    is_fraud = F.col(LABEL_COLUMN).cast("boolean")
    class_counts = dict(dataset.groupBy(is_fraud).count().collect())
    weights = class_weights(class_counts)
    return dataset.withColumn(
        CLASS_WEIGHT_COLUMN,
        F.when(is_fraud, weights[True]).otherwise(weights[False]),
    )
