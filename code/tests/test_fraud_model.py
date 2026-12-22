"""Tests of the model functions that run without Spark."""

import inspect
import os
from dataclasses import asdict
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from dateutil.relativedelta import relativedelta

from columns import FAIRNESS_ATTRIBUTES
from evaluation import (
    THRESHOLD_GRID,
    build_diagnostic_reports,
    find_best_threshold,
    threshold_metrics,
)
from fairness import (
    FAIRNESS_METRICS,
    fairness_by_group,
    fairness_gaps,
    measure_fairness,
    summarize_fairness,
)
from features import NON_NULL_AGGREGATIONS, compute_aggregations
from figures import build_diagnostic_figures
from monitoring import (
    MONITORED_COLUMNS,
    decide_degradation,
    decide_retraining,
    monitoring_window,
    wait_until,
)
from preprocessing import (
    CATEGORICAL_FEATURES,
    ENGINEERED_FEATURES,
    IMPUTED_FEATURES,
    INPUT_COLUMNS,
    MISSING_CATEGORY,
    NON_NULL_FEATURES,
    PreprocessingParams,
    categorical_statement,
    select_features,
)
from promotion import (
    ChampionComparison,
    comparison_start,
    decide_promotion,
    has_enough_frauds,
)
from registry import DFS_TMP_VARIABLE, read_tag, temporary_dfs_folder
from schemas import TRANSACTION_SCHEMA
from settings import (
    MIN_AUC_PR_IMPROVEMENT,
    MIN_COMPARISON_FRAUDS,
    MIN_MONITORING_FRAUDS,
    MIN_RETRAINING_INTERVAL_MONTHS,
    MIN_TEST_AUC_PR,
)
from splits import class_weights, split_boundaries
from training import ClassifierParams, parse_logged_params


TRANSFORMATIONS_FOLDER = (
    Path(__file__).parents[1] / "src" / "medallion_pipeline" / "transformations"
)


def test_split_ends_at_the_label_maturity_cutoff():
    boundaries = split_boundaries(datetime(2027, 1, 1, 0, 30))

    assert boundaries == (
        datetime(2026, 5, 1),
        datetime(2026, 8, 1),
        datetime(2026, 11, 1),
    )


def test_both_classes_weigh_the_same():
    counts = {True: 10, False: 990}

    weights = class_weights(counts)

    assert weights[True] * counts[True] == pytest.approx(weights[False] * counts[False])


@pytest.mark.parametrize("counts", [{False: 990}, {True: 10, False: 980, None: 10}])
def test_class_weights_need_both_classes_and_labels(counts):
    with pytest.raises(ValueError):
        class_weights(counts)


def test_threshold_metrics_flag_only_above_the_threshold():
    precision, recall, _ = threshold_metrics(np.array([1, 0]), np.array([0.5, 0.5]))

    at_half = int(np.argmin(np.abs(THRESHOLD_GRID - 0.5)))
    assert (precision[at_half], recall[at_half]) == (0.0, 0.0)


def test_threshold_metrics_count_the_fraud_class():
    y_true = np.array([1, 1, 0, 0])
    y_prob = np.array([0.9, 0.4, 0.6, 0.1])

    precision, recall, f1 = threshold_metrics(y_true, y_prob)

    at_half = int(np.argmin(np.abs(THRESHOLD_GRID - 0.5)))
    assert (precision[at_half], recall[at_half]) == (0.5, 0.5)
    assert f1[at_half] == pytest.approx(0.5)


def test_best_threshold_separates_the_classes():
    threshold, f1 = find_best_threshold(np.array([1, 0, 0]), np.array([0.8, 0.3, 0.2]))

    assert 0.3 <= threshold < 0.8
    assert f1 == 1.0


def test_feature_lists_do_not_overlap():
    lists = [IMPUTED_FEATURES, NON_NULL_FEATURES, CATEGORICAL_FEATURES]
    features = [feature for feature_list in lists for feature in feature_list]

    assert len(features) == len(set(features))
    assert set(ENGINEERED_FEATURES) <= set(features)


