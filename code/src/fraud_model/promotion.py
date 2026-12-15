"""Rule that decides whether the candidate model replaces the champion."""

from dataclasses import dataclass
from datetime import datetime

from settings import MIN_AUC_PR_IMPROVEMENT, MIN_COMPARISON_FRAUDS, MIN_TEST_AUC_PR
from splits import split_boundaries


@dataclass(frozen=True)
class ChampionComparison:
    """AUC-PR of the candidate and the champion on test data neither was trained on.

    `frauds` is the number of confirmed frauds in that data, which tells how
    reliable the two AUC-PR values are.
    """

    candidate_auc_pr: float
    champion_auc_pr: float
    frauds: int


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


def decide_promotion(
    candidate_test_auc_pr: float, comparison: ChampionComparison | None
) -> PromotionDecision:
    """Decides whether the candidate becomes the champion.

    The candidate always needs `MIN_TEST_AUC_PR` on the whole test window.
    `comparison` is `None` when there is no champion yet, and then that minimum
    is enough. Otherwise the candidate must beat the champion by more than
    `MIN_AUC_PR_IMPROVEMENT`, unless the comparison has fewer than
    `MIN_COMPARISON_FRAUDS` frauds to tell them apart.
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
    if comparison.frauds < MIN_COMPARISON_FRAUDS:
        return PromotionDecision(
            True,
            f"The test data unseen by the champion has {comparison.frauds} frauds, "
            f"fewer than {MIN_COMPARISON_FRAUDS}, so only the minimum test AUC-PR "
            f"decides.",
        )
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
