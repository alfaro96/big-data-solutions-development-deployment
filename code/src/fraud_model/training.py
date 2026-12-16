"""Model pipeline, its hyperparameters and the examples logged with it."""

import ast
from collections.abc import Mapping
from dataclasses import dataclass
from typing import get_type_hints

import pandas as pd
from pyspark.ml import Pipeline, PipelineModel
from pyspark.ml.classification import LogisticRegression, LogisticRegressionModel
from pyspark.sql import DataFrame

from columns import (
    CLASS_WEIGHT_COLUMN,
    FEATURES_COLUMN,
    LABEL_COLUMN,
    PREDICTION_COLUMN,
)
from preprocessing import (
    IMPUTED_FEATURES,
    INPUT_COLUMNS,
    PreprocessingParams,
    build_preprocessing_stages,
)


# Rows of the input example that is logged with each model.
INPUT_EXAMPLE_ROWS = 5


@dataclass(frozen=True)
class ClassifierParams:
    """Hyperparameters of the logistic regression."""

    reg_param: float
    elastic_net_param: float
    max_iter: int = 500


def build_model_pipeline(
    preprocessing_params: PreprocessingParams,
    classifier_params: ClassifierParams,
) -> Pipeline:
    """Builds the unfitted pipeline of the model, weighted by `CLASS_WEIGHT_COLUMN`.

    The features are already scaled by the preprocessing, so the classifier does
    not standardize them again.
    """
    classifier = LogisticRegression(
        featuresCol=FEATURES_COLUMN,
        labelCol=LABEL_COLUMN,
        weightCol=CLASS_WEIGHT_COLUMN,
        family="binomial",
        standardization=False,
        regParam=classifier_params.reg_param,
        elasticNetParam=classifier_params.elastic_net_param,
        maxIter=classifier_params.max_iter,
    )
    return Pipeline(
        stages=[*build_preprocessing_stages(preprocessing_params), classifier]
    )


def has_converged(classifier: LogisticRegressionModel, max_iter: int) -> bool:
    """Tells whether the optimizer stopped before using every iteration."""
    return classifier.summary.totalIterations < max_iter


def parse_logged_params(
    logged_params: Mapping[str, str],
) -> tuple[PreprocessingParams, ClassifierParams]:
    """Rebuilds the preprocessing and classifier hyperparameters that a run logged.

    `mlflow.log_params` keeps each param as the `str` of its value, so every
    field that is not a string is read back as a Python literal. A missing param
    raises a `KeyError` that names it: a default value would refit another model.
    """
    param_classes = (PreprocessingParams, ClassifierParams)
    missing = [
        name
        for param_class in param_classes
        for name in get_type_hints(param_class)
        if name not in logged_params
    ]
    if missing:
        msg = f"The run did not log the params {missing}"
        raise KeyError(msg)
    preprocessing, classifier = (
        param_class(
            **{
                name: (
                    logged_params[name]
                    if field_type is str
                    else ast.literal_eval(logged_params[name])
                )
                for name, field_type in get_type_hints(param_class).items()
            }
        )
        for param_class in param_classes
    )
    return preprocessing, classifier


def build_model_examples(
    model: PipelineModel, data: DataFrame
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Returns an input example of `model` and the predictions it makes for it.

    The input has only the `INPUT_COLUMNS`, the ones the model reads, so the two
    examples define its signature. MLflow cannot infer a signature from the
    `Decimal` objects of pandas, and an integer column of pandas cannot hold the
    nulls that the imputed features may have at inference, so both kinds of
    columns are declared as floats.
    """
    model_input = data.select(INPUT_COLUMNS).limit(INPUT_EXAMPLE_ROWS)
    float_columns = {
        column: "float64"
        for column, data_type in model_input.dtypes
        if data_type.startswith("decimal") or column in IMPUTED_FEATURES
    }
    input_example = model_input.toPandas().astype(float_columns)
    output_example = model.transform(model_input).select(PREDICTION_COLUMN).toPandas()
    return input_example, output_example
