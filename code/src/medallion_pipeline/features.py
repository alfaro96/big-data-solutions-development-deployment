"""Behavioral features of the customers, as functions over DataFrames.

The gold layer applies them to the transactions and labels of silver. They read
and write nothing, so they can be imported, and tested, without the pipeline.
"""

from pyspark.sql import DataFrame, Window, WindowSpec
from pyspark.sql import functions as F

from settings import WINDOW_1H_MS, WINDOW_7D_MS, WINDOW_24H_MS, WINDOW_30D_MS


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


# Aggregations that are never null: counts are 0 over an empty window and sums
# are made 0. The other aggregations are null without history, and the model
# imputes them.
NON_NULL_AGGREGATIONS = [
    "count_tx_1h",
    "sum_amount_1h",
    "distinct_merchants_1h",
    "count_cross_border_1h",
    "count_tx_24h",
    "sum_amount_24h",
    "distinct_merchants_24h",
    "distinct_merchant_countries_24h",
    "count_tor_vpn_24h",
    "count_3ds_failed_24h",
    "count_tx_7d",
    "sum_amount_7d",
    "distinct_merchants_7d",
    "distinct_merchant_countries_7d",
    "distinct_device_types_7d",
    "count_tx_30d",
    "sum_amount_30d",
    "distinct_merchants_30d",
    "distinct_merchant_countries_30d",
    "num_fraud_confirmed_30d",
]


def keep_valid_history(events: DataFrame) -> DataFrame:
    """Nulls the `HISTORY_COLUMNS` of the invalid transactions.

    `events` holds one row per transaction with `customer_id`, `transaction_at`,
    `is_valid` and the `HISTORY_COLUMNS`; the result keeps every row, without
    `is_valid`.
    """
    return events.select(
        "customer_id",
        "transaction_at",
        *[
            F.when(F.col("is_valid"), F.col(column)).alias(column)
            for column in HISTORY_COLUMNS
        ],
    )


def trailing_window(length_ms: int) -> WindowSpec:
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


def compute_aggregations(events: DataFrame) -> DataFrame:
    """Computes the rolling window features of every transaction in one pass.

    `events` holds one row per transaction with its customer, `transaction_at`,
    the transaction fields, `is_fraud` and `label_available_at`; the result
    holds one row per customer and transaction instant with the behavioral
    features.
    """
    window_1h = trailing_window(WINDOW_1H_MS)
    window_24h = trailing_window(WINDOW_24H_MS)
    window_7d = trailing_window(WINDOW_7D_MS)
    window_30d = trailing_window(WINDOW_30D_MS)

    # Counts are 0 over an empty window and sums are made 0, which is their value
    # without history (`NON_NULL_AGGREGATIONS`). Averages, maxima and minima stay
    # null, because they are undefined without history.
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
