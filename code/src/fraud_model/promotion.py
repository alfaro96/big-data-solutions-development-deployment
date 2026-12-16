"""Rule that decides whether the retrained candidate replaces the champion."""

from dataclasses import dataclass
from datetime import datetime

from settings import MIN_AUC_PR_IMPROVEMENT, MIN_COMPARISON_FRAUDS, MIN_TEST_AUC_PR
from splits import split_boundaries


@dataclass(frozen=True)
class ChampionComparison:
    """Test data that the champion was not trained on, and how both models score it.

    `transactions` and `frauds` count that data. The AUC-PR of the two models is
    `None` when the data has too few frauds to compare them
    (`has_enough_frauds`).
    """

    transactions: int
    frauds: int
    candidate_auc_pr: float | None = None
    champion_auc_pr: float | None = None


@dataclass(frozen=True)
class PromotionDecision:
    """Whether the candidate replaces the champion, and why."""

    should_promote: bool
    reason: str


def comparison_start(
    test_start: datetime, champion_label_horizon: datetime
) -> datetime:
    """Returns where the test data that the champion was not trained on starts.

    The champion is retrained on every transaction before the label maturity
    cutoff of its `label_horizon`, so the comparison takes the test transactions
    from that cutoff on. When retraining runs every `TEST_WINDOW_MONTHS`, the
    cutoff is never after `test_start` and the whole test window counts.
    """
    *_, champion_cutoff = split_boundaries(champion_label_horizon)
    return max(test_start, champion_cutoff)


def has_enough_frauds(frauds: int) -> bool:
    """Tells whether data with `frauds` confirmed frauds can compare two AUC-PR.

    With fewer than `MIN_COMPARISON_FRAUDS`, the difference between the AUC-PR
    of two models is mostly noise.
    """
    return frauds >= MIN_COMPARISON_FRAUDS


def decide_promotion(
    candidate_test_auc_pr: float, comparison: ChampionComparison | None
) -> PromotionDecision:
    """Decides whether the retrained candidate becomes the champion.

    The candidate always needs `MIN_TEST_AUC_PR` on the whole test window.
    `comparison` is `None` when there is no champion yet, and then that minimum
    is enough. A champion trained on all the test data of the candidate is not
    replaced, because the candidate brings no newer data. Otherwise the
    candidate must beat the champion by more than `MIN_AUC_PR_IMPROVEMENT`,
    unless the comparison has too few frauds to tell them apart.
    """
    if candidate_test_auc_pr < MIN_TEST_AUC_PR:
        return PromotionDecision(
            False,
            f"Test AUC-PR {candidate_test_auc_pr:.4f} is below the minimum of "
            f"{MIN_TEST_AUC_PR:.4f}.",
        )
    if comparison is None:
        return PromotionDecision(
            True, "There is no champion and the test AUC-PR reaches the minimum."
        )
    if comparison.transactions == 0:
        return PromotionDecision(
            False,
            "The champion was trained on all the test data of the candidate, so "
            "the candidate brings no newer data.",
        )
    if not has_enough_frauds(comparison.frauds):
        return PromotionDecision(
            True,
            f"The test data unseen by the champion has {comparison.frauds} frauds, "
            f"fewer than {MIN_COMPARISON_FRAUDS}, so only the minimum test AUC-PR "
            f"decides.",
        )
    if comparison.candidate_auc_pr is None or comparison.champion_auc_pr is None:
        msg = f"The comparison has enough frauds but lacks an AUC-PR: {comparison}"
        raise ValueError(msg)
    improvement = comparison.candidate_auc_pr - comparison.champion_auc_pr
    if improvement <= MIN_AUC_PR_IMPROVEMENT:
        return PromotionDecision(
            False,
            f"Candidate AUC-PR {comparison.candidate_auc_pr:.4f} does not beat the "
            f"champion AUC-PR {comparison.champion_auc_pr:.4f}.",
        )
    return PromotionDecision(
        True,
        f"Candidate AUC-PR {comparison.candidate_auc_pr:.4f} beats the champion "
        f"AUC-PR {comparison.champion_auc_pr:.4f}.",
    )
