"""Diagnostic figures of a fitted model, saved as run artifacts."""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from matplotlib.patches import Patch
from sklearn.calibration import calibration_curve
from sklearn.metrics import confusion_matrix, precision_recall_curve, roc_curve

from columns import FRAUD_PROBABILITY_COLUMN, LABEL_COLUMN, PREDICTION_COLUMN
from evaluation import THRESHOLD_GRID, threshold_metrics


STANDARD_SIZE = (6, 5)
WIDE_SIZE = (8, 5)
CONFUSION_SIZE = (11, 4)
COEFFICIENTS_WIDTH = 9
COEFFICIENTS_ROW_HEIGHT = 0.30
COEFFICIENTS_MIN_HEIGHT = 4

ROC_COLOR = "#1f77b4"
PR_COLOR = "#ff7f0e"
CALIBRATION_COLOR = "#2ca02c"
POSITIVE_COEFFICIENT_COLOR = "#d62728"
NEGATIVE_COEFFICIENT_COLOR = "#1f77b4"
BASELINE_COLOR = "gray"

CALIBRATION_BINS = 10
TOP_COEFFICIENTS = 30


def plot_pr_curve(
    y_true: np.ndarray, y_prob: np.ndarray, auc_pr: float, title: str
) -> Figure:
    """Plots the precision-recall curve against the random baseline.

    With imbalanced classes, the random baseline is the fraud rate, not a fixed
    diagonal, which makes this curve more telling than the ROC curve.
    """
    precision, recall, _ = precision_recall_curve(y_true, y_prob)
    baseline = y_true.mean()
    figure, axes = plt.subplots(figsize=STANDARD_SIZE)
    axes.plot(recall, precision, lw=2, color=PR_COLOR, label=f"AUC-PR = {auc_pr:.4f}")
    axes.axhline(
        baseline,
        color=BASELINE_COLOR,
        linestyle="--",
        lw=1,
        label=f"Random baseline = {baseline:.3f}",
    )
    axes.fill_between(recall, precision, alpha=0.08, color=PR_COLOR)
    axes.set_xlabel("Recall")
    axes.set_ylabel("Precision")
    axes.set_title(title)
    axes.legend()
    axes.grid(alpha=0.3)
    figure.tight_layout()
    return figure


def plot_roc_curve(
    y_true: np.ndarray, y_prob: np.ndarray, auc_roc: float, title: str
) -> Figure:
    """Plots the ROC curve against the diagonal of a random classifier."""
    false_positive_rate, true_positive_rate, _ = roc_curve(y_true, y_prob)
    figure, axes = plt.subplots(figsize=STANDARD_SIZE)
    axes.plot(
        false_positive_rate,
        true_positive_rate,
        lw=2,
        color=ROC_COLOR,
        label=f"AUC-ROC = {auc_roc:.4f}",
    )
    axes.plot([0, 1], [0, 1], "k--", lw=1, alpha=0.5, label="Random classifier")
    axes.fill_between(
        false_positive_rate, true_positive_rate, alpha=0.08, color=ROC_COLOR
    )
    axes.set_xlabel("False positive rate")
    axes.set_ylabel("True positive rate")
    axes.set_title(title)
    axes.legend(loc="lower right")
    axes.grid(alpha=0.3)
    figure.tight_layout()
    return figure


def plot_confusion_matrix(y_true: np.ndarray, y_pred: np.ndarray, title: str) -> Figure:
    """Plots the confusion matrix in counts and in percentages of each true class.

    The percentages show the detection rate of each class regardless of how
    frequent it is.
    """
    counts = confusion_matrix(y_true, y_pred)
    percentages = counts.astype(float) / counts.sum(axis=1, keepdims=True) * 100
    figure, panels = plt.subplots(1, 2, figsize=CONFUSION_SIZE)
    for axes, values, value_format, subtitle in [
        (panels[0], counts, "d", "Counts"),
        (panels[1], percentages, ".1f", "Row %"),
    ]:
        image = axes.imshow(values, cmap="Blues")
        figure.colorbar(image, ax=axes)
        for row in range(2):
            for column in range(2):
                axes.text(
                    column,
                    row,
                    format(values[row, column], value_format),
                    ha="center",
                    va="center",
                    color="white"
                    if values[row, column] > values.max() / 2
                    else "black",
                    fontsize=12,
                    fontweight="bold",
                )
        axes.set_xticks([0, 1])
        axes.set_yticks([0, 1])
        axes.set_xticklabels(["Legit", "Fraud"])
        axes.set_yticklabels(["Legit", "Fraud"])
        axes.set_xlabel("Predicted")
        axes.set_ylabel("True")
        axes.set_title(f"{title} — {subtitle}")
    figure.tight_layout()
    return figure


