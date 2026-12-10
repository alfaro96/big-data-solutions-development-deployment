"""Data quality rules for the fraud labels."""

LABEL_RULES = {
    "valid_transaction_id": "transaction_id IS NOT NULL",
    "valid_is_fraud": "is_fraud IS NOT NULL",
    "valid_label_available_at": "label_available_at IS NOT NULL",
}