def test_input_columns_are_in_the_training_set():
    """Every input column comes from the spine or a gold feature table."""
    gold_sources = [
        "03_gold_customer_profile.py",
        "03_gold_customer_aggregations.py",
    ]
    gold_source = "".join(
        (TRANSFORMATIONS_FOLDER / name).read_text() for name in gold_sources
    )

    for column in INPUT_COLUMNS:
        assert column in TRANSACTION_SCHEMA or f"{column} " in gold_source, column


def test_excluded_features_leave_the_model():
    imputed, non_null, categorical = select_features(("transaction_hour", "age"))

    assert "age" not in imputed
    assert "transaction_hour" not in categorical
    assert non_null == NON_NULL_FEATURES


def test_excluding_an_unknown_feature_fails():
    with pytest.raises(ValueError, match="gender"):
        select_features(("gender",))


def test_nulls_become_a_category():
    statement = categorical_statement(["three_ds_result"])

    assert (
        f"COALESCE(CAST(three_ds_result AS STRING), '{MISSING_CATEGORY}') "
        "AS three_ds_result_str" in statement
    )


def test_non_null_aggregations_are_computed():
    """A renamed aggregation would stop the assembler, so the list must follow."""
    source = inspect.getsource(compute_aggregations)

    for column in NON_NULL_AGGREGATIONS:
        assert f'"{column}"' in source


def _fairness_scores():
    return pd.DataFrame(
        {
            "age_group": ["young", "young", "young", "senior", "senior", None],
            "is_fraud": [1, 0, 0, 1, 0, 1],
            "prediction": [1, 1, 0, 0, 0, 1],
        }
    )


def test_fairness_is_measured_by_group_without_missing_groups():
    by_group = fairness_by_group(measure_fairness(_fairness_scores(), "age_group"))

    assert sorted(by_group.index) == ["senior", "young"]
    assert by_group["rows"].dtype.kind == by_group["frauds"].dtype.kind == "i"
    assert (by_group.loc["young", "rows"], by_group.loc["young", "frauds"]) == (3, 1)
    assert by_group.loc["young", "predictive_equality"] == pytest.approx(0.5)


def test_precision_without_flagged_transactions_is_nan():
    by_group = fairness_by_group(measure_fairness(_fairness_scores(), "age_group"))

    assert np.isnan(by_group.loc["senior", "predictive_parity"])


def test_gaps_cover_only_the_fairness_metrics():
    gaps = fairness_gaps(measure_fairness(_fairness_scores(), "age_group"))

    assert set(gaps) == set(FAIRNESS_METRICS)
    assert gaps["equal_opportunity"] == 1.0


def test_comparison_takes_the_whole_test_window_without_overlap():
    test_start = datetime(2026, 11, 1)

    assert comparison_start(test_start, datetime(2027, 1, 1, 0, 30)) == test_start


def test_comparison_skips_the_test_data_the_champion_was_trained_on():
    """The champion of the example was trained on every transaction before November."""
    start = comparison_start(datetime(2026, 10, 1), datetime(2027, 1, 1, 0, 30))

    assert start == datetime(2026, 11, 1)


def test_candidate_below_the_minimum_is_rejected_even_without_champion():
    decision = decide_promotion(MIN_TEST_AUC_PR - 0.01, None)

    assert not decision.should_promote


def test_first_candidate_above_the_minimum_is_promoted():
    decision = decide_promotion(MIN_TEST_AUC_PR, None)

    assert decision.should_promote


@pytest.mark.parametrize(
    ("gain", "should_promote"),
    [(-0.125, False), (0.0, False), (MIN_AUC_PR_IMPROVEMENT + 0.125, True)],
)
def test_candidate_must_beat_the_champion(gain, should_promote):
    comparison = ChampionComparison(
        transactions=100_000,
        frauds=MIN_COMPARISON_FRAUDS,
        candidate_auc_pr=0.5 + gain,
        champion_auc_pr=0.5,
    )

    decision = decide_promotion(MIN_TEST_AUC_PR, comparison)

    assert decision.should_promote == should_promote


