"""Columns of the scored transactions that a monitoring profile compares."""

from datetime import datetime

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
)
from preprocessing import INPUT_COLUMNS


IDENTIFIER_COLUMNS = ["transaction_id", "customer_id"]
MODEL_VERSION_COLUMN = "model_version"
SCORED_AT_COLUMN = "scored_at"

# Columns of the reference table and of the inference table, which a monitoring
# profile compares, so both have the same schema. The identifiers join the labels
# that arrive later, the inputs show the drift of each feature and the groups
# slice the fairness metrics.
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
