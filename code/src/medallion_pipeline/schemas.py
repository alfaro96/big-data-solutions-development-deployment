"""
Column types that the silver layer guarantees for each bronze table.

Bronze stores every field of the source files as a string. Silver casts each
column to the type declared here, so the layers that read silver always get
the same types, whatever the source sends.

Types use Spark SQL names, as `try_cast` expects them.
"""

CUSTOMER_SCHEMA = {
    "customer_id": "STRING",
    "customer_updated_at": "TIMESTAMP",
    "age": "INT",
    "gender": "STRING",
    "income_bracket": "STRING",
    "country": "STRING",
    "state_region": "STRING",
    "city_tier": "INT",
    "occupation": "STRING",
    "customer_segment": "STRING",
    "card_type": "STRING",
    "credit_score": "INT",
    "join_date": "DATE",
    "num_cards_issued": "INT",
    "two_fa_enabled": "INT",
    "paperless_billing": "INT",
    "email_verified": "INT",
    "phone_verified": "INT",
    "preferred_channel": "STRING",
    "loyalty_points_balance": "INT",
}

TRANSACTION_SCHEMA = {
    "transaction_id": "STRING",
    "customer_id": "STRING",
    "merchant_id": "STRING",
    "timestamp": "TIMESTAMP",
    "amount": "DOUBLE",
    "currency": "STRING",
    # Merchant category code (ISO 18245): a four-digit code, not a quantity.
    "mcc_code": "STRING",
    "mcc_category": "STRING",
    "merchant_country": "STRING",
    "cross_border": "BIGINT",
    "payment_method": "STRING",
    "device_type": "STRING",
    "ip_country_match": "BIGINT",
    "device_fingerprint_known": "BIGINT",
    "is_tor_or_vpn": "BIGINT",
    "three_ds_result": "STRING",
}

LABEL_SCHEMA = {
    "transaction_id": "STRING",
    "is_fraud": "BIGINT",
    "label_available_date": "TIMESTAMP",
}
