"""Model pipeline: preprocessing stages followed by the classifier."""

from dataclasses import dataclass

from pyspark.ml import Pipeline
from pyspark.ml.classification import LogisticRegression, LogisticRegressionModel

from columns import CLASS_WEIGHT_COLUMN, FEATURES_COLUMN, LABEL_COLUMN
from preprocessing import PreprocessingHyperparameters, build_preprocessing_stages


@dataclass(frozen=True)
class ClassifierHyperparameters:
    """Hyperparameters of the logistic regression."""

    reg_param: float
    elastic_net_param: float
    max_iter: int = 500


def build_model_pipeline(
    preprocessing_hyperparameters: PreprocessingHyperparameters,
    classifier_hyperparameters: ClassifierHyperparameters,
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
        regParam=classifier_hyperparameters.reg_param,
        elasticNetParam=classifier_hyperparameters.elastic_net_param,
        maxIter=classifier_hyperparameters.max_iter,
    )
    return Pipeline(
        stages=[*build_preprocessing_stages(preprocessing_hyperparameters), classifier]
    )


def has_converged(classifier: LogisticRegressionModel, max_iter: int) -> bool:
    """Tells whether the optimizer stopped before using every iteration."""
    return classifier.summary.totalIterations < max_iter
