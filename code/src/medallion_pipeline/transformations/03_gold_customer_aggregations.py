"""Gold layer: behavioral features of each customer over rolling windows.

Every transaction gets the aggregates of the customer's earlier transactions over
the last hour, day, week and month, so each row holds only what was known just
before it. The Feature Store joins these rows to the transaction spines with an
AS OF join on `transaction_at`. The windows are computed in batch, because a
rolling window over every transaction has no streaming equivalent.
"""


###############################################################################
# Imports
###############################################################################

import pyspark.pipelines as dp
from pyspark.sql import DataFrame, Window, WindowSpec
from pyspark.sql import functions as F

from settings import (
    GOLD_CUSTOMER_AGGREGATIONS_INFERENCE_TABLE,
    GOLD_CUSTOMER_AGGREGATIONS_TRAINING_TABLE,
    SILVER_FRAUD_EVENTS_TABLE,
    SILVER_LABELS_TABLE,
    SILVER_TRANSACTIONS_TABLE,
    WINDOW_1H_MS,
    WINDOW_7D_MS,
    WINDOW_24H_MS,
    WINDOW_30D_MS,
)


###############################################################################
# Rolling window features
###############################################################################

# Keeps the ratio defined when the 30-day average is 0.
EPSILON = 1e-6


def _trailing_window(length_ms: int) -> WindowSpec:
    """Frames the customer's transactions in the `length_ms` before each one.

    The upper bound of -1 ms leaves the current transaction out of its own
    features, since it is unknown until it happens, together with any other
    transaction of the customer at the same instant.
    """
    return (
        Window.partitionBy("customer_id")
        .orderBy(F.unix_millis("transaction_at"))
        .rangeBetween(-length_ms, -1)
    )


def _compute_aggregations(events: DataFrame) -> DataFrame:
    """Computes the rolling window features of every transaction in one pass.

    `events` holds one row per transaction with its customer, `transaction_at`,
    the transaction fields and `is_fraud`; the result holds one row per customer
    and transaction instant with the behavioral features.
    """
    window_1h = _trailing_window(WINDOW_1H_MS)
    window_24h = _trailing_window(WINDOW_24H_MS)
    window_7d = _trailing_window(WINDOW_7D_MS)
    window_30d = _trailing_window(WINDOW_30D_MS)

    # Counts are 0 over an empty window and sums are made 0, which is their value
    # without history. Averages, maxima and minima stay null, because they are
    # undefined without history; the training pipeline imputes them and logs how.
    features = events.select(
        "customer_id",
        "transaction_at",
        F.count("transaction_id").over(window_1h).alias("count_tx_1h"),
        F.coalesce(F.sum("amount").over(window_1h), F.lit(0)).alias("sum_amount_1h"),
        F.avg("amount").over(window_1h).alias("avg_amount_1h"),
        F.size(F.collect_set("merchant_id").over(window_1h)).alias(
            "distinct_merchants_1h"
        ),
        F.count_if("cross_border").over(window_1h).alias("count_cross_border_1h"),
        F.count("transaction_id").over(window_24h).alias("count_tx_24h"),
        F.coalesce(F.sum("amount").over(window_24h), F.lit(0)).alias("sum_amount_24h"),
        F.avg("amount").over(window_24h).alias("avg_amount_24h"),
        F.max("amount").over(window_24h).alias("max_amount_24h"),
        F.size(F.collect_set("merchant_id").over(window_24h)).alias(
            "distinct_merchants_24h"
        ),
        F.size(F.collect_set("merchant_country").over(window_24h)).alias(
            "distinct_countries_24h"
        ),
        F.count_if("is_tor_or_vpn").over(window_24h).alias("count_tor_vpn_24h"),
        F.count_if(F.col("three_ds_result") == "failed")
        .over(window_24h)
        .alias("count_3ds_failed_24h"),
        F.count("transaction_id").over(window_7d).alias("count_tx_7d"),
        F.coalesce(F.sum("amount").over(window_7d), F.lit(0)).alias("sum_amount_7d"),
        F.avg("amount").over(window_7d).alias("avg_amount_7d"),
        F.size(F.collect_set("merchant_id").over(window_7d)).alias(
            "distinct_merchants_7d"
        ),
        F.size(F.collect_set("merchant_country").over(window_7d)).alias(
            "distinct_countries_7d"
        ),
        F.size(F.collect_set("device_type").over(window_7d)).alias(
            "distinct_devices_7d"
        ),
        F.count("transaction_id").over(window_30d).alias("count_tx_30d"),
        F.coalesce(F.sum("amount").over(window_30d), F.lit(0)).alias("sum_amount_30d"),
        F.avg("amount").over(window_30d).alias("avg_amount_30d"),
        F.max("amount").over(window_30d).alias("max_amount_30d"),
        F.min("amount").over(window_30d).alias("min_amount_30d"),
        F.size(F.collect_set("merchant_id").over(window_30d)).alias(
            "distinct_merchants_30d"
        ),
        F.size(F.collect_set("merchant_country").over(window_30d)).alias(
            "distinct_countries_30d"
        ),
        F.count_if("is_fraud").over(window_30d).alias("num_fraud_confirmed_30d"),
    )

    # Null when the customer has no history in the last 30 days, and imputed to
    # 1.0, "spending as usual", the most conservative baseline for a customer
    # without prior activity in the window.
    return features.withColumn(
        "spend_24h_vs_avg_30d_ratio",
        F.coalesce(
            F.col("sum_amount_24h") / (F.col("avg_amount_30d") + F.lit(EPSILON)),
            F.lit(1.0),
        ),
    )


