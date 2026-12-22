"""Scores transactions with the exported champion, without Spark.

The serving endpoint has no JVM, so it cannot run the Spark ML pipeline. This
module only needs NumPy and pandas and gives the same probabilities from the
fitted parameters of the pipeline. Whatever changes in `preprocessing.py` has to
change here too; the serving notebook compares both models before registering one.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from columns import FRAUD_PROBABILITY_COLUMN, PREDICTION_COLUMN, TIMESTAMP_COLUMN


@dataclass(frozen=True)
class RealtimeParams:
    """Fitted parameters of the champion, as weights over its unscaled features.

    Every label of a categorical feature has its own weight, and
    `unseen_category_weights` holds the one of any other value.
    """

    intercept: float
    threshold: float
    missing_category: str
    imputed_values: dict[str, float]
    numeric_weights: dict[str, float]
    category_weights: dict[str, dict[str, float]]
    unseen_category_weights: dict[str, float]


def parse_booleans(column: pd.Series) -> pd.Series:
    """Turns `true`, `false` and null texts into a nullable boolean column.

    The endpoint turns a null of a boolean column into `False`, so the requests
    carry the booleans as text. Any other text raises a `ValueError`, instead of
    being scored as a category that the training did not have.
    """
    parsed = column.map({"true": True, "false": False})
    invalid = column[column.notna() & parsed.isna()].unique().tolist()
    if invalid:
        msg = f"{column.name} must be 'true', 'false' or null, not {invalid}"
        raise ValueError(msg)
    return parsed.astype("boolean")


def format_booleans(column: pd.Series) -> pd.Series:
    """Turns a nullable boolean column into the texts that Spark casts it to."""
    return column.astype("object").map({True: "true", False: "false"})


def add_engineered_features(transactions: pd.DataFrame) -> pd.DataFrame:
    """Adds the features of `ENGINEERED_FEATURES_STATEMENT` to `transactions`.

    The nullable booleans of pandas follow the same three-valued logic as SQL: a
    null is only decided by the other operand when that is enough.
    """
    is_online = transactions["payment_method"].astype("string") == "online"
    has_failed_3ds = transactions["three_ds_result"].astype("string") == "failed"
    return transactions.assign(
        amount_log=np.log(1 + transactions["amount"]),
        amount_vs_avg_30d=transactions["amount"] / transactions["avg_amount_30d"],
        transaction_hour=transactions[TIMESTAMP_COLUMN]
        .dt.hour.astype("Int64")
        .astype("string"),
        is_cross_border_online=format_booleans(
            parse_booleans(transactions["cross_border"]) & is_online
        ),
        is_tor_vpn_or_3ds_failed=format_booleans(
            parse_booleans(transactions["is_tor_or_vpn"]) | has_failed_3ds
        ),
    )


def score_transactions(
    transactions: pd.DataFrame, params: RealtimeParams
) -> pd.DataFrame:
    """Returns the fraud probability and the decision of each transaction.

    A numeric feature that is still null after the imputation raises a
    `ValueError`, like the assembler of the pipeline does. So does a category
    that is not text, such as a JSON boolean, which would match no label.
    """
    features = add_engineered_features(transactions)
    margin = pd.Series(params.intercept, index=features.index, dtype="float64")
    for feature, weight in params.numeric_weights.items():
        values = features[feature].astype("float64")
        if feature in params.imputed_values:
            values = values.fillna(params.imputed_values[feature])
        if not np.isfinite(values).all():
            msg = f"{feature} must have a finite value in every transaction"
            raise ValueError(msg)
        margin += weight * values
    for feature, weights in params.category_weights.items():
        categories = features[feature].astype("object")
        if not categories.dropna().map(lambda value: isinstance(value, str)).all():
            msg = f"{feature} must be text or null in every transaction"
            raise ValueError(msg)
        categories = categories.where(categories.notna(), params.missing_category)
        margin += (
            categories.map(weights)
            .astype("float64")
            .fillna(params.unseen_category_weights[feature])
        )
    probability = 1 / (1 + np.exp(-margin))
    return pd.DataFrame(
        {
            FRAUD_PROBABILITY_COLUMN: probability,
            PREDICTION_COLUMN: probability > params.threshold,
        }
    )
