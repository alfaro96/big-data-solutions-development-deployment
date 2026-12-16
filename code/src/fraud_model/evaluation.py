"""Metrics, decision threshold, feature names and reports of a fitted model."""

from collections.abc import Sequence

import numpy as np
import pandas as pd
from pyspark.ml import PipelineModel
from pyspark.ml.evaluation import (
    BinaryClassificationEvaluator,
    MulticlassClassificationEvaluator,
)
from pyspark.ml.feature import VarianceThresholdSelectorModel
from pyspark.ml.functions import vector_to_array
from pyspark.sql import DataFrame
from pyspark.sql import functions as F
from sklearn.metrics import classification_report

from columns import (
    ASSEMBLED_FEATURES_COLUMN,
    FRAUD_CLASS,
    FRAUD_PROBABILITY_COLUMN,
    LABEL_COLUMN,
    PREDICTION_COLUMN,
    PROBABILITY_COLUMN,
    RAW_PREDICTION_COLUMN,
)


# Decision thresholds that the sweep tries, shared by the threshold search and
# its figure so that the chosen value is the one shown. The division keeps each
# value the nearest float to its decimal, so 0.95 is logged as 0.95.
THRESHOLD_GRID = np.arange(1, 1000) / 1000


def compute_metrics(predictions: DataFrame) -> dict[str, float]:
    """Computes the ranking metrics and the fraud-class metrics of `predictions`.

    Precision, recall and F1 are those of the fraud class: their weighted
    versions are dominated by the legitimate transactions.
    """
    ranking_metrics = {
        "auc_pr": "areaUnderPR",
        "auc_roc": "areaUnderROC",
    }
    fraud_class_metrics = {
        "precision_fraud": "precisionByLabel",
        "recall_fraud": "recallByLabel",
        "f1_fraud": "fMeasureByLabel",
    }
    metrics = {
        name: BinaryClassificationEvaluator(
            labelCol=LABEL_COLUMN,
            rawPredictionCol=RAW_PREDICTION_COLUMN,
            metricName=metric,
        ).evaluate(predictions)
        for name, metric in ranking_metrics.items()
    }
    metrics |= {
        name: MulticlassClassificationEvaluator(
            labelCol=LABEL_COLUMN,
            predictionCol=PREDICTION_COLUMN,
            metricName=metric,
            metricLabel=float(FRAUD_CLASS),
        ).evaluate(predictions)
        for name, metric in fraud_class_metrics.items()
    }
    return metrics


def collect_scores(
    predictions: DataFrame, group_columns: Sequence[str] = ()
) -> pd.DataFrame:
    """Brings the label, fraud probability and prediction of every row to pandas.

    The `group_columns`, such as the attributes that the fairness metrics
    compare, come along. A few columns of a partition fit in the driver, so
    every row is kept and the curves and the threshold use the whole partition.
    """
    return predictions.select(
        *group_columns,
        F.col(LABEL_COLUMN).cast("int").alias(LABEL_COLUMN),
        vector_to_array(PROBABILITY_COLUMN)[FRAUD_CLASS].alias(
            FRAUD_PROBABILITY_COLUMN
        ),
        F.col(PREDICTION_COLUMN).cast("int").alias(PREDICTION_COLUMN),
    ).toPandas()


def threshold_metrics(
    y_true: np.ndarray, y_prob: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Returns the fraud precision, recall and F1 at each value of `THRESHOLD_GRID`.

    A row is flagged when its probability is strictly above the threshold, the
    rule of Spark's `LogisticRegressionModel`, so the metrics match the model's
    predictions. A metric without a denominator (no positive predictions, for
    example) is 0.
    """
    is_fraud = y_true.astype(bool)
    frauds = is_fraud.sum()
    precision, recall, f1 = (np.zeros(len(THRESHOLD_GRID)) for _ in range(3))
    for index, threshold in enumerate(THRESHOLD_GRID):
        is_flagged = y_prob > threshold
        true_positives = (is_flagged & is_fraud).sum()
        flagged = is_flagged.sum()
        precision[index] = true_positives / flagged if flagged else 0.0
        recall[index] = true_positives / frauds if frauds else 0.0
        denominator = precision[index] + recall[index]
        f1[index] = (
            2 * precision[index] * recall[index] / denominator if denominator else 0.0
        )
    return precision, recall, f1


def find_best_threshold(y_true: np.ndarray, y_prob: np.ndarray) -> tuple[float, float]:
    """Returns the threshold of the grid with the best fraud F1, and that F1."""
    _, _, f1 = threshold_metrics(y_true, y_prob)
    best = int(np.argmax(f1))
    return float(THRESHOLD_GRID[best]), float(f1[best])


def extract_feature_names(
    pipeline_model: PipelineModel, sample: DataFrame
) -> tuple[list[str], list[str]]:
    """Returns the names of every assembled feature and of the selected ones.

    The selected names follow the order of the coefficients. The names of the
    one-hot columns are only known after a transform, so one row of `sample` is
    transformed.
    """
    attributes = (
        pipeline_model.transform(sample.limit(1))
        .schema[ASSEMBLED_FEATURES_COLUMN]
        .metadata["ml_attr"]["attrs"]
    )
    assembled = sorted(
        attributes.get("numeric", [])
        + attributes.get("binary", [])
        + attributes.get("nominal", []),
        key=lambda attribute: attribute["idx"],
    )
    assembled_names = [attribute["name"] for attribute in assembled]
    selector = next(
        stage
        for stage in pipeline_model.stages
        if isinstance(stage, VarianceThresholdSelectorModel)
    )
    selected_names = [assembled_names[index] for index in selector.selectedFeatures]
    return assembled_names, selected_names


def build_diagnostic_reports(
    scores: pd.DataFrame, coefficients: Sequence[float], feature_names: Sequence[str]
) -> dict[str, str]:
    """Returns the text reports of a fitted model, keyed by file name.

    `scores` comes from `collect_scores`, and `coefficients` follow the order of
    `feature_names`. The classification report has the precision, recall and F1
    of each class at the decision threshold of the model, and the coefficients
    go to a CSV file.
    """
    report = classification_report(
        scores[LABEL_COLUMN],
        scores[PREDICTION_COLUMN],
        target_names=["legitimate", "fraud"],
        digits=4,
    )
    coefficient_table = pd.DataFrame(
        {"feature": feature_names, "coefficient": coefficients}
    )
    return {
        "classification_report.txt": report,
        "coefficients.csv": coefficient_table.to_csv(index=False),
    }
