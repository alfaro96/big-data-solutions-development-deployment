"""Export of the fitted Spark ML pipeline to the parameters of the real-time model."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np
import pandas as pd
from pyspark.ml import PipelineModel
from pyspark.ml.classification import LogisticRegressionModel
from pyspark.ml.feature import (
    ImputerModel,
    OneHotEncoderModel,
    StandardScalerModel,
    StringIndexerModel,
    VarianceThresholdSelectorModel,
    VectorAssembler,
)
from pyspark.sql import Column, DataFrame
from pyspark.sql import functions as F

from columns import FRAUD_PROBABILITY_COLUMN, PREDICTION_COLUMN
from preprocessing import (
    CATEGORICAL_FEATURES,
    IMPUTED_FEATURES,
    INPUT_COLUMNS,
    MISSING_CATEGORY,
)
from realtime_scoring import RealtimeParams
from settings import REALTIME_PARITY_TOLERANCE


# Category that no training set has, to check how both models score one.
UNSEEN_CATEGORY = "unseen_category"

# How much larger than an ordinary one the extreme values of the check are.
EXTREME_VALUE_FACTOR = 100


@dataclass(frozen=True)
class ParityReport:
    """How far the predictions of the real-time model are from those of Spark."""

    max_probability_difference: float
    different_decisions: int

    @property
    def has_parity(self) -> bool:
        """Whether both models decide the same with the same probabilities."""
        return (
            self.different_decisions == 0
            and self.max_probability_difference < REALTIME_PARITY_TOLERANCE
        )


def unscale_coefficients(
    coefficients: np.ndarray, means: np.ndarray, deviations: np.ndarray
) -> tuple[np.ndarray, float]:
    """Returns the weights over the unscaled features and what the intercept gains.

    A feature without deviation is always 0 once scaled, so its weight is 0.
    """
    weights = np.divide(
        coefficients,
        deviations,
        out=np.zeros_like(coefficients),
        where=deviations != 0,
    )
    return weights, -float(weights @ means)


def split_weights(
    weights: np.ndarray,
    columns: Sequence[str],
    labels: Mapping[str, Sequence[str]],
    encoded_sizes: Mapping[str, int],
) -> tuple[dict[str, float], dict[str, dict[str, float]], dict[str, float]]:
    """Splits the weights of the assembled vector by the column they come from.

    `columns` are the inputs of the assembler, in order. One without `labels` is
    numeric and takes one weight; the others take `encoded_sizes` weights, one
    per label, followed by the one of the values unseen in training. The result
    has the numeric weights, those of each label and those of the unseen values.
    A one-hot column left out of the vector has no effect, so its weight is 0.
    """
    numeric, categories, unseen = {}, {}, {}
    position = 0
    for column in columns:
        if column not in labels:
            numeric[column] = float(weights[position])
            position += 1
            continue
        size = encoded_sizes[column]
        slots = np.zeros(len(labels[column]) + 1)
        kept = min(size, slots.size)
        slots[:kept] = weights[position : position + kept]
        *label_weights, unseen[column] = slots.tolist()
        categories[column] = dict(zip(labels[column], label_weights, strict=True))
        position += size
    if position != len(weights):
        msg = f"The columns take {position} weights, but the vector has {len(weights)}"
        raise ValueError(msg)
    return numeric, categories, unseen


def export_params(model: PipelineModel) -> RealtimeParams:
    """Reads the fitted stages of `model` as the parameters of the real-time model.

    The selection and the scaling are folded into the weights, so scoring only
    needs the imputed values, one weight per numeric feature and category, and
    the decision threshold.
    """
    stages = {type(stage): stage for stage in model.stages}
    imputer = stages[ImputerModel]
    indexer = stages[StringIndexerModel]
    encoder = stages[OneHotEncoderModel]
    selector = stages[VarianceThresholdSelectorModel]
    scaler = stages[StandardScalerModel]
    classifier = stages[LogisticRegressionModel]

    # Feature that each column of the assembler comes from.
    features = dict(zip(imputer.getOutputCols(), imputer.getInputCols(), strict=True))
    encoded = [column.removesuffix("_ohe") for column in encoder.getOutputCols()]
    features |= dict(zip(encoder.getOutputCols(), encoded, strict=True))
    columns = [
        features.get(column, column)
        for column in stages[VectorAssembler].getInputCols()
    ]

    labels = dict(zip(encoded, indexer.labelsArray, strict=True))
    # With `handleInvalid="keep"`, the encoder adds one more slot for the invalid
    # indices, which `dropLast` takes away.
    extra_slots = 0 if encoder.getDropLast() else 1
    encoded_sizes = {
        feature: size + extra_slots
        for feature, size in zip(encoded, encoder.categorySizes, strict=True)
    }

    coefficients = classifier.coefficients.toArray()
    selected_weights, intercept_shift = unscale_coefficients(
        coefficients,
        scaler.mean.toArray() if scaler.getWithMean() else np.zeros_like(coefficients),
        scaler.std.toArray() if scaler.getWithStd() else np.ones_like(coefficients),
    )
    weights = np.zeros(len(columns) - len(encoded) + sum(encoded_sizes.values()))
    weights[list(selector.selectedFeatures)] = selected_weights
    numeric, categories, unseen = split_weights(weights, columns, labels, encoded_sizes)
    return RealtimeParams(
        intercept=float(classifier.intercept) + intercept_shift,
        threshold=float(classifier.getThreshold()),
        missing_category=MISSING_CATEGORY,
        imputed_values={
            feature: float(value)
            for feature, value in imputer.surrogateDF.first().asDict().items()
        },
        numeric_weights=numeric,
        category_weights=categories,
        unseen_category_weights=unseen,
    )


def build_request_columns(data: DataFrame) -> list[Column]:
    """Returns the `INPUT_COLUMNS` of `data` with the types of a request.

    JSON has no decimals, a null does not fit in an integer column and the
    endpoint turns a null boolean into `False`, so the numbers are sent as
    doubles and the booleans as text.
    """
    data_types = dict(data.dtypes)
    request_types = {"string": "string", "boolean": "string", "timestamp": "timestamp"}
    return [
        F.col(column)
        .cast(request_types.get(data_types[column], "double"))
        .alias(column)
        for column in INPUT_COLUMNS
    ]


def build_edge_cases(data: DataFrame) -> DataFrame:
    """Returns `data` without optional values, with unseen categories and extreme.

    Ordinary transactions rarely have any of the three, and they are where a
    second implementation of the preprocessing is most likely to differ.
    """
    data_types = dict(data.dtypes)
    optional = [
        column
        for column in INPUT_COLUMNS
        if column in IMPUTED_FEATURES or column in CATEGORICAL_FEATURES
    ]
    without_optional = data.withColumns(
        {column: F.lit(None).cast(data_types[column]) for column in optional}
    )
    with_unseen = data.withColumns(
        {
            column: F.lit(UNSEEN_CATEGORY)
            for column in optional
            if data_types[column] == "string"
        }
    )
    with_extremes = data.withColumns(
        {
            column: (F.col(column) * EXTREME_VALUE_FACTOR).cast(data_types[column])
            for column in INPUT_COLUMNS
            if data_types[column] not in ("string", "boolean", "timestamp")
        }
    )
    return without_optional.unionByName(with_unseen).unionByName(with_extremes)


def compare_predictions(expected: pd.DataFrame, actual: pd.DataFrame) -> ParityReport:
    """Compares two sets of predictions for the same transactions, in the same order.

    A null probability in either makes the difference null, which is no parity.
    """
    differences = np.abs(
        expected[FRAUD_PROBABILITY_COLUMN].to_numpy(dtype="float64")
        - actual[FRAUD_PROBABILITY_COLUMN].to_numpy(dtype="float64")
    )
    decisions_differ = expected[PREDICTION_COLUMN].to_numpy(dtype="bool") != actual[
        PREDICTION_COLUMN
    ].to_numpy(dtype="bool")
    return ParityReport(float(differences.max()), int(decisions_differ.sum()))
