"""Names of the columns that the model reads and writes."""

LABEL_COLUMN = "is_fraud"
TIMESTAMP_COLUMN = "transaction_at"
CLASS_WEIGHT_COLUMN = "class_weight"

# Feature vector after each of the last preprocessing stages.
ASSEMBLED_FEATURES_COLUMN = "features"
SELECTED_FEATURES_COLUMN = "features_selected"
FEATURES_COLUMN = "features_scaled"

RAW_PREDICTION_COLUMN = "rawPrediction"
PROBABILITY_COLUMN = "probability"
PREDICTION_COLUMN = "prediction"
FRAUD_PROBABILITY_COLUMN = "fraud_probability"
