"""Silver layer: types and validates the bronze data and prepares it for gold.

Every row is cast to the types of `schemas.py` and checked against the data
quality rules; rows that fail a rule go to a quarantine table instead of stopping
the pipeline. Silver also keeps the customer history and joins the transactions
with their fraud labels for training.
"""


###############################################################################
# Imports
###############################################################################

import pyspark.pipelines as dp
from pyspark.sql import DataFrame
from pyspark.sql.functions import col, expr, struct

from quality_rules import build_quarantine_expr, build_schema_rules, get_rules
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
AUDIT_COLUMNS = ["_rescued_data", "ingestion_timestamp", "source_file"]

# What arrived, kept only in the quarantine tables: the published tables drop it
# and keep the ingestion time and source file for lineage.
RAW_COLUMNS = ["_raw", "_rescued_data"]


def drop_redeliveries(df: DataFrame, keys: list[str]) -> DataFrame:
    """Drops the repeated deliveries of a record, keeping the first one.

    The source delivers at least once, so a retry repeats a record with the
    same key. Ingestion time bounds the deduplication state, because a retry
    arrives within `REDELIVERY_DEDUP_WINDOW` of the original delivery.
    """
    return df.withWatermark(
        "ingestion_timestamp", REDELIVERY_DEDUP_WINDOW
    ).dropDuplicatesWithinWatermark(keys)


