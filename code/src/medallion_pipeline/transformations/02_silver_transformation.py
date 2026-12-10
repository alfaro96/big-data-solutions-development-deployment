"""
The purpose of this script is to build the second layer of our medallion
architecture. It takes the raw information from the bronze layer, cleans it
using declarative data quality rules (expectations), manages customer history
tracking via AUTO CDC, and merges the streams using watermarks to create an
enriched, unified dataset ready for machine learning point-in-time correctness.
"""


###############################################################################
# Imports
###############################################################################

import pyspark.pipelines as dp

# Functions for data manipulation and constraints
from pyspark.sql import DataFrame
from pyspark.sql.functions import col, expr, struct

# Centralized data quality rules repository
from rules import build_quarantine_expr, build_schema_rules, get_rules

# Column types that silver guarantees for each bronze table
from schemas import CUSTOMER_SCHEMA, LABEL_SCHEMA, TRANSACTION_SCHEMA


###############################################################################
# Delivery and business parameters
###############################################################################

# Values of the landing zone data contract (`code/docs/data-contract.md`). The
# watermarks add one day of margin to the maximum delivery lateness, so a
# delivery that is late but within the contract is never dropped as late data.
LABEL_MAX_DELAY = "60 days"
TRANSACTIONS_WATERMARK_DELAY = "2 days"
LABELS_WATERMARK_DELAY = "2 days"

# A retry arrives at most one day after the original delivery; with one day of
# margin, repeated records are dropped within this window of ingestion time.
REDELIVERY_DEDUP_WINDOW = "2 days"


###############################################################################
# Deduplication and typing helpers
###############################################################################

# Ingestion metadata that bronze adds to every row.
audit_columns = ["_rescued_data", "ingestion_timestamp", "source_file"]


def drop_redeliveries(df: DataFrame, keys: list[str]) -> DataFrame:
    """
    Drops the repeated deliveries of a record, keeping the first one.

    The source delivers at least once, so a retry repeats a record with the
    same key. Ingestion time bounds the deduplication state, because a retry
    arrives within `REDELIVERY_DEDUP_WINDOW` of the original delivery.
    """
    return df.withWatermark(
        "ingestion_timestamp", REDELIVERY_DEDUP_WINDOW
    ).dropDuplicatesWithinWatermark(keys)


def cast_to_schema(df: DataFrame, schema: dict[str, str]) -> DataFrame:
    """
    Casts the string columns of a bronze table to the types of `schema`.

    `try_cast` returns NULL for a value that does not match its type instead
    of failing the whole update. The original strings are kept in the `_raw`
    struct, so the type rules can tell a cast failure from a missing value and
    the quarantine table shows what actually arrived.
    """
    typed_columns = [
        expr(f"try_cast(`{column}` AS {data_type})").alias(column)
        for column, data_type in schema.items()
    ]
    raw_columns = struct(*[col(f"`{column}`") for column in schema]).alias("_raw")

    return df.select(*typed_columns, raw_columns, *audit_columns)


###############################################################################
# Customer dimension (typing, quarantine and AUTO CDC)
###############################################################################

cust_quarantine_table_name = "silver_quarantine_customers"
cust_quarantine_comment = """
This managed table acts as the dead letter queue (DLQ) for customer
profiles within the silver layer. It captures all records from
`bronze_customers` that failed to pass the established business and data
quality rules (expectations), with the original strings in `_raw`.
"""

cust_bronze_source = "bronze_customers"
cust_eval_table_name = "silver_evaluated_customers"
cust_valid_view_name = "silver_valid_customers"
cust_quarantine_flow_name = "flow_quarantine_customers"

cust_rules_dict = build_schema_rules(CUSTOMER_SCHEMA) | get_rules("customers")
cust_quarantine_expr = build_quarantine_expr(cust_rules_dict)

dp.create_streaming_table(
    name=cust_quarantine_table_name, comment=cust_quarantine_comment
)


# Private table: it evaluates every expectation once and tags each row, so the
# quarantine table and the valid records come from the same evaluation. It is
# stored for the lifetime of the pipeline but not published to Unity Catalog.
@dp.table(name=cust_eval_table_name, private=True)
@dp.expect_all(cust_rules_dict)
def eval_customers():
    """
    Drops repeated deliveries, casts the raw customer records to their declared
    types and evaluates the type and data quality rules.

    Adds a boolean flag (`is_quarantined`) to identify the records that fail
    a rule.
    """
    df_raw = drop_redeliveries(
        spark.readStream.table(cust_bronze_source),
        ["customer_id", "customer_updated_at"],
    )
    df_typed = cast_to_schema(df_raw, CUSTOMER_SCHEMA)
    df_evaluated = df_typed.withColumn("is_quarantined", expr(cust_quarantine_expr))

    return df_evaluated


@dp.append_flow(target=cust_quarantine_table_name, name=cust_quarantine_flow_name)
def quarantine_customers():
    """
    Appends the invalid customer records (`is_quarantined = true`) to the DLQ
    table.
    """
    df_evaluated = spark.readStream.table(cust_eval_table_name)
    df_invalid = df_evaluated.filter("is_quarantined = true").drop("is_quarantined")

    return df_invalid


