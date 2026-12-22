"""Names and business parameters that do not change between environments.

Catalog, schema and paths change per environment, so they come from the bundle
variables (`databricks.yml`) through the pipeline `configuration` and the job
parameters. Everything here is the same in every environment and is defined
once for the pipeline layers and the model notebooks.
"""

from datetime import timedelta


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

# Values of the landing zone data contract (`code/docs/data-contract.md`), in
# days.
LABEL_MAX_DELAY_DAYS = 60
TRANSACTIONS_MAX_LATENESS_DAYS = 1
LABELS_MAX_LATENESS_DAYS = 1
REDELIVERY_MAX_DELAY_DAYS = 1

# One day of margin over each maximum delay of the contract, so a record that is
# late but within the contract is never dropped as late data.
DELIVERY_MARGIN_DAYS = 1

# Spark intervals built from the contract values.
LABEL_MAX_DELAY = f"{LABEL_MAX_DELAY_DAYS} days"
TRANSACTIONS_WATERMARK_DELAY = (
    f"{TRANSACTIONS_MAX_LATENESS_DAYS + DELIVERY_MARGIN_DAYS} days"
)
LABELS_WATERMARK_DELAY = f"{LABELS_MAX_LATENESS_DAYS + DELIVERY_MARGIN_DAYS} days"

# Repeated records are dropped within this window of ingestion time.
REDELIVERY_DEDUP_WINDOW = f"{REDELIVERY_MAX_DELAY_DAYS + DELIVERY_MARGIN_DAYS} days"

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


###############################################################################
# Model training
###############################################################################

GOLD_TRANSACTION_TRAINING_SET_TABLE = "gold_transaction_training_set"
EXPERIMENT_NAME = "fraud_classifier"
# Name of the volume that resources/ml_artifacts.volume.yml declares; the bundle
# does not prefix volume names in any target, so it is the same everywhere.
ML_ARTIFACTS_VOLUME = "ml_artifacts"

# Time after a transaction when its label is final: the label window plus the
# delivery lateness of the label. Before that, a legitimate transaction is still
# unlabeled while a fraud may already be labeled, so newer transactions would
# inflate the fraud rate of the data.
LABEL_MATURITY = timedelta(days=LABEL_MAX_DELAY_DAYS + LABELS_MAX_LATENESS_DAYS)

# Months of the validation and test windows, which end at the label maturity
# cutoff; training takes every earlier transaction. With the two years of
# history of the initial load, about 22 months have final labels, so the split
# is roughly 70% training, 15% validation and 15% test. Test is the most recent
# window, the closest to the data the model will score.
VALIDATION_WINDOW_MONTHS = 3
TEST_WINDOW_MONTHS = 3


###############################################################################
# Model promotion
###############################################################################

# Aliases of the registered model: the candidate is the best configuration of
# the latest grid search, refit on training and validation, and the champion is
# the model that batch inference loads.
CANDIDATE_ALIAS = "candidate"
CHAMPION_ALIAS = "champion"

# Predictions of the champion on the test window, the reference against which
# monitoring compares the predictions of the scored transactions.
GOLD_FRAUD_PREDICTIONS_REFERENCE_TABLE = "gold_fraud_predictions_reference"

# Minimum test AUC-PR of every new champion, the first one included. It stops a
# broken model (wrong data or features), not a slightly worse one, which the
# comparison with the champion handles: a random model scores the fraud rate.
MIN_TEST_AUC_PR = 0.80

# AUC-PR that the candidate must gain over the champion. Zero promotes any strict
# improvement; a positive margin would need an estimate of how much the test
# AUC-PR varies between samples.
MIN_AUC_PR_IMPROVEMENT = 0.0

# Minimum confirmed frauds in the test data that the champion was not trained on.
# With fewer, the AUC-PR of the two models is too noisy to compare them, so only
# `MIN_TEST_AUC_PR` decides.
MIN_COMPARISON_FRAUDS = 1_000


###############################################################################
# Batch inference
###############################################################################

# Predictions of the champion for the new valid transactions, with the schema of
# the reference table so that monitoring compares the two, and the label of each
# transaction once it arrives.
GOLD_FRAUD_PREDICTIONS_INFERENCE_TABLE = "gold_fraud_predictions_inference"


###############################################################################
# Monitoring
###############################################################################

# Months of predictions with final labels that monitoring evaluates, the most
# recent ones: those that end at the label maturity cutoff of the data.
MONITORING_WINDOW_MONTHS = 1

# Minimum confirmed frauds in that window. With fewer, its AUC-PR is mostly
# noise, so the champion is not judged on it.
MIN_MONITORING_FRAUDS = 500

# Months that the label horizon must have moved since the newest model version
# was trained before a degraded champion triggers a retraining, so that every
# retraining learns from new final labels.
MIN_RETRAINING_INTERVAL_MONTHS = 1

# Longest wait for a refresh of the monitoring profile, and how often its state
# is checked meanwhile.
PROFILE_REFRESH_TIMEOUT = timedelta(minutes=30)
PROFILE_REFRESH_POLL_INTERVAL = timedelta(seconds=30)


###############################################################################
# Real-time serving
###############################################################################

# Largest difference between the probabilities of the Spark model and of its
# real-time version. It only leaves room for the rounding of the floating-point
# operations, which the two do in a different order.
REALTIME_PARITY_TOLERANCE = 1e-9

# Transactions that both models score to compare them, and how many of those are
# also turned into edge cases. They are collected in the memory of the notebook.
PARITY_TRANSACTIONS = 50_000
EDGE_CASE_TRANSACTIONS = 1_000

# Longest wait for the endpoint to finish a change, how often its state is checked
# while another change is in progress, and longest wait for one answer, which has
# to include the start of an endpoint scaled to zero.
ENDPOINT_UPDATE_TIMEOUT = timedelta(minutes=45)
ENDPOINT_POLL_INTERVAL = timedelta(seconds=30)
ENDPOINT_QUERY_TIMEOUT = timedelta(minutes=5)
