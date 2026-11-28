"""Match-block intervals over real observed events, with explicit eligibility."""

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from spm.config import (
    BOOTSTRAP_REPLICATES,
    EXPLORATORY_FDR,
    INTERVAL_LEVEL,
    MEDIUM_SAMPLE_EVENTS,
    MEDIUM_SAMPLE_MATCHES,
    MIN_BOOTSTRAP_VALID_FRACTION,
    MIN_PATTERN_MATCHES,
    RANDOM_SEED,
)


@dataclass
class RatioResult:
    """Point estimate, conditional match-bootstrap interval and supporting sample."""

    estimate: float
    ci_low: float
    ci_high: float
    ci_reason: str
    n: int
    n_matches: int
    numerator: float
    denominator: float
    valid_bootstrap: int
    confidence: str

    def columns(self) -> dict:
        """Return serialisable statistical columns, leaving missing bounds explicit."""
        return vars(self).copy()


class MatchBootstrap:
    """Resample observed match blocks; never generate or impute football events."""

    def __init__(
        self,
        match_ids: list[int],
        *,
        seed: int = RANDOM_SEED,
        replicates: int = BOOTSTRAP_REPLICATES,
    ) -> None:
        self.match_ids = sorted(set(match_ids))
        if not self.match_ids or replicates < 1:
            raise ValueError("Bootstrap requires actual match IDs and positive replicates")
        self.positions = {mid: i for i, mid in enumerate(self.match_ids)}
        self.replicates = replicates
        rng = np.random.default_rng(seed)
        self.weights = rng.multinomial(
            len(self.match_ids),
            np.full(len(self.match_ids), 1 / len(self.match_ids)),
            size=replicates,
        ).astype(float)

    def vector(self, frame: pd.DataFrame, values: np.ndarray) -> np.ndarray:
        """Sum real row contributions within each recorded match."""
        result = np.zeros(len(self.match_ids))
        indices = np.array([self.positions[int(mid)] for mid in frame.match_id], dtype=int)
        np.add.at(result, indices, values)
        return result

    def distribution(
        self, frame: pd.DataFrame, numerator: np.ndarray, denominator: np.ndarray
    ) -> tuple[np.ndarray, float, float]:
        """Return bootstrap ratios and observed totals; all inputs remain observed."""
        if (
            not np.isfinite(numerator).all()
            or not np.isfinite(denominator).all()
            or np.any(np.asarray(denominator) < 0)
        ):
            raise ValueError("Eligibility must explicitly exclude missing/nonfinite contributions")
        num = self.vector(frame, np.asarray(numerator, dtype=float))
        den = self.vector(frame, np.asarray(denominator, dtype=float))
        draws_den = self.weights @ den
        draws = np.divide(
            self.weights @ num, draws_den, out=np.full(self.replicates, np.nan), where=draws_den > 0
        )
        return draws, float(num.sum()), float(den.sum())

    def ratio(
        self,
        frame: pd.DataFrame,
        numerator: np.ndarray,
        denominator: np.ndarray,
        *,
        n: int | None = None,
        evidence_matches: int | None = None,
    ) -> RatioResult:
        """Estimate a rate or mean, retaining invalid-denominator uncertainty."""
        draws, num, den = self.distribution(frame, numerator, denominator)
        eligible = np.asarray(denominator) > 0
        sample_n = int(eligible.sum()) if n is None else n
        matches = (
            int(frame.loc[eligible, "match_id"].nunique())
            if evidence_matches is None
            else evidence_matches
        )
        valid = int(np.isfinite(draws).sum())
        reason = "MATCH_BLOCK_BOOTSTRAP_CONDITIONAL_ON_DEFINITION"
        low = high = math.nan
        if den <= 0:
            reason = "NO_ELIGIBLE_DENOMINATOR"
        elif matches < MIN_PATTERN_MATCHES:
            reason = "TOO_FEW_MATCHES_FOR_RELIABLE_INTERVAL"
        elif valid < self.replicates * MIN_BOOTSTRAP_VALID_FRACTION:
            reason = "INSUFFICIENT_VALID_BOOTSTRAP_DRAWS"
        else:
            alpha = (1 - INTERVAL_LEVEL) / 2
            low, high = np.nanquantile(draws, [alpha, 1 - alpha]).tolist()
            if low == high:
                reason = "DEGENERATE_OBSERVED_BOOTSTRAP_CANNOT_BOUND_UNSEEN_EVENTS"
        nonzero = (np.asarray(numerator) != 0) & eligible
        nonzero_matches = int(frame.loc[nonzero, "match_id"].nunique())
        confidence = (
            "Medium"
            if sample_n >= MEDIUM_SAMPLE_EVENTS
            and matches >= MEDIUM_SAMPLE_MATCHES
            and math.isfinite(low)
            and low < high
            and nonzero_matches >= MIN_PATTERN_MATCHES
            else "Low"
        )
        return RatioResult(
            num / den if den > 0 else math.nan,
            low,
            high,
            reason,
            sample_n,
            matches,
            num,
            den,
            valid,
            confidence,
        )

    def comparison(
        self,
        frame: pd.DataFrame,
        numerator: np.ndarray,
        denominator: np.ndarray,
        team_mask: np.ndarray,
    ) -> dict:
        """Paired season-match bootstrap for team minus the other teams' baseline."""
        mask = np.asarray(team_mask, dtype=bool)
        left = self.ratio(frame, numerator * mask, denominator * mask)
        right = self.ratio(frame, numerator * ~mask, denominator * ~mask)
        left_draws, _, _ = self.distribution(frame, numerator * mask, denominator * mask)
        right_draws, _, _ = self.distribution(frame, numerator * ~mask, denominator * ~mask)
        difference = left.estimate - right.estimate
        draws = left_draws - right_draws
        valid = np.isfinite(draws)
        lo = hi = p = math.nan
        reason = "INSUFFICIENT_MATCH_OR_BOOTSTRAP_SUPPORT"
        if (
            left.n_matches >= MIN_PATTERN_MATCHES
            and right.n_matches >= MIN_PATTERN_MATCHES
            and valid.sum() >= self.replicates * MIN_BOOTSTRAP_VALID_FRACTION
        ):
            alpha = (1 - INTERVAL_LEVEL) / 2
            lo, hi = np.quantile(draws[valid], [alpha, 1 - alpha]).tolist()
            p = (1 + np.count_nonzero(np.abs(draws[valid] - difference) >= abs(difference))) / (
                1 + valid.sum()
            )
            reason = "PAIRED_MATCH_BOOTSTRAP_EXPLORATORY"
        return {
            "estimate": left.estimate,
            "ci_low": left.ci_low,
            "ci_high": left.ci_high,
            "ci_reason": left.ci_reason,
            "n": left.n,
            "n_matches": left.n_matches,
            "baseline": right.estimate,
            "baseline_low": right.ci_low,
            "baseline_high": right.ci_high,
            "baseline_n": right.n,
            "baseline_matches": right.n_matches,
            "difference": difference,
            "difference_low": lo,
            "difference_high": hi,
            "difference_reason": reason,
            "bootstrap_p": p,
            "confidence": left.confidence,
            "nominal_interval_excludes_zero": bool(math.isfinite(lo) and (lo > 0 or hi < 0)),
        }