def cast_to_schema(df: DataFrame, schema: dict[str, str]) -> DataFrame:
    """Casts the string columns of a bronze table to the types of `schema`.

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

    return df.select(*typed_columns, raw_columns, *AUDIT_COLUMNS)


###############################################################################
# Customers: quarantine and history (AUTO CDC)
###############################################################################

BRONZE_CUSTOMERS_TABLE = "bronze_customers"
EVALUATED_CUSTOMERS_TABLE = "silver_evaluated_customers"
VALID_CUSTOMERS_VIEW = "silver_valid_customers"
QUARANTINE_CUSTOMERS_TABLE = "silver_quarantine_customers"
QUARANTINE_CUSTOMERS_FLOW = "flow_quarantine_customers"
CUSTOMERS_HISTORY_TABLE = "silver_customers_history"

QUARANTINE_CUSTOMERS_COMMENT = (
    "Silver layer. Customer records from `bronze_customers` that fail a data "
    "quality rule, with the original strings in `_raw`, kept for auditing."
)
CUSTOMERS_HISTORY_COMMENT = (
    "Silver layer. History of the valid customer profiles as a slowly changing "
    "dimension of type 2: each version is valid from `__START_AT` to `__END_AT`, "
    "so the features can be read as they were at any point in time."
)

CUSTOMER_RULES = build_schema_rules(CUSTOMER_SCHEMA) | get_rules("customers")
CUSTOMER_QUARANTINE_EXPR = build_quarantine_expr(CUSTOMER_RULES)

dp.create_streaming_table(
    name=QUARANTINE_CUSTOMERS_TABLE, comment=QUARANTINE_CUSTOMERS_COMMENT
)


# Private table: it evaluates every expectation once and tags each row, so the
# quarantine table and the valid records come from the same evaluation. It is
# stored for the lifetime of the pipeline but not published to Unity Catalog.
@dp.table(name=EVALUATED_CUSTOMERS_TABLE, private=True)
@dp.expect_all(CUSTOMER_RULES)
def silver_evaluated_customers() -> DataFrame:
    """Types the new customer records and flags those that fail a rule."""
    df_raw = drop_redeliveries(
        spark.readStream.table(BRONZE_CUSTOMERS_TABLE),
        ["customer_id", "customer_updated_at"],
    )
    df_typed = cast_to_schema(df_raw, CUSTOMER_SCHEMA)

    return df_typed.withColumn("is_quarantined", expr(CUSTOMER_QUARANTINE_EXPR))


@dp.append_flow(target=QUARANTINE_CUSTOMERS_TABLE, name=QUARANTINE_CUSTOMERS_FLOW)
def quarantine_customers() -> DataFrame:
    """Appends the customer records that fail a rule to the quarantine table."""
    df_evaluated = spark.readStream.table(EVALUATED_CUSTOMERS_TABLE)

    return df_evaluated.filter("is_quarantined").drop("is_quarantined")


@dp.temporary_view(name=VALID_CUSTOMERS_VIEW)
def silver_valid_customers() -> DataFrame:
    """Streams the customer records that pass every rule, the AUTO CDC source."""
    df_evaluated = spark.readStream.table(EVALUATED_CUSTOMERS_TABLE)

    return df_evaluated.filter("NOT is_quarantined").drop(
        "is_quarantined", *RAW_COLUMNS
    )


dp.create_streaming_table(
    name=CUSTOMERS_HISTORY_TABLE, comment=CUSTOMERS_HISTORY_COMMENT
)

# AUTO CDC orders the versions by `customer_updated_at`, so a version that
# arrives late still lands in its place in the history. The ingestion metadata
# changes on every delivery; excluding it keeps it from creating new versions.
dp.create_auto_cdc_flow(
    target=CUSTOMERS_HISTORY_TABLE,
    source=VALID_CUSTOMERS_VIEW,
    keys=["customer_id"],
    sequence_by=col("customer_updated_at"),
    except_column_list=["ingestion_timestamp", "source_file"],
    stored_as_scd_type="2",
)


###############################################################################
# Transactions: quarantine and typed table
###############################################################################

BRONZE_TRANSACTIONS_TABLE = "bronze_transactions"
EVALUATED_TRANSACTIONS_TABLE = "silver_evaluated_transactions"
QUARANTINE_TRANSACTIONS_TABLE = "silver_quarantine_transactions"
QUARANTINE_TRANSACTIONS_FLOW = "flow_quarantine_transactions"
TRANSACTIONS_TABLE = "silver_transactions"

QUARANTINE_TRANSACTIONS_COMMENT = (
    "Silver layer. Transactions from `bronze_transactions` that fail a data "
    "quality rule, with the original strings in `_raw`, kept for auditing."
)
TRANSACTIONS_COMMENT = (
    "Silver layer. Every credit card transaction, typed as declared in "
    "`schemas.py`, with `is_valid` telling whether it passed the data quality "
    "rules. Inference scores every transaction, so none is left out here; "
    "training only uses the valid ones, through `silver_fraud_events`."
)

TRANSACTION_RULES = build_schema_rules(TRANSACTION_SCHEMA) | get_rules("transactions")
TRANSACTION_QUARANTINE_EXPR = build_quarantine_expr(TRANSACTION_RULES)

dp.create_streaming_table(
    name=QUARANTINE_TRANSACTIONS_TABLE, comment=QUARANTINE_TRANSACTIONS_COMMENT
)


@dp.table(name=EVALUATED_TRANSACTIONS_TABLE, private=True)
@dp.expect_all(TRANSACTION_RULES)
def silver_evaluated_transactions() -> DataFrame:
    """Types the new transactions and flags those that fail a rule."""
    df_raw = drop_redeliveries(
        spark.readStream.table(BRONZE_TRANSACTIONS_TABLE), ["transaction_id"]
    )
    df_typed = cast_to_schema(df_raw, TRANSACTION_SCHEMA)

    return df_typed.withColumn("is_quarantined", expr(TRANSACTION_QUARANTINE_EXPR))


@dp.append_flow(target=QUARANTINE_TRANSACTIONS_TABLE, name=QUARANTINE_TRANSACTIONS_FLOW)
def quarantine_transactions() -> DataFrame:
    """Appends the transactions that fail a rule to the quarantine table."""
    df_evaluated = spark.readStream.table(EVALUATED_TRANSACTIONS_TABLE)

    return df_evaluated.filter("is_quarantined").drop("is_quarantined")


@dp.table(name=TRANSACTIONS_TABLE, comment=TRANSACTIONS_COMMENT)
def silver_transactions() -> DataFrame:
    """Streams every typed transaction, with `is_valid` set by the rules.

    Every transaction is scored, even when it fails a rule, so the invalid ones
    are kept here as well as in the quarantine table.
    """
    df_evaluated = spark.readStream.table(EVALUATED_TRANSACTIONS_TABLE)

    return df_evaluated.withColumn("is_valid", ~col("is_quarantined")).drop(
        "is_quarantined", *RAW_COLUMNS
    )


###############################################################################
# Labels: quarantine and typed table
###############################################################################

BRONZE_LABELS_TABLE = "bronze_labels"
EVALUATED_LABELS_TABLE = "silver_evaluated_labels"
QUARANTINE_LABELS_TABLE = "silver_quarantine_labels"
QUARANTINE_LABELS_FLOW = "flow_quarantine_labels"
LABELS_TABLE = "silver_labels"

QUARANTINE_LABELS_COMMENT = (
    "Silver layer. Fraud labels from `bronze_labels` that fail a data quality "
    "rule, with the original strings in `_raw`, kept for auditing."
)
LABELS_COMMENT = (
    "Silver layer. Valid fraud labels, typed as declared in `schemas.py`. Source "
    "of the training join (`silver_fraud_events`) and of the gold inference "
    "tables."
)

LABEL_RULES = build_schema_rules(LABEL_SCHEMA) | get_rules("labels")
LABEL_QUARANTINE_EXPR = build_quarantine_expr(LABEL_RULES)

dp.create_streaming_table(
    name=QUARANTINE_LABELS_TABLE, comment=QUARANTINE_LABELS_COMMENT
)


@dp.table(name=EVALUATED_LABELS_TABLE, private=True)
@dp.expect_all(LABEL_RULES)
def silver_evaluated_labels() -> DataFrame:
    """Types the new fraud labels and flags those that fail a rule."""
    df_raw = drop_redeliveries(
        spark.readStream.table(BRONZE_LABELS_TABLE), ["transaction_id"]
    )
    df_typed = cast_to_schema(df_raw, LABEL_SCHEMA)

    return df_typed.withColumn("is_quarantined", expr(LABEL_QUARANTINE_EXPR))


@dp.append_flow(target=QUARANTINE_LABELS_TABLE, name=QUARANTINE_LABELS_FLOW)
def quarantine_labels() -> DataFrame:
    """Appends the fraud labels that fail a rule to the quarantine table."""
    df_evaluated = spark.readStream.table(EVALUATED_LABELS_TABLE)

    return df_evaluated.filter("is_quarantined").drop("is_quarantined")


@dp.table(name=LABELS_TABLE, comment=LABELS_COMMENT)
def silver_labels() -> DataFrame:
    """Streams the typed fraud labels that pass every rule."""
    df_evaluated = spark.readStream.table(EVALUATED_LABELS_TABLE)

    return df_evaluated.filter("NOT is_quarantined").drop(
        "is_quarantined", *RAW_COLUMNS
    )


###############################################################################
# Fraud events: stream-stream join for training
###############################################################################

FRAUD_EVENTS_TABLE = "silver_fraud_events"

FRAUD_EVENTS_COMMENT = (
    "Silver layer. Valid credit card transactions joined with their fraud labels. "
    "A transaction is written when its label arrives or, with a null `is_fraud`, "
    f"once its {LABEL_MAX_DELAY} label window has passed without one. Source of "
    "the gold training tables."
)


@dp.table(name=FRAUD_EVENTS_TABLE, comment=FRAUD_EVENTS_COMMENT)
def silver_fraud_events() -> DataFrame:
    """Joins the valid transactions with their fraud labels.

    The stream-stream left outer join writes a transaction when its label
    arrives or, with a null label, once the watermarks show that no label can
    match it any more: the label window (`LABEL_MAX_DELAY`) has expired and no
    delivery within the contract can still bring it. Training only learns from
    transactions that passed the quality rules.
    """
    df_transactions = (
        spark.readStream.table(TRANSACTIONS_TABLE)
        .filter("is_valid")
        .drop("is_valid", "ingestion_timestamp", "source_file")
        .withWatermark("transaction_at", TRANSACTIONS_WATERMARK_DELAY)
    )
    df_labels = (
        spark.readStream.table(LABELS_TABLE)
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

    df_joined = df_transactions.alias("tx").join(
        df_labels.alias("lbl"), on=join_on, how="leftOuter"
    )

    return df_joined.select(
        col("tx.*"), col("lbl.is_fraud"), col("lbl.label_available_at")
    )
