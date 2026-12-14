"""Fairness metrics of the decisions of the model across groups of customers."""

from functools import partial

import numpy as np
import pandas as pd
from fairlearn.metrics import MetricFrame, count, false_positive_rate, selection_rate
from sklearn.metrics import precision_score, recall_score

from columns import LABEL_COLUMN, PREDICTION_COLUMN


# Groupings of the age and the income of the customer, two sensitive attributes
# that the model reads (`age` and `income_bracket`), so that its decisions can be
# compared across their groups.
FAIRNESS_ATTRIBUTES = ["age_group", "income_group"]

# Fairness metrics under the names of Databricks data profiling, so that the
# values measured before deploying can be compared with those of monitoring.
# Precision and recall are NaN in a group without flagged transactions or
# without frauds, instead of a misleading 0.
FAIRNESS_METRICS = {
    "statistical_parity": selection_rate,
    "predictive_parity": partial(precision_score, zero_division=np.nan),
    "equal_opportunity": partial(recall_score, zero_division=np.nan),
    "predictive_equality": false_positive_rate,
}


def _frauds(y_true: pd.Series, y_pred: pd.Series) -> int:
    return int(y_true.sum())


def measure_fairness(scores: pd.DataFrame, attribute: str) -> MetricFrame:
    """Measures the fairness metrics of each group of `attribute` in `scores`.

    `scores` holds the label and the prediction of each transaction, and the
    `attribute` that defines the groups; rows without a value of `attribute`
    are left out. Besides the metrics, each group has its rows and its frauds,
    so that the size behind each value can be judged.
    """
    known = scores.dropna(subset=[attribute])
    return MetricFrame(
        metrics={"rows": count, "frauds": _frauds, **FAIRNESS_METRICS},
        y_true=known[LABEL_COLUMN],
        y_pred=known[PREDICTION_COLUMN],
        sensitive_features=known[attribute],
    )


def fairness_by_group(fairness: MetricFrame) -> pd.DataFrame:
    """Returns the rows, the frauds and the fairness metrics of each group.

    `MetricFrame` keeps every metric as a float, so the counts become integers
    again.
    """
    return fairness.by_group.astype({"rows": int, "frauds": int})


def fairness_gaps(fairness: MetricFrame) -> dict[str, float]:
    """Returns the difference between the highest and lowest group of each metric."""
    return fairness.difference()[list(FAIRNESS_METRICS)].to_dict()
