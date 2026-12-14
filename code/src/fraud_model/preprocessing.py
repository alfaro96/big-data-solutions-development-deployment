"""Preprocessing stages of the model pipeline, before the classifier."""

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
from pyspark.sql.types import BooleanType, NumericType, StringType, StructType

from columns import (
    ASSEMBLED_FEATURES_COLUMN,
    CLASS_WEIGHT_COLUMN,
    FEATURES_COLUMN,
    LABEL_COLUMN,
    SELECTED_FEATURES_COLUMN,
    TIMESTAMP_COLUMN,
)
from features import NON_NULL_AGGREGATIONS


# Binary security flags stored as integers: treated as boolean features.
BINARY_FLAG_COLUMNS = [
    "cross_border",
    "is_tor_or_vpn",
    "ip_country_match",
    "device_fingerprint_known",
    "two_fa_enabled",
    "email_verified",
    "phone_verified",
]

# The label, the class weight, the high-cardinality identifiers and the
# timestamp never enter the feature vector. They are left out here instead of
# dropped, so that they remain available after the transform for joins and
# traceability.
EXCLUDED_COLUMNS = [
    LABEL_COLUMN,
    CLASS_WEIGHT_COLUMN,
    "customer_id",
    "transaction_id",
    "merchant_id",
    "mcc_code",
    TIMESTAMP_COLUMN,
]

# Only fields of the incoming transaction: the features of the customer's
# history come from the Feature Store tables.
ENGINEERED_FEATURES_STATEMENT = (
    "SELECT *, "
    "CAST((is_tor_or_vpn = 1 OR three_ds_result = 'FAILED') AS INT) "
    "AS is_high_risk_method, "
    "CAST((ip_country_match = 0) AS INT) AS is_foreign_ip, "
    "CAST((device_fingerprint_known = 0) AS INT) AS is_unrecognized_device, "
    "LOG(amount + 1) AS amount_log, "
    "CAST((cross_border = 1 AND payment_method = 'online') AS INT) "
    "AS is_cross_border_online "
    "FROM __THIS__"
)
ENGINEERED_COLUMNS = [
    "is_high_risk_method",
    "is_foreign_ip",
    "is_unrecognized_device",
    "amount_log",
    "is_cross_border_online",
]


@dataclass(frozen=True)
class FeatureColumns:
    """Input columns of the model, grouped by how they are preprocessed."""

    imputed: list[str]
    non_null: list[str]
    boolean: list[str]
    categorical: list[str]


@dataclass(frozen=True)
class PreprocessingParams:
    """Hyperparameters of the preprocessing stages."""

    imputer_strategy: str = "median"
    variance_threshold: float = 0.01
    scaler_with_mean: bool = False
    scaler_with_std: bool = True
    ohe_drop_last: bool = True
    indexer_handle_invalid: str = "keep"
    indexer_order_type: str = "frequencyDesc"
    ohe_handle_invalid: str = "keep"
    assembler_handle_invalid: str = "error"


def classify_columns(schema: StructType) -> FeatureColumns:
    """Groups the feature columns of `schema` by how they are preprocessed.

    Numeric columns are imputed unless they are aggregations that are never
    null (`NON_NULL_AGGREGATIONS`), so a new nullable feature is imputed by
    default. Columns of any other type are left out.
    """
    imputed, non_null, boolean, categorical = [], [], [], []
    for field in schema.fields:
        if field.name in EXCLUDED_COLUMNS:
            continue
        if field.name in BINARY_FLAG_COLUMNS or isinstance(field.dataType, BooleanType):
            boolean.append(field.name)
        elif isinstance(field.dataType, NumericType):
            if field.name in NON_NULL_AGGREGATIONS:
                non_null.append(field.name)
            else:
                imputed.append(field.name)
        elif isinstance(field.dataType, StringType):
            categorical.append(field.name)
    return FeatureColumns(imputed, non_null, boolean, categorical)


def boolean_cast_statement(boolean_columns: list[str]) -> str:
    """Builds the SQL that casts each boolean column to a `_dbl` column.

    A missing flag is treated as disabled (0.0).
    """
    casts = ", ".join(
        f"COALESCE(CAST({column} AS DOUBLE), 0.0) AS {column}_dbl"
        for column in boolean_columns
    )
    return f"SELECT *, {casts} FROM __THIS__"


def build_preprocessing_stages(
    columns: FeatureColumns, params: PreprocessingParams
) -> list[Estimator | Transformer]:
    """Builds the preprocessing stages, which end in the scaled `FEATURES_COLUMN`.

    The stages are new on every call, so no fitted state leaks between runs.
    """
    imputed_columns = [f"{column}_imp" for column in columns.imputed]
    boolean_columns = [f"{column}_dbl" for column in columns.boolean]
    indexed_columns = [f"{column}_idx" for column in columns.categorical]
    encoded_columns = [f"{column}_ohe" for column in columns.categorical]
    return [
        Imputer(
            inputCols=columns.imputed,
            outputCols=imputed_columns,
            strategy=params.imputer_strategy,
        ),
        SQLTransformer(statement=boolean_cast_statement(columns.boolean)),
        SQLTransformer(statement=ENGINEERED_FEATURES_STATEMENT),
        StringIndexer(
            inputCols=columns.categorical,
            outputCols=indexed_columns,
            handleInvalid=params.indexer_handle_invalid,
            stringOrderType=params.indexer_order_type,
        ),
        OneHotEncoder(
            inputCols=indexed_columns,
            outputCols=encoded_columns,
            handleInvalid=params.ohe_handle_invalid,
            dropLast=params.ohe_drop_last,
        ),
        VectorAssembler(
            inputCols=imputed_columns
            + columns.non_null
            + boolean_columns
            + encoded_columns
            + ENGINEERED_COLUMNS,
            outputCol=ASSEMBLED_FEATURES_COLUMN,
            handleInvalid=params.assembler_handle_invalid,
        ),
        # Quasi-constant features are removed before scaling.
        VarianceThresholdSelector(
            featuresCol=ASSEMBLED_FEATURES_COLUMN,
            outputCol=SELECTED_FEATURES_COLUMN,
            varianceThreshold=params.variance_threshold,
        ),
        StandardScaler(
            inputCol=SELECTED_FEATURES_COLUMN,
            outputCol=FEATURES_COLUMN,
            withMean=params.scaler_with_mean,
            withStd=params.scaler_with_std,
        ),
    ]