def plot_coefficients(
    coefficients: list[float], feature_names: list[str], title: str
) -> Figure:
    """Plots the logistic regression coefficients with the largest magnitude.

    Positive coefficients push toward fraud and negative ones toward legitimate.
    """
    values = np.array(coefficients)
    shown = min(TOP_COEFFICIENTS, len(values))
    largest = np.argsort(np.abs(values))[-shown:][::-1]
    height = max(COEFFICIENTS_MIN_HEIGHT, shown * COEFFICIENTS_ROW_HEIGHT)
    figure, axes = plt.subplots(figsize=(COEFFICIENTS_WIDTH, height))
    colors = [
        POSITIVE_COEFFICIENT_COLOR if value > 0 else NEGATIVE_COEFFICIENT_COLOR
        for value in values[largest]
    ]
    axes.barh(
        range(shown), values[largest], color=colors, edgecolor="white", linewidth=0.5
    )
    axes.set_yticks(range(shown))
    axes.set_yticklabels([feature_names[index] for index in largest], fontsize=8)
    axes.axvline(0, color="black", lw=0.8)
    axes.set_xlabel("Coefficient value")
    axes.set_title(title)
    axes.legend(
        handles=[
            Patch(color=POSITIVE_COEFFICIENT_COLOR, label="Indicative of fraud"),
            Patch(color=NEGATIVE_COEFFICIENT_COLOR, label="Indicative of legit"),
        ],
        loc="lower right",
        fontsize=8,
    )
    axes.invert_yaxis()
    figure.tight_layout()
    return figure


def plot_calibration_curve(
    y_true: np.ndarray, y_prob: np.ndarray, title: str
) -> Figure:
    """Plots the reliability diagram against perfect calibration.

    Points above the diagonal mean under-confidence; below it, over-confidence.
    """
    fraction_of_frauds, mean_probability = calibration_curve(
        y_true, y_prob, n_bins=CALIBRATION_BINS
    )
    figure, axes = plt.subplots(figsize=STANDARD_SIZE)
    axes.plot(
        mean_probability,
        fraction_of_frauds,
        "s-",
        lw=2,
        color=CALIBRATION_COLOR,
        label="Model",
    )
    axes.plot([0, 1], [0, 1], "k--", lw=1, label="Perfect calibration")
    axes.fill_between(
        mean_probability,
        fraction_of_frauds,
        mean_probability,
        alpha=0.1,
        color=CALIBRATION_COLOR,
    )
    axes.set_xlabel("Mean predicted probability")
    axes.set_ylabel("Fraction of positives")
    axes.set_title(title)
    axes.legend()
    axes.grid(alpha=0.3)
    figure.tight_layout()
    return figure


def plot_threshold_sweep(y_true: np.ndarray, y_prob: np.ndarray, title: str) -> Figure:
    """Plots the fraud precision, recall and F1 at each threshold of the grid.

    The dashed line marks the threshold with the best F1.
    """
    precision, recall, f1 = threshold_metrics(y_true, y_prob)
    best_threshold = THRESHOLD_GRID[np.argmax(f1)]
    figure, axes = plt.subplots(figsize=WIDE_SIZE)
    axes.plot(THRESHOLD_GRID, precision, label="Precision", color=PR_COLOR)
    axes.plot(THRESHOLD_GRID, recall, label="Recall", color=ROC_COLOR)
    axes.plot(THRESHOLD_GRID, f1, label="F1", color=CALIBRATION_COLOR, lw=2)
    axes.axvline(
        best_threshold,
        color=BASELINE_COLOR,
        linestyle="--",
        lw=1,
        label=f"Best F1 threshold = {best_threshold:.2f}",
    )
    axes.set_xlabel("Decision threshold")
    axes.set_ylabel("Score")
    axes.set_title(title)
    axes.legend()
    axes.grid(alpha=0.3)
    figure.tight_layout()
    return figure


def build_diagnostic_figures(
    scores: pd.DataFrame,
    metrics: dict[str, float],
    coefficients: list[float],
    feature_names: list[str],
) -> dict[str, Figure]:
    """Builds every diagnostic figure of a model from its scores on one partition.

    `scores` has the label, the fraud probability and the prediction of each
    transaction, as `collect_scores` returns them, and `metrics` has at least the
    `auc_pr` and `auc_roc` of those scores. The keys name the figures, so the
    same figure has the same artifact name in every run.
    """
    y_true = scores[LABEL_COLUMN].to_numpy()
    y_prob = scores[FRAUD_PROBABILITY_COLUMN].to_numpy()
    y_pred = scores[PREDICTION_COLUMN].to_numpy()
    return {
        "pr_curve": plot_pr_curve(
            y_true, y_prob, metrics["auc_pr"], "Precision-recall"
        ),
        "roc_curve": plot_roc_curve(y_true, y_prob, metrics["auc_roc"], "ROC"),
        "confusion_matrix": plot_confusion_matrix(y_true, y_pred, "Confusion matrix"),
        "calibration_curve": plot_calibration_curve(y_true, y_prob, "Calibration"),
        "threshold_sweep": plot_threshold_sweep(y_true, y_prob, "Threshold sweep"),
        "coefficients": plot_coefficients(coefficients, feature_names, "Coefficients"),
    }
