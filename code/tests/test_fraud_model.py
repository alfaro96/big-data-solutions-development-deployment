"""Tests of the model functions that run without Spark."""

import inspect
from datetime import datetime

import numpy as np
import pytest
from pyspark.sql.types import (
    BooleanType,
    DoubleType,
    IntegerType,
    StringType,
    StructField,
    StructType,
    TimestampType,
)

from evaluation import THRESHOLD_GRID, find_best_threshold, threshold_metrics
from features import NON_NULL_AGGREGATIONS, compute_aggregations
from preprocessing import classify_columns
from splits import class_weights, split_boundaries


def test_split_ends_at_the_label_maturity_cutoff():
    boundaries = split_boundaries(datetime(2027, 1, 1, 0, 30))

    assert boundaries == (
        datetime(2026, 5, 1),
        datetime(2026, 8, 1),
        datetime(2026, 11, 1),
    )


def test_both_classes_weigh_the_same():
    counts = {True: 10, False: 990}

    weights = class_weights(counts)

    assert weights[True] * counts[True] == pytest.approx(weights[False] * counts[False])


@pytest.mark.parametrize("counts", [{False: 990}, {True: 10, False: 980, None: 10}])
def test_class_weights_need_both_classes_and_labels(counts):
    with pytest.raises(ValueError):
        class_weights(counts)


def test_threshold_metrics_count_the_fraud_class():
    y_true = np.array([1, 1, 0, 0])
    y_prob = np.array([0.9, 0.4, 0.6, 0.1])

    precision, recall, f1 = threshold_metrics(y_true, y_prob)

    at_half = int(np.argmin(np.abs(THRESHOLD_GRID - 0.5)))
    assert (precision[at_half], recall[at_half]) == (0.5, 0.5)
    assert f1[at_half] == pytest.approx(0.5)


def test_best_threshold_separates_the_classes():
    threshold, f1 = find_best_threshold(np.array([1, 0, 0]), np.array([0.8, 0.3, 0.2]))

    assert 0.3 < threshold <= 0.8
    assert f1 == 1.0


def test_only_nullable_numeric_features_are_imputed():
    schema = StructType(
        [
            StructField("is_fraud", BooleanType()),
            StructField("transaction_at", TimestampType()),
            StructField("amount", DoubleType()),
            StructField("count_tx_1h", IntegerType()),
            StructField("cross_border", BooleanType()),
            StructField("payment_method", StringType()),
        ]
    )

    columns = classify_columns(schema)

    assert columns.imputed == ["amount"]
    assert columns.non_null == ["count_tx_1h"]
    assert columns.boolean == ["cross_border"]
    assert columns.categorical == ["payment_method"]


def test_non_null_aggregations_are_computed():
    """A renamed aggregation would be imputed by default, so the list must follow."""
    source = inspect.getsource(compute_aggregations)

    for column in NON_NULL_AGGREGATIONS:
        assert f'"{column}"' in source
