"""Classification, ranking, and calibration metrics for imbalanced diabetes status."""

from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    roc_auc_score,
)


def _validate_binary_inputs(
    y_true: np.ndarray | list[int],
    y_prob: np.ndarray | list[float],
) -> tuple[np.ndarray, np.ndarray]:
    """Validate binary ground truth {0, 1} and probability predictions in [0, 1]."""
    yt = np.asarray(y_true)
    yp = np.asarray(y_prob, dtype=np.float64)

    if yt.ndim != 1 or yp.ndim != 1:
        raise ValueError("y_true and y_prob must be 1-dimensional arrays.")
    if len(yt) == 0:
        raise ValueError("y_true and y_prob cannot be empty.")
    if len(yt) != len(yp):
        raise ValueError(f"Length mismatch: len(y_true)={len(yt)} vs len(y_prob)={len(yp)}.")
    if not np.all(np.isfinite(yp)):
        raise ValueError("y_prob contains NaN or infinite values.")
    if np.any((yp < 0.0) | (yp > 1.0)):
        raise ValueError("y_prob values must lie within [0.0, 1.0].")
    unique_labels = set(np.unique(yt).tolist())
    if not unique_labels.issubset({0, 1}):
        raise ValueError(f"y_true must contain only binary labels {{0, 1}}; found {sorted(unique_labels)}.")

    return yt.astype(np.int64), yp


def compute_ranking_and_calibration_metrics(
    y_true: np.ndarray | list[int],
    y_prob: np.ndarray | list[float],
) -> dict[str, Any]:
    """Compute threshold-independent ranking (PR-AUC, ROC-AUC) and Brier score.

    Undefined metrics (e.g., ROC-AUC or PR-AUC on single-class targets) are
    explicitly recorded as ``None`` and listed in ``undefined_metrics``.
    """
    yt, yp = _validate_binary_inputs(y_true, y_prob)
    unique_classes = np.unique(yt)
    undefined: list[str] = []

    if len(unique_classes) < 2:
        pr_auc: float | None = None
        roc_auc: float | None = None
        undefined.extend(["pr_auc", "roc_auc"])
    else:
        pr_auc = float(average_precision_score(yt, yp, pos_label=1))
        roc_auc = float(roc_auc_score(yt, yp))

    brier = float(brier_score_loss(yt, yp, pos_label=1))

    return {
        "pr_auc": pr_auc,
        "roc_auc": roc_auc,
        "brier_score": brier,
        "positive_count": int(yt.sum()),
        "negative_count": int(len(yt) - yt.sum()),
        "prevalence": float(yt.mean()),
        "undefined_metrics": undefined,
    }


def compute_classification_metrics(
    y_true: np.ndarray | list[int],
    y_prob: np.ndarray | list[float],
    threshold: float,
) -> dict[str, Any]:
    """Compute confusion matrix and threshold-dependent metrics at a fixed cutoff.

    Uses positive-class convention ``Diabetes_binary = 1`` (predicted positive when
    ``y_prob >= threshold``). Zero-division metrics are explicitly returned as
    ``None`` and tracked in ``undefined_metrics`` rather than coerced to 0 or 1.
    """
    if not (0.0 <= threshold <= 1.0):
        raise ValueError(f"Threshold must lie in [0.0, 1.0]; got {threshold}.")

    yt, yp = _validate_binary_inputs(y_true, y_prob)
    y_pred = (yp >= threshold).astype(np.int64)

    cm = confusion_matrix(yt, y_pred, labels=[0, 1])
    tn, fp, fn, tp = (int(cm[0, 0]), int(cm[0, 1]), int(cm[1, 0]), int(cm[1, 1]))
    total = tn + fp + fn + tp

    undefined: list[str] = []

    if (tp + fp) > 0:
        precision: float | None = float(tp / (tp + fp))
    else:
        precision = None
        undefined.append("precision")

    if (tp + fn) > 0:
        recall: float | None = float(tp / (tp + fn))
    else:
        recall = None
        undefined.append("recall")

    if (tn + fp) > 0:
        specificity: float | None = float(tn / (tn + fp))
    else:
        specificity = None
        undefined.append("specificity")

    if (2 * tp + fp + fn) > 0:
        f1: float | None = float((2 * tp) / (2 * tp + fp + fn))
    else:
        f1 = None
        undefined.append("f1")

    if recall is not None and specificity is not None:
        balanced_accuracy: float | None = float(0.5 * (recall + specificity))
    else:
        balanced_accuracy = None
        undefined.append("balanced_accuracy")

    accuracy = float((tp + tn) / total)

    return {
        "threshold": float(threshold),
        "precision": precision,
        "recall": recall,
        "specificity": specificity,
        "f1": f1,
        "balanced_accuracy": balanced_accuracy,
        "accuracy": accuracy,
        "confusion_matrix": [[tn, fp], [fn, tp]],
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "tp": tp,
        "undefined_metrics": undefined,
    }


def evaluate_all_metrics(
    y_true: np.ndarray | list[int],
    y_prob: np.ndarray | list[float],
    thresholds: dict[str, float],
) -> dict[str, Any]:
    """Compute ranking/calibration metrics plus thresholded metrics for named thresholds."""
    ranking = compute_ranking_and_calibration_metrics(y_true, y_prob)
    thresholded = {
        policy_name: compute_classification_metrics(y_true, y_prob, cutoff)
        for policy_name, cutoff in thresholds.items()
    }
    return {
        **ranking,
        "thresholded": thresholded,
    }
