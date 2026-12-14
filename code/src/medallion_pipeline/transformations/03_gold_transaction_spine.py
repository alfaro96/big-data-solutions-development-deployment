"""Gold layer: transaction spines, the rows the feature tables are joined to.

The training spine holds the valid transactions with their fraud label; the
inference spine holds every transaction as soon as it arrives, so it can be
scored before its label exists.
"""


###############################################################################
# Imports
###############################################################################

import pyspark.pipelines as dp
from pyspark.sql import DataFrame

from schemas import TRANSACTION_SCHEMA
from settings import (
    GOLD_TRANSACTION_SPINE_INFERENCE_TABLE,
    GOLD_TRANSACTION_SPINE_TRAINING_TABLE,
    SILVER_FRAUD_EVENTS_TABLE,
    SILVER_TRANSACTIONS_TABLE,
)


###############################################################################
# Spines
###############################################################################

# Both spines carry every contract column, so a new field reaches them at once.
TRANSACTION_COLUMNS = list(TRANSACTION_SCHEMA)

TRAINING_SPINE_COMMENT = (
    "Gold layer. Valid credit card transactions with their fraud label, from "
    "`silver_fraud_events`: the spine of the training set, joined to the feature "
    "tables on `customer_id` as of `transaction_at`."
)


@dp.table(
    name=GOLD_TRANSACTION_SPINE_TRAINING_TABLE,
    comment=TRAINING_SPINE_COMMENT,
    cluster_by_auto=True,
)
def gold_transaction_spine_training() -> DataFrame:
    """Streams the labelled valid transactions."""
    return spark.readStream.table(SILVER_FRAUD_EVENTS_TABLE).select(
        *TRANSACTION_COLUMNS, "is_fraud", "label_available_at"
    )


INFERENCE_SPINE_COMMENT = (
    "Gold layer. Every credit card transaction from `silver_transactions`, valid "
    "or not, as soon as it arrives, so it can be scored before its label exists. "
    "`is_valid` tells whether it passed the data quality rules. Labels are joined "
    "later, when they arrive."
)


@dp.table(
    name=GOLD_TRANSACTION_SPINE_INFERENCE_TABLE,
    comment=INFERENCE_SPINE_COMMENT,
    cluster_by_auto=True,
)
def gold_transaction_spine_inference() -> DataFrame:
    """Streams every transaction, valid or not, with its `is_valid` flag."""
    return spark.readStream.table(SILVER_TRANSACTIONS_TABLE).select(
        *TRANSACTION_COLUMNS, "is_valid"
    )