@dp.temporary_view(name=cust_valid_view_name)
def valid_customers():
    """
    Provides the valid customer records (`is_quarantined = false`), the source
    of the AUTO CDC flow below.

    The original strings and `_rescued_data` stay only in the quarantine table.
    """
    df_evaluated = spark.readStream.table(cust_eval_table_name)
    df_valid = df_evaluated.filter("is_quarantined = false").drop(
        "is_quarantined", "_raw", "_rescued_data"
    )

    return df_valid


customers_history_table_name = "silver_customers_history"
customers_history_comment = """
This managed table belongs to the silver layer and acts as the historical
dimension for customer profiles. It is continuously maintained by a declarative
streaming pipeline using AUTO CDC to implement a slowly changing dimension
(SCD Type 2) strategy. It automatically tracks profile updates over time by
managing `__START_AT` and `__END_AT` validity intervals, providing a clean,
point-in-time accurate foundation required for exact feature enrichment in
downstream machine learning models.
"""

cdc_source = cust_valid_view_name  # Source view containing the valid incoming updates
cdc_keys = ["customer_id"]  # List of columns that form the primary key
cdc_sequence_by = col(
    "customer_updated_at"
)  # Expression defining the logical time of the event
cdc_except_columns = [
    "ingestion_timestamp",
    "source_file",
]  # List of columns to exclude
cdc_scd_type = "2"  # Keeps the full history

dp.create_streaming_table(
    name=customers_history_table_name, comment=customers_history_comment
)


# This declares the AUTO CDC flow. It automatically merges the valid
# incoming updates into the target history table based on the primary key.
# It uses customer_updated_at to handle out-of-order data properly and
# automatically generates and maintains the SCD Type 2 validity intervals.
dp.create_auto_cdc_flow(
    target=customers_history_table_name,
    source=cdc_source,
    keys=cdc_keys,
    sequence_by=cdc_sequence_by,
    except_column_list=cdc_except_columns,
    stored_as_scd_type=cdc_scd_type,
)


###############################################################################
# Events: transactions (typing, quarantine and clean table)
###############################################################################

tx_quarantine_table_name = "silver_quarantine_transactions"
tx_quarantine_comment = """
This managed table acts as the dead letter queue (DLQ) for credit
card transactions within the silver layer. It captures all events
from `bronze_transactions` that failed to pass the established business
and data quality rules (expectations), with the original strings in `_raw`.
It preserves the invalid records for auditing and troubleshooting without
halting the main pipeline.
"""

tx_table_name = "silver_transactions"
tx_comment = """
Silver layer. Every credit card transaction, typed as declared in `schemas.py`,
with `is_valid` telling whether it passed the data quality rules. Inference
scores every transaction, so none is left out here; training only uses the
valid ones, through `silver_fraud_events`.
"""

tx_bronze_source = "bronze_transactions"
tx_eval_table_name = "silver_evaluated_transactions"
tx_quarantine_flow_name = "flow_quarantine_transactions"

tx_rule_dict = build_schema_rules(TRANSACTION_SCHEMA) | get_rules("transactions")
tx_quarantine_expr = build_quarantine_expr(tx_rule_dict)

dp.create_streaming_table(name=tx_quarantine_table_name, comment=tx_quarantine_comment)


@dp.table(name=tx_eval_table_name, private=True)
@dp.expect_all(tx_rule_dict)
def eval_transactions():
    """
    Drops repeated deliveries, casts the raw transactions to their declared
    types and evaluates the type and data quality rules.

    Adds a boolean flag (`is_quarantined`) to identify the records that fail
    a rule.
    """
    df_raw = drop_redeliveries(
        spark.readStream.table(tx_bronze_source), ["transaction_id"]
    )
    df_typed = cast_to_schema(df_raw, TRANSACTION_SCHEMA)
    df_evaluated = df_typed.withColumn("is_quarantined", expr(tx_quarantine_expr))

    return df_evaluated


@dp.append_flow(target=tx_quarantine_table_name, name=tx_quarantine_flow_name)
def quarantine_transactions():
    """
    Appends the invalid transactions (`is_quarantined = true`) to the DLQ table.
    """
    df_evaluated = spark.readStream.table(tx_eval_table_name)
    df_invalid = df_evaluated.filter("is_quarantined = true").drop("is_quarantined")

    return df_invalid


@dp.table(name=tx_table_name, comment=tx_comment)
def silver_transactions():
    """
    Publishes every transaction, typed, with `is_valid` telling whether it
    passed the quality rules.

    A customer's transaction is always scored, even when it fails a rule, so
    invalid transactions are kept here as well as in the quarantine table. The
    original strings and `_rescued_data` stay only in the quarantine table; the
    ingestion metadata is kept for lineage.
    """
    df_evaluated = spark.readStream.table(tx_eval_table_name)
    df_flagged = df_evaluated.withColumn("is_valid", ~col("is_quarantined")).drop(
        "is_quarantined", "_raw", "_rescued_data"
    )

    return df_flagged


