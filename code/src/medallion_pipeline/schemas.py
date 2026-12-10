"""
Column types that the silver layer guarantees for each bronze table.

The types are those of the landing zone data contract
(`code/docs/data-contract.md`). Bronze stores every field of the source files
as a string; silver casts each column to the type declared here, so the layers
that read silver always get the same types, whatever the source sends.

Types use Spark SQL names, as `try_cast` expects them.
"""

CUSTOMER_SCHEMA = {
    "customer_id": "STRING",
    "customer_updated_at": "TIMESTAMP",
    "customer_closed_at": "TIMESTAMP",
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
    "two_fa_enabled": "BOOLEAN",
    "paperless_billing": "BOOLEAN",
    "email_verified": "BOOLEAN",
    "phone_verified": "BOOLEAN",
    "preferred_channel": "STRING",
    "loyalty_points_balance": "INT",
}

TRANSACTION_SCHEMA = {
    "transaction_id": "STRING",
    "customer_id": "STRING",
    "merchant_id": "STRING",
    "transaction_at": "TIMESTAMP",
    "amount": "DECIMAL(18,2)",
    "currency": "STRING",
    # Merchant category code (ISO 18245): a four-digit code, not a quantity.
    "mcc_code": "STRING",
    "mcc_category": "STRING",
    "merchant_country": "STRING",
    "cross_border": "BOOLEAN",
    "payment_method": "STRING",
    "device_type": "STRING",
    "ip_country_match": "BOOLEAN",
    "device_fingerprint_known": "BOOLEAN",
    "is_tor_or_vpn": "BOOLEAN",
    "three_ds_result": "STRING",
}

LABEL_SCHEMA = {
    "transaction_id": "STRING",
    "is_fraud": "BOOLEAN",
    "label_available_at": "TIMESTAMP",
}