###############################################################################
# Feature tables
###############################################################################

# Both tables share the columns and differ only in the name of the primary key,
# which must be unique. The primary key makes each one a feature table in Unity
# Catalog; TIMESERIES marks the time column of the AS OF join.
AGGREGATIONS_SCHEMA_TEMPLATE = """
    customer_id STRING NOT NULL,
    transaction_at TIMESTAMP NOT NULL,
    count_tx_1h BIGINT,
    sum_amount_1h DECIMAL(28,2),
    avg_amount_1h DECIMAL(22,6),
    distinct_merchants_1h INT,
    count_cross_border_1h BIGINT,
    count_tx_24h BIGINT,
    sum_amount_24h DECIMAL(28,2),
    avg_amount_24h DECIMAL(22,6),
    max_amount_24h DECIMAL(18,2),
    distinct_merchants_24h INT,
    distinct_countries_24h INT,
    count_tor_vpn_24h BIGINT,
    count_3ds_failed_24h BIGINT,
    count_tx_7d BIGINT,
    sum_amount_7d DECIMAL(28,2),
    avg_amount_7d DECIMAL(22,6),
    distinct_merchants_7d INT,
    distinct_countries_7d INT,
    distinct_devices_7d INT,
    count_tx_30d BIGINT,
    sum_amount_30d DECIMAL(28,2),
    avg_amount_30d DECIMAL(22,6),
    max_amount_30d DECIMAL(18,2),
    min_amount_30d DECIMAL(18,2),
    distinct_merchants_30d INT,
    distinct_countries_30d INT,
    num_fraud_confirmed_30d BIGINT,
    spend_24h_vs_avg_30d_ratio DOUBLE,
    CONSTRAINT {primary_key} PRIMARY KEY (customer_id, transaction_at TIMESERIES)
"""

AGGREGATIONS_TRAINING_COMMENT = (
    "Gold layer. Feature table with the behavioral features of each customer over "
    "the hour, day, week and month before every valid labelled transaction, for "
    "training. Source: `silver_fraud_events`."
)


@dp.materialized_view(
    name=GOLD_CUSTOMER_AGGREGATIONS_TRAINING_TABLE,
    comment=AGGREGATIONS_TRAINING_COMMENT,
    schema=AGGREGATIONS_SCHEMA_TEMPLATE.format(
        primary_key="gold_customer_aggregations_training_pk"
    ),
    cluster_by_auto=True,
    cluster_by=["customer_id", "transaction_at"],
)
def gold_customer_aggregations_training() -> DataFrame:
    """Computes the features of the valid labelled transactions.

    Reads `silver_fraud_events`, which carries the fraud label that
    `num_fraud_confirmed_30d` counts.
    """
    return _compute_aggregations(spark.read.table(SILVER_FRAUD_EVENTS_TABLE))


AGGREGATIONS_INFERENCE_COMMENT = (
    "Gold layer. Feature table with the behavioral features of each customer over "
    "the hour, day, week and month before every transaction, valid or not, for "
    "scoring. Sources: `silver_transactions` and `silver_labels`."
)


@dp.materialized_view(
    name=GOLD_CUSTOMER_AGGREGATIONS_INFERENCE_TABLE,
    comment=AGGREGATIONS_INFERENCE_COMMENT,
    schema=AGGREGATIONS_SCHEMA_TEMPLATE.format(
        primary_key="gold_customer_aggregations_inference_pk"
    ),
    cluster_by_auto=True,
    cluster_by=["customer_id", "transaction_at"],
)
def gold_customer_aggregations_inference() -> DataFrame:
    """Computes the features of every transaction, valid or not.

    Reads `silver_transactions` instead of `silver_fraud_events`, so a
    transaction does not wait for its label to be scored. The labels that have
    arrived are joined for `num_fraud_confirmed_30d`; a transaction without one
    has a null `is_fraud`, which `count_if` does not count as fraud.
    """
    labels = spark.read.table(SILVER_LABELS_TABLE).select("transaction_id", "is_fraud")
    events = spark.read.table(SILVER_TRANSACTIONS_TABLE).join(
        labels, on="transaction_id", how="left"
    )
    return _compute_aggregations(events)