def control_false_discoveries(
    frame: pd.DataFrame, *, family: str = "comparison_family"
) -> pd.DataFrame:
    """Apply BH to approximate centred-bootstrap p-values, clearly exploratory."""
    result = frame.copy()
    result["bootstrap_q"] = np.nan
    for _, indices in result.groupby(family, sort=True).groups.items():
        part = result.loc[indices, "bootstrap_p"].dropna().sort_values(kind="stable")
        if part.empty:
            continue
        adjusted = np.minimum.accumulate(
            (part.to_numpy() * len(part) / np.arange(1, len(part) + 1))[::-1]
        )[::-1]
        result.loc[part.index, "bootstrap_q"] = np.minimum(adjusted, 1)
    result["unusual_exploratory"] = (
        result.nominal_interval_excludes_zero
        & result.bootstrap_q.le(EXPLORATORY_FDR)
        & result.n.ge(MEDIUM_SAMPLE_EVENTS)
        & result.n_matches.ge(MEDIUM_SAMPLE_MATCHES)
        & result.confidence.eq("Medium")
    )
    result["multiple_comparison_reason"] = "EXPLORATORY_BH_ON_CENTRED_BOOTSTRAP_P_VALUES"
    return result


def attach_outcomes(frame: pd.DataFrame) -> pd.DataFrame:
    """Use all recorded shots; zero xG only for complete observed no-shot chains."""
    import json

    result = frame.copy()
    values, reasons = [], []
    for row in frame.itertuples():
        shots = json.loads(row.shot_xg_values)
        if not row.sequence_complete:
            values.append(math.nan)
            reasons.append("INCOMPLETE_SEQUENCE")
        elif not shots:
            values.append(0.0)
            reasons.append("STRUCTURAL_ZERO_NO_SHOT_OBSERVED")
        elif any(shot["xg"] is None for shot in shots):
            values.append(math.nan)
            reasons.append("MISSING_SHOT_XG")
        else:
            values.append(sum(float(shot["xg"]) for shot in shots))
            reasons.append("SUM_OF_OBSERVED_SOURCE_XG")
    result["sequence_xg"], result["sequence_xg_reason"] = values, reasons
    result["outcome_eligible"] = (
        result.sequence_complete & result.shot_flag.notna() & result.goal_flag.notna()
    )
    result["outcome_eligibility_reason"] = np.where(
        result.outcome_eligible, "COMPLETE_OBSERVED_CHAIN", "INCOMPLETE_OR_MISSING_OUTCOME"
    )
    return result
