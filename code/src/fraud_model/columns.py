"""Names of the columns that the model and its evaluation read and write."""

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

# Index of the fraud class in the probability vector of a binary classifier.
FRAUD_CLASS = 1

# Groupings of the age and the income of the customer, two sensitive attributes
# that the model reads (`age` and `income_bracket`), so that its decisions can be
# compared across their groups.
FAIRNESS_ATTRIBUTES = ["age_group", "income_group"]