def test_too_few_comparison_frauds_leave_only_the_minimum():
    frauds = MIN_COMPARISON_FRAUDS - 1
    comparison = ChampionComparison(transactions=100_000, frauds=frauds)

    decision = decide_promotion(MIN_TEST_AUC_PR, comparison)

    assert not has_enough_frauds(frauds)
    assert decision.should_promote


def test_candidate_without_newer_data_than_the_champion_is_rejected():
    """Retraining on the same data must not replace the champion every time."""
    comparison = ChampionComparison(transactions=0, frauds=0)

    decision = decide_promotion(1.0, comparison)

    assert not decision.should_promote


def test_a_comparison_without_auc_pr_fails():
    comparison = ChampionComparison(transactions=100_000, frauds=MIN_COMPARISON_FRAUDS)

    with pytest.raises(ValueError, match="lacks an AUC-PR"):
        decide_promotion(MIN_TEST_AUC_PR, comparison)


def _diagnostic_scores():
    return pd.DataFrame(
        {
            "is_fraud": [1, 0, 0, 1, 0, 0],
            "fraud_probability": [0.9, 0.2, 0.6, 0.7, 0.1, 0.3],
            "prediction": [1, 0, 1, 1, 0, 0],
        }
    )


def test_diagnostic_figures_have_stable_names():
    """The names become artifact paths, so runs of every phase can be compared."""
    figures = build_diagnostic_figures(
        _diagnostic_scores(),
        {"auc_pr": 0.8, "auc_roc": 0.9},
        [0.5, -0.25],
        ["amount", "hour"],
    )

    assert set(figures) == {
        "pr_curve",
        "roc_curve",
        "confusion_matrix",
        "calibration_curve",
        "threshold_sweep",
        "coefficients",
    }


def test_diagnostic_reports_have_stable_names():
    reports = build_diagnostic_reports(
        _diagnostic_scores(), [0.5, -0.25], ["amount", "hour"]
    )

    assert set(reports) == {"classification_report.txt", "coefficients.csv"}
    assert reports["coefficients.csv"].splitlines()[1] == "amount,0.5"


def test_fairness_summary_has_a_gap_per_metric_and_attribute():
    scores = _fairness_scores().assign(income_group="low")

    tables, gaps = summarize_fairness(scores)

    assert set(tables) == set(FAIRNESS_ATTRIBUTES)
    assert set(gaps) == {
        f"{metric}_gap_{attribute}"
        for metric in FAIRNESS_METRICS
        for attribute in FAIRNESS_ATTRIBUTES
    }


def test_params_are_rebuilt_from_the_logged_params():
    """MLflow keeps params as strings, so each type must come back."""
    preprocessing = PreprocessingParams(
        scaler_with_mean=True, excluded_features=("transaction_hour",)
    )
    classifier = ClassifierParams(reg_param=0.01, elastic_net_param=0.5)
    params = {
        name: str(value)
        for name, value in (asdict(preprocessing) | asdict(classifier)).items()
    }

    assert parse_logged_params(params) == (preprocessing, classifier)


def test_a_missing_param_is_named():
    params = {name: str(value) for name, value in asdict(PreprocessingParams()).items()}

    with pytest.raises(KeyError, match="reg_param"):
        parse_logged_params(params)


def test_monitored_columns_are_unique():
    """A repeated column would make the monitored tables fail to write."""
    assert len(MONITORED_COLUMNS) == len(set(MONITORED_COLUMNS))


def test_a_tag_of_a_model_version_is_read():
    version = SimpleNamespace(name="fraud_classifier", version="3", tags={"a": "1"})

    assert read_tag(version, "a") == "1"


