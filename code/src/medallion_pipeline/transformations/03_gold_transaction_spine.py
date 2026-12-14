"""
The purpose of this script is to build the spine tables of our medallion
architecture. It takes the events from the bronze and silver layers and
prepares the foundational datasets (entities, timestamps, and real-time features)
used by the Feature Store to orchestrate point-in-time correct joins during
training and inference.
"""


###############################################################################
# Imports
###############################################################################

import pyspark.pipelines as dp
from pyspark.sql.functions import col, date_format, to_timestamp

from settings import (
    GOLD_TRANSACTION_SPINE_INFERENCE_TABLE,
    GOLD_TRANSACTION_SPINE_TRAINING_TABLE,
    SILVER_FRAUD_EVENTS_TABLE,
    SILVER_TRANSACTIONS_TABLE,
)


###############################################################################
# Configuration variables and constants
###############################################################################

# Source for the training spine: includes confirmed fraud labels via the
# stream-stream join watermark, guaranteeing point-in-time correctness.
training_events_source = SILVER_FRAUD_EVENTS_TABLE

# Source for the inference spine: every transaction, valid or not, without
# waiting for the stream-stream join watermark, so all of them are scored at once.
inference_events_source = SILVER_TRANSACTIONS_TABLE


###############################################################################
# Training spine
###############################################################################

gold_spine_training_table_name = GOLD_TRANSACTION_SPINE_TRAINING_TABLE
gold_spine_comment = """
This managed table acts as the spine DataFrame for machine learning
training. It contains the primary keys (`customer_id`), event times
(`timestamp`), real-time transactional features, and the target label
(`is_fraud`). It reads from `silver_fraud_events`, which includes confirmed
fraud labels via the stream-stream join watermark, guaranteeing point-in-time
correctness during training.
"""


@dp.table(name=gold_spine_training_table_name, comment=gold_spine_comment)
def gold_transaction_spine_training():
    """
    Reads the enriched transactions from `silver_fraud_events` to build the
    machine learning training spine. Passes through the primary keys, event
    timestamps, confirmed labels and real-time features necessary for the
    Feature Store's PiT lookups.
    """
    df_events = spark.readStream.table(training_events_source)

    # Force an irreversible physical transformation to bypass the optimizer:
    # we convert the date to a string with an explicit format and back to a timestamp.
    # This guarantees the removal of the hidden watermark metadata from
    # `label_available_date`.
    df_events = df_events.withColumn(
        "label_available_date",
        to_timestamp(
            date_format(col("label_available_date"), "yyyy-MM-dd HH:mm:ss.SSS")
        ),
    )

    # Select core fields strictly related to the transaction (the spine).
    # Labels are included because this spine is used exclusively for training.
    return df_events.select(
        # Primary keys & event time column
        col("transaction_id"),
        col("customer_id"),
        col("timestamp"),
        # Labels
        col("is_fraud"),
        col("label_available_date"),
        # Real-time features (available in the payload at serving time)
        col("merchant_id"),
        col("amount"),
        col("currency"),
        col("mcc_code"),
        col("mcc_category"),
        col("cross_border"),
        col("is_tor_or_vpn"),
        col("ip_country_match"),
        col("device_fingerprint_known"),
        col("payment_method"),
        col("device_type"),
        col("three_ds_result"),
        col("merchant_country"),
    )


###############################################################################
# Inference spine
###############################################################################

gold_spine_inference_table_name = GOLD_TRANSACTION_SPINE_INFERENCE_TABLE
gold_inference_spine_comment = """
This managed table acts as the spine DataFrame for production inference.
It reads `silver_transactions`, which holds every transaction as soon as it
arrives, whether or not it passed the quality rules, so each one is scored
before its fraud label arrives.

Labels (`is_fraud`, `label_available_date`) are intentionally excluded: they
are not available at serving time and arrive asynchronously via the label
enrichment step in `09_Inference_And_Label_Enrichment`.
"""


@dp.table(name=gold_spine_inference_table_name, comment=gold_inference_spine_comment)
def gold_transaction_spine_inference():
    """
    Reads every transaction from `silver_transactions`, valid or not, without
    any dependency on the stream-stream join watermark of `silver_fraud_events`.
    This guarantees that every transaction is available for scoring
    immediately, before its fraud label arrives.
    """
    return spark.readStream.table(inference_events_source).select(
        # Primary keys & event time column
        col("transaction_id"),
        col("customer_id"),
        col("timestamp"),
        # Real-time features (available in the payload at serving time)
        col("merchant_id"),
        col("amount"),
        col("currency"),
        col("mcc_code"),
        col("mcc_category"),
        col("cross_border"),
        col("is_tor_or_vpn"),
        col("ip_country_match"),
        col("device_fingerprint_known"),
        col("payment_method"),
        col("device_type"),
        col("three_ds_result"),
        col("merchant_country"),
    )
