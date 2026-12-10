"""Data quality rules for the customer master data."""

CUSTOMER_RULES = {
    # Identity and time
    "valid_customer_id": "customer_id IS NOT NULL",
    "valid_customer_updated_at": "customer_updated_at IS NOT NULL",
    "valid_join_date": "join_date IS NOT NULL",
    "consistent_customer_updated_at": (
        "customer_updated_at IS NULL OR join_date IS NULL"
        " OR customer_updated_at >= join_date"
    ),
    "consistent_customer_closed_at": (
        "customer_closed_at IS NULL OR customer_closed_at <= customer_updated_at"
    ),
    # Demographics
    "valid_age": "age IS NULL OR age BETWEEN 18 AND 100",
    "valid_gender": "gender IS NULL OR gender IN ('M', 'F', 'O')",
    "valid_country": "country IS NULL OR country RLIKE '^[A-Z]{2}$'",
    "valid_city_tier": "city_tier IS NULL OR city_tier IN (1, 2, 3)",
    "valid_occupation": "occupation IS NULL OR length(occupation) > 0",
    # Financial profile and products
    "valid_income_bracket": (
        "income_bracket IS NULL OR income_bracket IN"
        " ('<25k', '25k-50k', '50k-75k', '75k-100k', '100k-150k', '>150k')"
    ),
    "valid_customer_segment": (
        "customer_segment IS NULL OR customer_segment IN"
        " ('standard', 'premium', 'vip', 'student', 'business')"
    ),
    "valid_card_type": (
        "card_type IS NULL OR card_type IN ('visa', 'mastercard', 'amex', 'discover')"
    ),
    "valid_credit_score": "credit_score IS NULL OR credit_score BETWEEN 300 AND 850",
    "valid_num_cards_issued": "num_cards_issued IS NULL OR num_cards_issued >= 0",
    "valid_preferred_channel": (
        "preferred_channel IS NULL OR preferred_channel IN"
        " ('online', 'contactless', 'pos', 'atm', 'swipe')"
    ),
    "valid_loyalty_points_balance": (
        "loyalty_points_balance IS NULL OR loyalty_points_balance >= 0"
    ),
}