def test_a_missing_tag_names_the_version_and_the_tag():
    version = SimpleNamespace(name="fraud_classifier", version="3", tags={})

    with pytest.raises(KeyError, match="3 of fraud_classifier .* 'label_horizon'"):
        read_tag(version, "label_horizon")


def test_each_dfs_folder_is_new_and_removed_after_use(tmp_path):
    removed = []

    with temporary_dfs_folder(tmp_path, removed.append) as first:
        assert os.environ[DFS_TMP_VARIABLE] == str(first)
        assert first.parent == tmp_path
    with temporary_dfs_folder(tmp_path, removed.append) as second:
        pass

    assert first != second
    assert removed == [first, second]
    assert DFS_TMP_VARIABLE not in os.environ


def test_the_dfs_folder_is_removed_when_the_block_fails(tmp_path):
    removed = []

    with pytest.raises(RuntimeError), temporary_dfs_folder(tmp_path, removed.append):
        raise RuntimeError

    assert len(removed) == 1
    assert DFS_TMP_VARIABLE not in os.environ


class FakeClock:
    """Clock that only advances when the code under test sleeps."""

    def __init__(self):
        """Starts the clock at zero seconds."""
        self.now = 0.0

    def __call__(self):
        """Returns the seconds slept so far."""
        return self.now

    def sleep(self, seconds):
        """Advances the clock by `seconds` without waiting."""
        self.now += seconds


def test_waiting_stops_when_done():
    clock = FakeClock()
    states = iter(["running", "running", "done"])

    state = wait_until(
        lambda: next(states),
        lambda state: state == "done",
        timedelta(minutes=1),
        timedelta(seconds=10),
        sleep=clock.sleep,
        clock=clock,
    )

    assert state == "done"
    assert clock.now == 20


def test_waiting_fails_after_the_timeout():
    clock = FakeClock()

    with pytest.raises(TimeoutError):
        wait_until(
            lambda: "running",
            lambda state: state == "done",
            timedelta(minutes=1),
            timedelta(seconds=10),
            sleep=clock.sleep,
            clock=clock,
        )

    assert clock.now == 60


def test_monitoring_window_ends_at_the_label_maturity_cutoff():
    horizon = datetime(2027, 6, 1, 12, 0)
    *_, cutoff = split_boundaries(horizon)

    start, end = monitoring_window(horizon)

    assert end == cutoff
    assert start < end


def test_too_few_frauds_never_judge_the_champion():
    decision = decide_degradation(MIN_MONITORING_FRAUDS - 1, None)

    assert not decision.is_degraded


@pytest.mark.parametrize(
    ("gap", "is_degraded"), [(-0.01, True), (0.0, False), (0.01, False)]
)
def test_champion_degrades_below_the_minimum_auc_pr(gap, is_degraded):
    decision = decide_degradation(MIN_MONITORING_FRAUDS, MIN_TEST_AUC_PR + gap)

    assert decision.is_degraded == is_degraded


def test_enough_frauds_without_auc_pr_fail():
    with pytest.raises(ValueError, match="no AUC-PR"):
        decide_degradation(MIN_MONITORING_FRAUDS, None)


def test_a_healthy_champion_never_triggers_a_retraining():
    horizon = datetime(2027, 6, 1)

    decision = decide_retraining(False, horizon, horizon - timedelta(days=365))

    assert not decision.should_retrain


@pytest.mark.parametrize(
    ("days", "should_retrain"), [(-1, False), (0, True), (1, True)]
)
def test_a_degraded_champion_retrains_once_the_interval_has_passed(
    days, should_retrain
):
    newest = datetime(2027, 1, 15)
    horizon = (
        newest
        + relativedelta(months=MIN_RETRAINING_INTERVAL_MONTHS)
        + timedelta(days=days)
    )

    decision = decide_retraining(True, horizon, newest)

    assert decision.should_retrain == should_retrain
