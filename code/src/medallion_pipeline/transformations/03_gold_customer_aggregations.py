"""Gold layer: behavioral features of each customer over rolling windows.

Every transaction gets the aggregates of the customer's earlier valid transactions
over the last hour, day, week and month, so each row holds only what was known
just before it. The Feature Store joins these rows to the transaction spines with
an AS OF join on `transaction_at`. The windows are computed in batch, because a
rolling window over every transaction has no streaming equivalent.
"""


###############################################################################
# Imports
###############################################################################

import pyspark.pipelines as dp
from pyspark.sql import DataFrame, Window, WindowSpec
from pyspark.sql import functions as F

from settings import (
    GOLD_CUSTOMER_AGGREGATIONS_TABLE,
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
    the transaction fields, `is_fraud` and `label_available_at`; the result
    holds one row per customer and transaction instant with the behavioral
    features.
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
            "distinct_merchant_countries_24h"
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
            "distinct_merchant_countries_7d"
        ),
        F.size(F.collect_set("device_type").over(window_7d)).alias(
            "distinct_device_types_7d"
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
            "distinct_merchant_countries_30d"
        ),
        # A fraud counts only once its label was available before this
        # transaction. Labels arrive up to `LABEL_MAX_DELAY` after their
        # transaction, so counting every label in the window would give training
        # a value unknown at scoring time.
        F.size(
            F.filter(
                F.collect_list(
                    F.when(F.col("is_fraud"), F.col("label_available_at"))
                ).over(window_30d),
                lambda label_available_at: label_available_at < F.col("transaction_at"),
            )
        ).alias("num_fraud_confirmed_30d"),
    )

    # Null without spend in the last 30 days, like the other statistics: the
    # 24-hour window lies inside the 30-day one, so there is nothing to compare.
    daily_spend_30d = F.col("sum_amount_30d") / (WINDOW_30D_MS // WINDOW_24H_MS)
    return features.withColumn(
        "spend_24h_vs_daily_avg_30d_ratio",
        F.try_divide(F.col("sum_amount_24h"), daily_spend_30d).cast("double"),
    )


###############################################################################
# Feature table
###############################################################################

# The primary key makes this a feature table in Unity Catalog; TIMESERIES marks
# the time column of the AS OF join. In the column comments, "before" means the
# customer's valid transactions earlier than the one the row describes.
AGGREGATIONS_SCHEMA = """
    customer_id STRING NOT NULL,
    transaction_at TIMESTAMP NOT NULL
        COMMENT 'Instant of the transaction the features describe',
    count_tx_1h BIGINT COMMENT 'Transactions in the hour before',
    sum_amount_1h DECIMAL(28,2) COMMENT 'Total amount in the hour before',
    avg_amount_1h DECIMAL(22,6) COMMENT 'Average amount in the hour before',
    distinct_merchants_1h INT COMMENT 'Distinct merchants in the hour before',
    count_cross_border_1h BIGINT
        COMMENT 'Cross-border transactions in the hour before',
    count_tx_24h BIGINT COMMENT 'Transactions in the 24 hours before',
    sum_amount_24h DECIMAL(28,2) COMMENT 'Total amount in the 24 hours before',
    avg_amount_24h DECIMAL(22,6) COMMENT 'Average amount in the 24 hours before',
    max_amount_24h DECIMAL(18,2) COMMENT 'Largest amount in the 24 hours before',
    distinct_merchants_24h INT COMMENT 'Distinct merchants in the 24 hours before',
    distinct_merchant_countries_24h INT
        COMMENT 'Distinct merchant countries in the 24 hours before',
    count_tor_vpn_24h BIGINT
        COMMENT 'Transactions through Tor or a VPN in the 24 hours before',
    count_3ds_failed_24h BIGINT
        COMMENT 'Failed 3-D Secure authentications in the 24 hours before',
    count_tx_7d BIGINT COMMENT 'Transactions in the 7 days before',
    sum_amount_7d DECIMAL(28,2) COMMENT 'Total amount in the 7 days before',
    avg_amount_7d DECIMAL(22,6) COMMENT 'Average amount in the 7 days before',
    distinct_merchants_7d INT COMMENT 'Distinct merchants in the 7 days before',
    distinct_merchant_countries_7d INT
        COMMENT 'Distinct merchant countries in the 7 days before',
    distinct_device_types_7d INT
        COMMENT 'Distinct device types in the 7 days before',
    count_tx_30d BIGINT COMMENT 'Transactions in the 30 days before',
    sum_amount_30d DECIMAL(28,2) COMMENT 'Total amount in the 30 days before',
    avg_amount_30d DECIMAL(22,6) COMMENT 'Average amount in the 30 days before',
    max_amount_30d DECIMAL(18,2) COMMENT 'Largest amount in the 30 days before',
    min_amount_30d DECIMAL(18,2) COMMENT 'Smallest amount in the 30 days before',
    distinct_merchants_30d INT COMMENT 'Distinct merchants in the 30 days before',
    distinct_merchant_countries_30d INT
        COMMENT 'Distinct merchant countries in the 30 days before',
    num_fraud_confirmed_30d BIGINT
        COMMENT 'Frauds in the 30 days before whose label was available by then',
    spend_24h_vs_daily_avg_30d_ratio DOUBLE
        COMMENT 'Amount in the 24 hours before over the 30-day daily average',
    CONSTRAINT gold_customer_aggregations_pk
        PRIMARY KEY (customer_id, transaction_at TIMESERIES)
"""

# Fields of a transaction that enter the history of later ones. An invalid
# transaction keeps its own row, so it can be scored, but these fields are nulled
# so that it never counts in a window: the features only use valid data, as
# training does.
HISTORY_COLUMNS = [
    "transaction_id",
    "amount",
    "merchant_id",
    "merchant_country",
    "device_type",
    "cross_border",
    "is_tor_or_vpn",
    "three_ds_result",
    "is_fraud",
    "label_available_at",
]

AGGREGATIONS_COMMENT = (
    "Gold layer. Feature table with the behavioral features of each customer over "
    "the hour, day, week and month before every transaction, from the valid "
    "transactions and the fraud labels available by then. Shared by the training "
    "and inference spines. Sources: `silver_transactions` and `silver_labels`."
)


@dp.materialized_view(
    name=GOLD_CUSTOMER_AGGREGATIONS_TABLE,
    comment=AGGREGATIONS_COMMENT,
    schema=AGGREGATIONS_SCHEMA,
    cluster_by_auto=True,
    cluster_by=["customer_id", "transaction_at"],
)
def gold_customer_aggregations() -> DataFrame:
    """Computes the features of every transaction with a customer and an instant.

    Reads every transaction from `silver_transactions`, so the history does not
    depend on when the labels arrive and a transaction does not wait for its own
    label to be scored. A transaction without a customer or an instant has no
    row: the AS OF join cannot look it up.
    """
    labels = spark.read.table(SILVER_LABELS_TABLE).select(
        "transaction_id", "is_fraud", "label_available_at"
    )
    events = (
        spark.read.table(SILVER_TRANSACTIONS_TABLE)
        .filter("customer_id IS NOT NULL AND transaction_at IS NOT NULL")
        .join(labels, on="transaction_id", how="left")
        .select(
            "customer_id",
            "transaction_at",
            *[
                F.when(F.col("is_valid"), F.col(column)).alias(column)
                for column in HISTORY_COLUMNS
            ],
        )
    )

    # Transactions of a customer at the same instant get the same features,
    # because the range frame leaves all of them out of each other's windows, so
    # one row per instant keeps the primary key unique.
    return _compute_aggregations(events).dropDuplicates(
        ["customer_id", "transaction_at"]
    )