###############################################################################
# Events: labels (typing, quarantine and clean table)
###############################################################################

lbl_quarantine_table_name = "silver_quarantine_labels"
lbl_quarantine_comment = """
This managed table acts as the dead letter queue (DLQ) for delayed
fraud feedback within the silver layer. It captures all events from
`bronze_labels` that failed to pass the established business and data quality
rules (expectations), with the original strings in `_raw`. It preserves the
invalid records for auditing and troubleshooting without halting the main
pipeline or corrupting the stream-stream join downstream.
"""

lbl_table_name = "silver_labels"
lbl_comment = """
Silver layer. Valid fraud labels, typed as declared in `schemas.py` and
checked against the data quality rules. Source of the training join
(`silver_fraud_events`) and of the inference tables in gold.
"""

lbl_bronze_source = "bronze_labels"
lbl_eval_table_name = "silver_evaluated_labels"
lbl_quarantine_flow_name = "flow_quarantine_labels"

lbl_rules_dict = build_schema_rules(LABEL_SCHEMA) | get_rules("labels")
lbl_quarantine_expr = build_quarantine_expr(lbl_rules_dict)

dp.create_streaming_table(
    name=lbl_quarantine_table_name, comment=lbl_quarantine_comment
)


@dp.table(name=lbl_eval_table_name, private=True)
@dp.expect_all(lbl_rules_dict)
def eval_labels():
    """
    Drops repeated deliveries, casts the raw fraud labels to their declared
    types and evaluates the type and data quality rules.

    Adds a boolean flag (`is_quarantined`) to identify the records that fail
    a rule.
    """
    df_raw = drop_redeliveries(
        spark.readStream.table(lbl_bronze_source), ["transaction_id"]
    )
    df_typed = cast_to_schema(df_raw, LABEL_SCHEMA)
    df_evaluated = df_typed.withColumn("is_quarantined", expr(lbl_quarantine_expr))

    return df_evaluated


@dp.append_flow(target=lbl_quarantine_table_name, name=lbl_quarantine_flow_name)
def quarantine_labels():
    """
    Appends the invalid fraud labels (`is_quarantined = true`) to the DLQ table.
    """
    df_evaluated = spark.readStream.table(lbl_eval_table_name)
    df_invalid = df_evaluated.filter("is_quarantined = true").drop("is_quarantined")

    return df_invalid


@dp.table(name=lbl_table_name, comment=lbl_comment)
def silver_labels():
    """
    Publishes the valid fraud labels (`is_quarantined = false`), typed.

    The routing flag, the original strings and `_rescued_data` (always null
    here, as a rule requires) are dropped; the ingestion metadata is kept
    for lineage.
    """
    df_evaluated = spark.readStream.table(lbl_eval_table_name)
    df_valid = df_evaluated.filter("is_quarantined = false").drop(
        "is_quarantined", "_raw", "_rescued_data"
    )

    return df_valid


###############################################################################
# Enriched events: stream-stream join
###############################################################################

silver_fraud_events_table_name = "silver_fraud_events"
silver_fraud_events_comment = f"""
Silver layer. Valid credit card transactions joined with their fraud labels.
A transaction is written when its label arrives or, with a null `is_fraud`, once
its {LABEL_MAX_DELAY} label window has passed without one. Source of the gold
training tables.
"""


@dp.table(name=silver_fraud_events_table_name, comment=silver_fraud_events_comment)
def silver_fraud_events():
    """
    Joins the valid transactions with their fraud labels in a stream-stream left
    outer join.

    A transaction is written when its label arrives or, with a null label, once
    the watermarks show that no label can match it any more: the label window
    (`LABEL_MAX_DELAY`) has expired and no delivery within the contract can
    still bring it. Training only learns from transactions that passed the
    quality rules.
    """
    df_tx = (
        spark.readStream.table(tx_table_name)
        .filter("is_valid")
        .drop("is_valid", "ingestion_timestamp", "source_file")
        .withWatermark("transaction_at", TRANSACTIONS_WATERMARK_DELAY)
    )
    df_lbl = (
        spark.readStream.table(lbl_table_name)
        .select("transaction_id", "is_fraud", "label_available_at")
        .withWatermark("label_available_at", LABELS_WATERMARK_DELAY)
    )

    # The time range bounds the join state: a label only matches a transaction
    # that happened before it and at most `LABEL_MAX_DELAY` earlier.
    join_on = [
        col("tx.transaction_id") == col("lbl.transaction_id"),
        col("lbl.label_available_at") > col("tx.transaction_at"),
        col("lbl.label_available_at")
        <= col("tx.transaction_at") + expr(f"INTERVAL {LABEL_MAX_DELAY}"),
    ]

    df_joined = df_tx.alias("tx").join(df_lbl.alias("lbl"), on=join_on, how="leftOuter")

    return df_joined.select(
        col("tx.*"), col("lbl.is_fraud"), col("lbl.label_available_at")
    )
