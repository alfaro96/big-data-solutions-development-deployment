"""Features of the model and the preprocessing stages before the classifier."""

from dataclasses import dataclass

from pyspark.ml import Estimator, Transformer
from pyspark.ml.feature import (
    Imputer,
    OneHotEncoder,
    SQLTransformer,
    StandardScaler,
    StringIndexer,
    VarianceThresholdSelector,
    VectorAssembler,
)

from columns import (
    ASSEMBLED_FEATURES_COLUMN,
    FEATURES_COLUMN,
    SELECTED_FEATURES_COLUMN,
)
from features import NON_NULL_AGGREGATIONS


# Features derived from the incoming transaction and the customer's history.
# The ratio is null without history in the last 30 days, and the two flags are
# null when a field they use does not apply.
ENGINEERED_FEATURES_STATEMENT = """
SELECT
    *,
    LN(1 + amount) AS amount_log,
    amount / avg_amount_30d AS amount_vs_avg_30d,
    HOUR(transaction_at) AS transaction_hour,
    cross_border AND payment_method = 'online' AS is_cross_border_online,
    is_tor_or_vpn OR three_ds_result = 'failed' AS is_tor_vpn_or_3ds_failed
FROM __THIS__
"""

ENGINEERED_FEATURES = [
    "amount_log",
    "amount_vs_avg_30d",
    "transaction_hour",
    "is_cross_border_online",
    "is_tor_vpn_or_3ds_failed",
]

# Numeric features that are null when they are undefined: the averages, maxima,
# minima and ratios of a customer without history in the window, and the profile
# of a customer without a version before the transaction.
IMPUTED_FEATURES = [
    "age",
    "city_tier",
    "credit_score",
    "num_cards_issued",
    "loyalty_points_balance",
    "avg_amount_1h",
    "avg_amount_24h",
    "max_amount_24h",
    "avg_amount_7d",
    "avg_amount_30d",
    "max_amount_30d",
    "min_amount_30d",
    "spend_24h_vs_daily_avg_30d_ratio",
    "amount_vs_avg_30d",
]

# Numeric features that are never null. They are not imputed, so an unexpected
# null stops the assembler instead of being hidden.
NON_NULL_FEATURES = ["amount_log", *NON_NULL_AGGREGATIONS]

# Categorical features, booleans included. A null is a category of its own: the
# online fields (`three_ds_result`, `is_tor_or_vpn`, etc.) are null when the
# payment is not online, where they do not apply, and the profile is null when
# the customer had no version before the transaction. `transaction_hour` is
# categorical because the risk does not grow linearly with the hour.
CATEGORICAL_FEATURES = [
    "mcc_category",
    "cross_border",
    "payment_method",
    "device_type",
    "ip_country_match",
    "device_fingerprint_known",
    "is_tor_or_vpn",
    "three_ds_result",
    "transaction_hour",
    "is_cross_border_online",
    "is_tor_vpn_or_3ds_failed",
    "income_bracket",
    "country",
    "occupation",
    "customer_segment",
    "card_type",
    "preferred_channel",
    "two_fa_enabled",
    "paperless_billing",
    "email_verified",
    "phone_verified",
    "is_customer_closed",
]

# Columns the model reads, which define its signature: every feature that is not
# engineered, plus the columns the engineered ones come from. Identifiers, free
# text (`state_region`), groupings of other features (`age_group`,
# `income_group`) and `gender`, left out by design for fairness, are not read.
INPUT_COLUMNS = [
    "amount",
    "transaction_at",
    *(
        feature
        for feature in IMPUTED_FEATURES + NON_NULL_FEATURES + CATEGORICAL_FEATURES
        if feature not in ENGINEERED_FEATURES
    ),
]

MISSING_CATEGORY = "missing"


@dataclass(frozen=True)
class PreprocessingHyperparameters:
    """Hyperparameters of the preprocessing stages."""

    imputer_strategy: str = "median"
    # Only constant features are removed: a higher threshold would also drop
    # rare categories, which in fraud are often the most telling.
    variance_threshold: float = 0.0
    scaler_with_mean: bool = False
    scaler_with_std: bool = True
    ohe_drop_last: bool = True
    indexer_order_type: str = "frequencyDesc"
    # Features left out of the model, to measure what each one adds.
    excluded_features: tuple[str, ...] = ()


def categorical_statement(categorical_columns: list[str]) -> str:
    """Builds the SQL that turns each categorical column into a `_str` column.

    Nulls become `MISSING_CATEGORY`, so they are indexed as one more category.
    """
    casts = ", ".join(
        f"COALESCE(CAST({column} AS STRING), '{MISSING_CATEGORY}') AS {column}_str"
        for column in categorical_columns
    )
    return f"SELECT *, {casts} FROM __THIS__"


def select_features(
    excluded_features: tuple[str, ...],
) -> tuple[list[str], list[str], list[str]]:
    """Returns the imputed, never null and categorical features, minus the excluded.

    An excluded name that is not a feature of the model raises a `ValueError`, so
    a typo cannot leave the model unchanged.
    """
    feature_lists = (IMPUTED_FEATURES, NON_NULL_FEATURES, CATEGORICAL_FEATURES)
    unknown = set(excluded_features).difference(*feature_lists)
    if unknown:
        msg = f"Excluded features that the model does not have: {sorted(unknown)}"
        raise ValueError(msg)
    imputed, non_null, categorical = (
        [feature for feature in features if feature not in excluded_features]
        for features in feature_lists
    )
    return imputed, non_null, categorical


def build_preprocessing_stages(
    hyperparameters: PreprocessingHyperparameters,
) -> list[Estimator | Transformer]:
    """Builds the preprocessing stages, which end in the scaled `FEATURES_COLUMN`.

    The stages are new on every call, so no fitted state leaks between runs.
    """
    imputed, non_null, categorical = select_features(hyperparameters.excluded_features)
    imputed_columns = [f"{column}_imp" for column in imputed]
    string_columns = [f"{column}_str" for column in categorical]
    indexed_columns = [f"{column}_idx" for column in categorical]
    encoded_columns = [f"{column}_ohe" for column in categorical]
    return [
        SQLTransformer(statement=ENGINEERED_FEATURES_STATEMENT),
        Imputer(
            inputCols=imputed,
            outputCols=imputed_columns,
            strategy=hyperparameters.imputer_strategy,
        ),
        SQLTransformer(statement=categorical_statement(categorical)),
        # A category unseen in training gets an index of its own at inference
        # instead of failing.
        StringIndexer(
            inputCols=string_columns,
            outputCols=indexed_columns,
            handleInvalid="keep",
            stringOrderType=hyperparameters.indexer_order_type,
        ),
        OneHotEncoder(
            inputCols=indexed_columns,
            outputCols=encoded_columns,
            handleInvalid="keep",
            dropLast=hyperparameters.ohe_drop_last,
        ),
        # Nothing here should be null, so a null is a data error and fails.
        VectorAssembler(
            inputCols=imputed_columns + non_null + encoded_columns,
            outputCol=ASSEMBLED_FEATURES_COLUMN,
            handleInvalid="error",
        ),
        VarianceThresholdSelector(
            featuresCol=ASSEMBLED_FEATURES_COLUMN,
            outputCol=SELECTED_FEATURES_COLUMN,
            varianceThreshold=hyperparameters.variance_threshold,
        ),
        StandardScaler(
            inputCol=SELECTED_FEATURES_COLUMN,
            outputCol=FEATURES_COLUMN,
            withMean=hyperparameters.scaler_with_mean,
            withStd=hyperparameters.scaler_with_std,
        ),
    ]
