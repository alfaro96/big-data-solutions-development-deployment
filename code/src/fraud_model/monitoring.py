"""Scored transactions that monitoring compares, and how it judges the champion."""

import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TypeVar

from dateutil.relativedelta import relativedelta
from pyspark.ml.functions import vector_to_array
from pyspark.sql import DataFrame
from pyspark.sql import functions as F

from columns import (
    FAIRNESS_ATTRIBUTES,
    FRAUD_CLASS,
    FRAUD_PROBABILITY_COLUMN,
    LABEL_COLUMN,
    PREDICTION_COLUMN,
    PROBABILITY_COLUMN,
    RAW_PREDICTION_COLUMN,
)
from evaluation import compute_metrics
from preprocessing import INPUT_COLUMNS
from settings import (
    MIN_MONITORING_FRAUDS,
    MIN_RETRAINING_INTERVAL_MONTHS,
    MIN_TEST_AUC_PR,
    MONITORING_WINDOW_MONTHS,
)
from splits import split_boundaries


T = TypeVar("T")

IDENTIFIER_COLUMNS = ["transaction_id", "customer_id"]
MODEL_VERSION_COLUMN = "model_version"
SCORED_AT_COLUMN = "scored_at"

# Columns of the reference table and of the inference table, which a monitoring
# profile compares, so both have the same schema. The identifiers join the labels
# that arrive later, and the inputs and the groups show the drift of each column.
MONITORED_COLUMNS = [
    *IDENTIFIER_COLUMNS,
    *INPUT_COLUMNS,
    *FAIRNESS_ATTRIBUTES,
    FRAUD_PROBABILITY_COLUMN,
    PREDICTION_COLUMN,
    LABEL_COLUMN,
    MODEL_VERSION_COLUMN,
    SCORED_AT_COLUMN,
]


def build_monitored_predictions(
    predictions: DataFrame, model_version: str, scored_at: datetime
) -> DataFrame:
    """Selects the `MONITORED_COLUMNS` of the transactions that a model scored.

    The prediction and the label are booleans, like the label of the data
    contract. The label is null when `predictions` has none yet, as when new
    transactions are scored. Every row gets the same `scored_at`, the moment of
    the batch.
    """
    label = F.col(LABEL_COLUMN) if LABEL_COLUMN in predictions.columns else F.lit(None)
    return predictions.withColumns(
        {
            FRAUD_PROBABILITY_COLUMN: vector_to_array(PROBABILITY_COLUMN)[FRAUD_CLASS],
            PREDICTION_COLUMN: F.col(PREDICTION_COLUMN).cast("boolean"),
            LABEL_COLUMN: label.cast("boolean"),
            MODEL_VERSION_COLUMN: F.lit(model_version),
            SCORED_AT_COLUMN: F.lit(scored_at),
        }
    ).select(MONITORED_COLUMNS)


@dataclass(frozen=True)
class DegradationDecision:
    """Whether the champion has degraded and should be retrained, and why."""

    is_degraded: bool
    reason: str


@dataclass(frozen=True)
class RetrainingDecision:
    """Whether monitoring triggers a retraining of the model, and why."""

    should_retrain: bool
    reason: str


def wait_until(
    poll: Callable[[], T],
    is_done: Callable[[T], bool],
    timeout: timedelta,
    interval: timedelta,
    sleep: Callable[[float], object] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> T:
    """Calls `poll` every `interval` until `is_done` accepts its result.

    Returns that last result. Raises `TimeoutError` once `timeout` has passed,
    so an operation that never ends stops the process with an error instead of
    waiting forever.
    """
    deadline = clock() + timeout.total_seconds()
    while not is_done(result := poll()):
        if clock() >= deadline:
            msg = f"Not done after {timeout}"
            raise TimeoutError(msg)
        sleep(interval.total_seconds())
    return result


def monitoring_window(label_horizon: datetime) -> tuple[datetime, datetime]:
    """Returns where the predictions that monitoring evaluates start and end.

    The window ends at the label maturity cutoff of `label_horizon`, the last
    `label_available_at` of the labels, so every transaction in it has its final
    label, and spans the `MONITORING_WINDOW_MONTHS` before the cutoff.
    """
    *_, cutoff = split_boundaries(label_horizon)
    return cutoff - relativedelta(months=MONITORING_WINDOW_MONTHS), cutoff


def compute_monitored_metrics(predictions: DataFrame) -> dict[str, float]:
    """Computes the metrics of `compute_metrics` on monitored predictions.

    Monitored predictions hold the fraud probability instead of the raw
    prediction vector, and boolean labels, so they are turned into the columns
    that the Spark ML evaluators read. The fraud probability ranks the
    transactions in the same order as the raw prediction.
    """
    return compute_metrics(
        predictions.select(
            F.col(LABEL_COLUMN).cast("double").alias(LABEL_COLUMN),
            F.col(PREDICTION_COLUMN).cast("double").alias(PREDICTION_COLUMN),
            F.col(FRAUD_PROBABILITY_COLUMN).alias(RAW_PREDICTION_COLUMN),
        )
    )


def decide_degradation(frauds: int, auc_pr: float | None) -> DegradationDecision:
    """Decides whether the champion has degraded on the monitoring window.

    The champion is judged only when the window has `MIN_MONITORING_FRAUDS`
    confirmed frauds, and it has degraded when its AUC-PR falls below
    `MIN_TEST_AUC_PR`, the minimum that the promotion requires of every
    champion. `auc_pr` may be `None` only when there are too few frauds.
    """
    if frauds < MIN_MONITORING_FRAUDS:
        return DegradationDecision(
            False,
            f"Only {frauds} confirmed frauds in the window, fewer than the "
            f"{MIN_MONITORING_FRAUDS} needed to judge the champion.",
        )
    if auc_pr is None:
        msg = f"The window has {frauds} frauds but no AUC-PR to judge"
        raise ValueError(msg)
    if auc_pr < MIN_TEST_AUC_PR:
        return DegradationDecision(
            True,
            f"AUC-PR {auc_pr:.4f} is below {MIN_TEST_AUC_PR}, the minimum of every "
            "champion.",
        )
    return DegradationDecision(
        False, f"AUC-PR {auc_pr:.4f} meets the minimum of every champion."
    )


def decide_retraining(
    is_degraded: bool, label_horizon: datetime, newest_label_horizon: datetime
) -> RetrainingDecision:
    """Decides whether a degraded champion triggers a retraining.

    `newest_label_horizon` is the label horizon of the newest registered version,
    the last one trained. A retraining only helps with final labels that version
    did not have, so it is triggered once `label_horizon` has moved
    `MIN_RETRAINING_INTERVAL_MONTHS` past it. Otherwise a champion that stays
    degraded, because no candidate beat it, would retrain on almost the same data
    every cycle.
    """
    if not is_degraded:
        return RetrainingDecision(False, "The champion has not degraded.")
    next_retraining = newest_label_horizon + relativedelta(
        months=MIN_RETRAINING_INTERVAL_MONTHS
    )
    if label_horizon < next_retraining:
        return RetrainingDecision(
            False,
            f"The newest version was trained with labels up to "
            f"{newest_label_horizon:%Y-%m-%d}; the next retraining waits for labels "
            f"up to {next_retraining:%Y-%m-%d}.",
        )
    return RetrainingDecision(
        True,
        f"The champion has degraded and the labels have moved past "
        f"{next_retraining:%Y-%m-%d}.",
    )
