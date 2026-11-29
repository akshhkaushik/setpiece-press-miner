"""Explicit k selection and density-method comparison, using observed features only."""

import json
import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.cluster import HDBSCAN, KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import OneHotEncoder
from threadpoolctl import threadpool_limits

from spm.config import (
    GEOMETRY_FEATURE_WEIGHT,
    KMEANS_K_MAX,
    KMEANS_MAX_ITER,
    KMEANS_N_INIT,
    MIN_ROUTINE_SIZE,
    MIN_SILHOUETTE,
    PITCH_LENGTH,
    PITCH_WIDTH,
    RANDOM_SEED,
    ROUTINE_SIZE_SENSITIVITY,
    SILHOUETTE_SAMPLE_MAX,
)
from spm.setpieces.features import CATEGORICAL_CLUSTER_FEATURES, NUMERIC_CLUSTER_FEATURES


@dataclass
class ClusterFit:
    """Fitted local hypotheses and complete diagnostics; parameters are not new events."""

    labels: np.ndarray
    density_labels: np.ndarray
    matrix: np.ndarray
    selection: dict
    candidates: list[dict]
    sensitivity: list[dict]
    examples: dict[int, str]
    estimator: KMeans | None = None
    encoder: OneHotEncoder | None = None
    label_mapping: dict[int, int] = field(default_factory=dict)

    def predict_kmeans(self, frame: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
        """Assign real held-out rows using training-only categories and fitted centres.

        A new categorical level is explicitly unclassified, never silently
        zero-encoded. This transfers a delivery codebook, not an outcome model.
        """
        labels = np.full(len(frame), -1, dtype=int)
        reasons = np.full(len(frame), "INELIGIBLE_GEOMETRY", dtype=object)
        if self.estimator is None or self.encoder is None:
            reasons[:] = "NO_FITTED_TRAINING_CODEBOOK"
            return labels, reasons
        known = frame.cluster_eligible.to_numpy().copy()
        for column, categories in zip(
            CATEGORICAL_CLUSTER_FEATURES, self.encoder.categories_, strict=True
        ):
            known &= frame[column].isin(categories).to_numpy()
        reasons[frame.cluster_eligible.to_numpy() & ~known] = "UNSEEN_TRAINING_CATEGORY"
        if known.any():
            part = frame.loc[known]
            scales = np.array(
                [
                    PITCH_LENGTH,
                    PITCH_WIDTH,
                    PITCH_LENGTH,
                    PITCH_WIDTH,
                    math.hypot(PITCH_LENGTH, PITCH_WIDTH),
                ]
            )
            numeric = part[list(NUMERIC_CLUSTER_FEATURES)].to_numpy(float) / scales
            numeric *= self.selection["geometry_weight"]
            matrix = np.column_stack(
                [numeric, self.encoder.transform(part[list(CATEGORICAL_CLUSTER_FEATURES)])]
            )
            raw = self.estimator.predict(matrix)
            labels[known] = [self.label_mapping.get(int(v), -1) for v in raw]
            reasons[known] = "TRAINING_ONLY_KMEANS_CODEBOOK"
        return labels, reasons


def _canonical_labels(labels: np.ndarray, frame: pd.DataFrame, minimum: int) -> np.ndarray:
    """Name retained clusters deterministically; small/noise groups remain unclassified."""
    summaries = []
    for label in sorted(set(labels) - {-1}):
        indices = np.flatnonzero(labels == label)
        if len(indices) >= minimum:
            part = frame.iloc[indices]
            summaries.append(
                (
                    float(part.canonical_end_x.median()),
                    float(part.canonical_end_y.median()),
                    int(label),
                )
            )
    mapping = {label: i for i, (_, _, label) in enumerate(sorted(summaries))}
    return np.array([mapping.get(int(label), -1) for label in labels], dtype=int)


def fit_routines(
    frame: pd.DataFrame,
    *,
    density: bool = True,
    geometry_weight: float = GEOMETRY_FEATURE_WEIGHT,
    size_sensitivity: bool = True,
) -> ClusterFit:
    """Fit all eligible deliveries; outcomes never enter the design matrix.

    Silhouette assessment may inspect a seeded subset of at most 500 observed
    rows; every eligible real row participates in fitting. No rows are generated.
    """
    eligible = frame.loc[frame.cluster_eligible].reset_index(drop=True)
    n = len(eligible)
    if n == 0:
        return ClusterFit(
            np.full(len(frame), -1),
            np.full(len(frame), -1),
            np.empty((0, 0)),
            {
                "k": 0,
                "selection_reason": "NO_ELIGIBLE_OBSERVATIONS",
                "silhouette": math.nan,
                "silhouette_reason": "NOT_ESTIMABLE",
                "eligible_n": 0,
            },
            [],
            [],
            {},
        )
    if not math.isfinite(geometry_weight) or geometry_weight <= 0:
        raise ValueError("geometry_weight must be finite and positive")
    scales = np.array(
        [
            PITCH_LENGTH,
            PITCH_WIDTH,
            PITCH_LENGTH,
            PITCH_WIDTH,
            math.hypot(PITCH_LENGTH, PITCH_WIDTH),
        ]
    )
    numeric = eligible[list(NUMERIC_CLUSTER_FEATURES)].to_numpy(float) / scales * geometry_weight
    encoder = OneHotEncoder(sparse_output=False, handle_unknown="error")
    categories = encoder.fit_transform(eligible[list(CATEGORICAL_CLUSTER_FEATURES)])
    matrix = np.column_stack([numeric, categories])
    feature_names = [f"fixed_pitch_scale__{name}" for name in NUMERIC_CLUSTER_FEATURES]
    feature_names += encoder.get_feature_names_out(list(CATEGORICAL_CLUSTER_FEATURES)).tolist()
    unique = len(np.unique(matrix, axis=0))
    candidates: list[dict] = []
    fitted: dict[int, KMeans] = {}
    with threadpool_limits(limits=1):
        for k in range(2, min(KMEANS_K_MAX, n // MIN_ROUTINE_SIZE, unique) + 1):
            model = KMeans(
                n_clusters=k,
                n_init=KMEANS_N_INIT,
                max_iter=KMEANS_MAX_ITER,
                random_state=RANDOM_SEED,
            ).fit(matrix)
            fitted[k] = model
            rng = np.random.default_rng(RANDOM_SEED)
            selected = [
                int(rng.choice(np.flatnonzero(model.labels_ == label))) for label in range(k)
            ]
            remaining = np.setdiff1d(np.arange(n), selected)
            extra = rng.choice(remaining, size=min(n, SILHOUETTE_SAMPLE_MAX) - k, replace=False)
            sampled = np.sort(np.r_[selected, extra].astype(int))
            score = silhouette_score(matrix[sampled], model.labels_[sampled])
            sizes = np.bincount(model.labels_, minlength=k)
            candidates.append(
                {
                    "k": k,
                    "silhouette": float(score),
                    "silhouette_n": min(n, SILHOUETTE_SAMPLE_MAX),
                    "min_cluster_n": int(sizes.min()),
                    "all_clusters_meet_minimum": bool(sizes.min() >= MIN_ROUTINE_SIZE),
                    "silhouette_sample_event_ids": json.dumps(
                        eligible.iloc[sampled].restart_event_id.tolist()
                    ),
                    "silhouette_sampling": "SEEDED_REAL_ROWS_INCLUDE_EACH_FITTED_CLUSTER",
                    "inertia": float(model.inertia_),
                    "iterations": int(model.n_iter_),
                }
            )
        allowed = [candidate for candidate in candidates if candidate["all_clusters_meet_minimum"]]
        best = max(allowed, key=lambda row: (row["silhouette"], -row["k"])) if allowed else None
        if best is not None and best["silhouette"] >= MIN_SILHOUETTE:
            k, score, reason = (
                best["k"],
                best["silhouette"],
                "BEST_SILHOUETTE_AMONG_MINIMUM_SIZE_CANDIDATES",
            )
            raw_labels = fitted[k].labels_
        else:
            k, score, reason = (
                1,
                math.nan,
                "NO_SUPPORTED_SPLIT_SINGLE_BROAD_FAMILY_NOT_VERIFIED_ROUTINE",
            )
            raw_labels = np.zeros(n, dtype=int)
            fitted[1] = KMeans(
                n_clusters=1,
                n_init=KMEANS_N_INIT,
                max_iter=KMEANS_MAX_ITER,
                random_state=RANDOM_SEED,
            ).fit(matrix)
        labels = _canonical_labels(raw_labels, eligible, MIN_ROUTINE_SIZE)
        density_raw = (
            HDBSCAN(
                min_cluster_size=MIN_ROUTINE_SIZE,
                min_samples=MIN_ROUTINE_SIZE,
                allow_single_cluster=False,
                n_jobs=1,
            ).fit_predict(matrix)
            if density and n >= MIN_ROUTINE_SIZE
            else np.full(n, -1)
        )
        density_labels = _canonical_labels(density_raw, eligible, MIN_ROUTINE_SIZE)
        sensitivity = []
        for minimum in ROUTINE_SIZE_SENSITIVITY if size_sensitivity else ():
            km = _canonical_labels(raw_labels, eligible, minimum)
            hd = (
                HDBSCAN(
                    min_cluster_size=minimum,
                    min_samples=MIN_ROUTINE_SIZE,
                    allow_single_cluster=False,
                    n_jobs=1,
                ).fit_predict(matrix)
                if density and n >= MIN_ROUTINE_SIZE
                else np.full(n, -1)
            )
            hd = _canonical_labels(hd, eligible, minimum)
            sensitivity.append(
                {
                    "minimum_size": minimum,
                    "kmeans_assigned": int((km >= 0).sum()),
                    "kmeans_families": len(set(km) - {-1}),
                    "hdbscan_assigned": int((hd >= 0).sum()),
                    "hdbscan_families": len(set(hd) - {-1}),
                }
            )
    comparable = n >= MIN_ROUTINE_SIZE and (len(set(labels)) > 1 or len(set(density_labels)) > 1)
    ari = adjusted_rand_score(labels, density_labels) if comparable and density else math.nan
    common = (labels >= 0) & (density_labels >= 0)
    common_ok = (
        common.sum() >= MIN_ROUTINE_SIZE
        and len(set(labels[common])) > 1
        and len(set(density_labels[common])) > 1
    )
    ari_common = (
        adjusted_rand_score(labels[common], density_labels[common]) if common_ok else math.nan
    )
    full, full_density = np.full(len(frame), -1), np.full(len(frame), -1)
    positions = np.flatnonzero(frame.cluster_eligible.to_numpy())
    full[positions], full_density[positions] = labels, density_labels
    examples = {}
    for label in sorted(set(labels) - {-1}):
        indices = np.flatnonzero(labels == label)
        centre = matrix[indices].mean(axis=0)
        actual = indices[np.argmin(np.square(matrix[indices] - centre).sum(axis=1))]
        examples[int(label)] = str(eligible.iloc[actual].restart_event_id)
    selection = {
        "k": k,
        "selection_reason": reason,
        "k_at_search_cap": k == KMEANS_K_MAX,
        "k_search_cap_reason": "CANDIDATE_COUNT_NOT_GLOBAL_OPTIMUM"
        if k == KMEANS_K_MAX
        else "WITHIN_SEARCH_RANGE",
        "silhouette": score,
        "silhouette_reason": "OBSERVED_SCORE" if math.isfinite(score) else "NO_SUPPORTED_SPLIT",
        "eligible_n": n,
        "total_n": len(frame),
        "missing_core_n": int(
            (~np.isfinite(frame[list(NUMERIC_CLUSTER_FEATURES)]).all(axis=1)).sum()
        ),
        "atypical_origin_n": int((~frame.origin_eligible).sum()),
        "adjusted_rand_all": ari,
        "adjusted_rand_common": ari_common,
        "agreement_reason": "COMPARE_PARTITIONS_NOT_PROOF_OF_ROUTINES"
        if comparable
        else "NO_COMPARABLE_SPLIT",
        "common_assigned_n": int(common.sum()),
        "hdbscan_noise_n": int((density_labels < 0).sum()) if density else math.nan,
        "hdbscan_families": len(set(density_labels) - {-1}) if density else math.nan,
        "density_method_status": "FITTED_FOR_METHOD_COMPARISON"
        if density
        else "NOT_RUN_REFERENCE_CODEBOOK_ONLY",
        "matrix_features": json.dumps(feature_names),
        "geometry_weight": geometry_weight,
        "geometry_scaling": "FIXED_PITCH_DIMENSIONS_NOT_NEAR_CONSTANT_STANDARD_DEVIATION",
        "status": "HYPOTHESES_NOT_OBSERVED_OFF_BALL_ROUTINES",
    }
    mapping = {int(raw): int(label) for raw, label in zip(raw_labels, labels, strict=True)}
    return ClusterFit(
        full,
        full_density,
        matrix,
        selection,
        candidates,
        sensitivity,
        examples,
        fitted[k],
        encoder,
        mapping,
    )
