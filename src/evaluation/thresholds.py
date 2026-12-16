"""Deterministic validation-only threshold selection policies (Phase 3 Section 7)."""

from __future__ import annotations

from typing import Any

import numpy as np

from src.evaluation.metrics import compute_classification_metrics

DEFAULT_THRESHOLD_GRID: tuple[float, ...] = tuple(
    float(round(x, 2)) for x in np.arange(0.01, 1.00, 0.01)
)
TIE_EPS = 1e-12


def _quantize(value: float) -> int:
    """Quantize metric to 1e-12 precision so equal-objective ties resolve cleanly."""
    return round(value / TIE_EPS)


def select_f1_threshold(
    y_val: np.ndarray | list[int],
    y_prob_val: np.ndarray | list[float],
    threshold_grid: tuple[float, ...] = DEFAULT_THRESHOLD_GRID,
) -> dict[str, Any]:
    """Select tau_F1 maximizing validation F1 with deterministic tie-breaking.

    Tie-breaking order (Section 7 of reports/phase3_modeling_protocol.md):
    1. Higher validation F1.
    2. Higher validation Recall.
    3. Largest threshold tau.
    """
    candidates: list[dict[str, Any]] = []
    for tau in threshold_grid:
        m = compute_classification_metrics(y_val, y_prob_val, tau)
        if m["f1"] is not None and m["recall"] is not None:
            candidates.append(m)

    if not candidates:
        raise ValueError("Cannot select F1 threshold: F1 or Recall is undefined across all thresholds.")

    best = max(
        candidates,
        key=lambda m: (_quantize(m["f1"]), _quantize(m["recall"]), float(m["threshold"])),
    )
    return {
        "policy": "tau_f1",
        "threshold": float(best["threshold"]),
        "metrics": best,
    }


def select_screening_threshold(
    y_val: np.ndarray | list[int],
    y_prob_val: np.ndarray | list[float],
    min_recall: float = 0.75,
    threshold_grid: tuple[float, ...] = DEFAULT_THRESHOLD_GRID,
) -> dict[str, Any]:
    """Select tau_screen maximizing validation Specificity subject to Recall >= min_recall.

    Tie-breaking order (Section 7 of reports/phase3_modeling_protocol.md):
    1. Higher validation Specificity within feasible set {Recall >= min_recall}.
    2. Higher validation Recall.
    3. Largest threshold tau.

    If no threshold achieves Recall >= min_recall, selects the threshold maximizing
    (Recall, Specificity, tau) and records feasible_recall_target=False, fallback_applied=True.
    """
    all_valid: list[dict[str, Any]] = []
    for tau in threshold_grid:
        m = compute_classification_metrics(y_val, y_prob_val, tau)
        if m["recall"] is not None and m["specificity"] is not None:
            all_valid.append(m)

    if not all_valid:
        raise ValueError(
            "Cannot select screening threshold: Recall or Specificity is undefined across all thresholds."
        )

    feasible = [m for m in all_valid if m["recall"] >= min_recall - TIE_EPS]
    if feasible:
        best = max(
            feasible,
            key=lambda m: (
                _quantize(m["specificity"]),
                _quantize(m["recall"]),
                float(m["threshold"]),
            ),
        )
        feasible_flag = True
        fallback_applied = False
    else:
        best = max(
            all_valid,
            key=lambda m: (
                _quantize(m["recall"]),
                _quantize(m["specificity"]),
                float(m["threshold"]),
            ),
        )
        feasible_flag = False
        fallback_applied = True

    return {
        "policy": "tau_screen",
        "min_recall_target": float(min_recall),
        "threshold": float(best["threshold"]),
        "feasible_recall_target": feasible_flag,
        "fallback_applied": fallback_applied,
        "metrics": best,
    }


def select_validation_thresholds(
    y_val: np.ndarray | list[int],
    y_prob_val: np.ndarray | list[float],
    min_recall: float = 0.75,
    threshold_grid: tuple[float, ...] = DEFAULT_THRESHOLD_GRID,
) -> dict[str, Any]:
    """Compute both tau_F1 and tau_screen exclusively from validation probabilities."""
    f1_res = select_f1_threshold(y_val, y_prob_val, threshold_grid=threshold_grid)
    screen_res = select_screening_threshold(
        y_val, y_prob_val, min_recall=min_recall, threshold_grid=threshold_grid
    )
    return {
        "tau_f1": f1_res,
        "tau_screen": screen_res,
        "thresholds_map": {
            "tau_f1": float(f1_res["threshold"]),
            "tau_screen": float(screen_res["threshold"]),
            "ref_0.50": 0.50,
        },
    }
