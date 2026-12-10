"""Data quality rules for the card transactions."""

TRANSACTION_RULES = {
    # Identity and time
    "valid_transaction_id": "transaction_id IS NOT NULL",
    "valid_customer_id": "customer_id IS NOT NULL",
    "valid_merchant_id": "merchant_id IS NOT NULL",
    "valid_transaction_at": "transaction_at IS NOT NULL",
    # Amount
    "valid_amount": "amount IS NOT NULL AND amount > 0 AND amount < 1000000",
    "valid_currency": "currency IS NOT NULL AND currency RLIKE '^[A-Z]{3}$'",
    # Merchant and context
    "valid_mcc_code": "mcc_code IS NOT NULL AND mcc_code RLIKE '^[0-9]{4}$'",
    "valid_mcc_category": (
        "mcc_category IS NULL OR mcc_category IN"
        " ('grocery', 'restaurant', 'fuel', 'travel', 'ecommerce', 'electronics',"
        " 'healthcare', 'entertainment', 'utilities', 'atm_withdrawal',"
        " 'money_transfer')"
    ),
    "valid_merchant_country": (
        "merchant_country IS NULL OR merchant_country RLIKE '^[A-Z]{2}$'"
    ),
    "consistent_cross_border": (
        "cross_border IS NULL OR NOT cross_border OR merchant_country IS NOT NULL"
    ),
    "valid_payment_method": (
        "payment_method IS NULL OR payment_method IN"
        " ('chip', 'contactless', 'online', 'swipe', 'atm', 'manual_entry')"
    ),
    "valid_device_type": (
        "device_type IS NULL OR device_type IN"
        " ('mobile', 'desktop', 'pos_terminal', 'atm', 'unknown')"
    ),
    "valid_three_ds_result": (
        "three_ds_result IS NULL OR three_ds_result IN"
        " ('success', 'failed', 'not_attempted', 'bypass')"
    ),
}
