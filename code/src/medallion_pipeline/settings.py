"""Names and business parameters that do not change between environments.

Catalog, schema and paths change per environment, so they come from the bundle
variables (`databricks.yml`) through the pipeline `configuration`. Everything
here is the same in every environment and is defined once for all the layers.
"""

###############################################################################
# Published tables
###############################################################################

BRONZE_CUSTOMERS_TABLE = "bronze_customers"
BRONZE_TRANSACTIONS_TABLE = "bronze_transactions"
BRONZE_LABELS_TABLE = "bronze_labels"

SILVER_CUSTOMERS_HISTORY_TABLE = "silver_customers_history"
SILVER_TRANSACTIONS_TABLE = "silver_transactions"
SILVER_LABELS_TABLE = "silver_labels"
SILVER_FRAUD_EVENTS_TABLE = "silver_fraud_events"
SILVER_QUARANTINE_CUSTOMERS_TABLE = "silver_quarantine_customers"
SILVER_QUARANTINE_TRANSACTIONS_TABLE = "silver_quarantine_transactions"
SILVER_QUARANTINE_LABELS_TABLE = "silver_quarantine_labels"

GOLD_CUSTOMER_PROFILE_TABLE = "gold_customer_profile"
GOLD_CUSTOMER_AGGREGATIONS_TABLE = "gold_customer_aggregations"
GOLD_TRANSACTION_SPINE_TRAINING_TABLE = "gold_transaction_spine_training"
GOLD_TRANSACTION_SPINE_INFERENCE_TABLE = "gold_transaction_spine_inference"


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

# Lower bounds of the customer age groups of the profile features, in years.
ADULT_MIN_AGE = 30
SENIOR_MIN_AGE = 55

# Income brackets of the data contract in each income group of the profile
# features.
INCOME_BRACKETS_BY_GROUP = {
    "low": ["<25k", "25k-50k"],
    "medium": ["50k-75k", "75k-100k"],
    "high": ["100k-150k", ">150k"],
}

# Lengths of the rolling windows of the behavioral features, in milliseconds,
# because the windows order each customer's transactions by `unix_millis`.
WINDOW_1H_MS = 60 * 60 * 1000
WINDOW_24H_MS = 24 * WINDOW_1H_MS
WINDOW_7D_MS = 7 * WINDOW_24H_MS
WINDOW_30D_MS = 30 * WINDOW_24H_MS
