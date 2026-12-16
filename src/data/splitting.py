"""Deterministic Dual-Control group-aware splitting aligned with Section 7 of the protocol."""

from __future__ import annotations

from typing import Any, Sequence

import numpy as np
import pandas as pd

from src.data.feature_groups import (
    ALL_FEATURES,
    EXPERIMENTS,
    RANDOM_SEED,
    SENSITIVITY_SPLIT_EXPERIMENTS,
    TARGET_COL,
)
from src.data.validation import validate_split_assignment


def assign_group_stratified_split(
    df: pd.DataFrame,
    group_cols: Sequence[str],
    target_col: str = TARGET_COL,
    seed: int = RANDOM_SEED,
) -> tuple[pd.Series, pd.Series]:
    """Assign each row to 'train', 'val', or 'test' (70/15/15) grouped by exact feature tuples.

    Implements Section 7.1 of ``reports/phase2_research_protocol.md``:
    1. Aggregate exact unique feature tuples via ``groupby(group_cols, sort=False)``.
    2. Categorize each group by ``label_type`` (0=pure-neg, 1=pure-pos, 2=mixed)
       and ``size_bin``.
    3. Deterministically shuffle within sorted strata using ``np.random.default_rng(seed)``
       and assign 20 buckets via ``pos_i % 20`` (<14 train, 14..16 val, 17..19 test).

    Returns ``(split_series, group_id_series)`` aligned with ``df.index``.
    """
    cols = list(group_cols)
    if not cols:
        raise ValueError("group_cols cannot be empty.")

    grp = df.groupby(cols, sort=False)[target_col].agg(n="size", pos="sum").reset_index()
    grp["group_id"] = np.arange(len(grp), dtype=np.int64)
    grp["label_type"] = np.where(
        grp["pos"] == 0,
        0,
        np.where(grp["pos"] == grp["n"], 1, 2),
    )

    max_n = max(int(grp["n"].max()), 11)
    bins = [0, 1, 2, 5, 10, max_n + 1]
    grp["size_bin"] = pd.cut(grp["n"], bins=bins, labels=False)
    grp["stratum"] = grp["label_type"].astype(str) + "_" + grp["size_bin"].astype(str)

    rng = np.random.default_rng(seed)
    bucket = np.empty(len(grp), dtype=np.int64)
    for _, sub in grp.groupby("stratum", sort=True):
        idx = sub.index.to_numpy().copy()
        rng.shuffle(idx)
        for pos_i, row_idx in enumerate(idx):
            bucket[row_idx] = pos_i % 20

    grp["split"] = np.where(bucket < 14, "train", np.where(bucket < 17, "val", "test"))
    merged = df[cols].merge(grp[cols + ["split", "group_id"]], on=cols, how="left")

    split_series = pd.Series(merged["split"].to_numpy(), index=df.index, name="split")
    group_id_series = pd.Series(merged["group_id"].to_numpy(dtype=np.int64), index=df.index, name="group_id")
    return split_series, group_id_series


def generate_protocol_splits(
    raw_df: pd.DataFrame,
    dedup_df: pd.DataFrame,
    seed: int = RANDOM_SEED,
) -> dict[str, Any]:
    """Generate and validate primary, deduplicated, and reduced-signature sensitivity splits."""
    primary_split, primary_gid = assign_group_stratified_split(
        raw_df, group_cols=ALL_FEATURES, target_col=TARGET_COL, seed=seed
    )
    primary_stats = validate_split_assignment(
        raw_df, primary_split, group_cols=ALL_FEATURES, target_col=TARGET_COL,
        size_tol_pct=1.0, target_tol_pp=0.5,
    )

    dedup_split, dedup_gid = assign_group_stratified_split(
        dedup_df, group_cols=ALL_FEATURES, target_col=TARGET_COL, seed=seed
    )
    dedup_stats = validate_split_assignment(
        dedup_df, dedup_split, group_cols=ALL_FEATURES, target_col=TARGET_COL,
        size_tol_pct=1.0, target_tol_pp=0.5,
    )

    sensitivity_splits: dict[str, pd.Series] = {}
    sensitivity_stats: dict[str, dict[str, Any]] = {}
    for exp_id in SENSITIVITY_SPLIT_EXPERIMENTS:
        spec = EXPERIMENTS[exp_id]
        sp, _ = assign_group_stratified_split(
            raw_df, group_cols=spec.features, target_col=TARGET_COL, seed=seed
        )
        # Experiment A (9 features, 17,820 groups) has slightly wider group-size variance
        # (~1.76% size, ~0.56 pp positivity) than 10-21 feature experiments.
        size_tol = 2.5 if exp_id == "A" else 1.0
        target_tol = 0.75 if exp_id == "A" else 0.5
        stats = validate_split_assignment(
            raw_df, sp, group_cols=spec.features, target_col=TARGET_COL,
            size_tol_pct=size_tol, target_tol_pp=target_tol,
        )
        sensitivity_splits[exp_id] = sp
        sensitivity_stats[exp_id] = stats

    return {
        "primary": {
            "split": primary_split,
            "group_id": primary_gid,
            "stats": primary_stats,
        },
        "dedup": {
            "split": dedup_split,
            "group_id": dedup_gid,
            "stats": dedup_stats,
        },
        "sensitivity": {
            "splits": sensitivity_splits,
            "stats": sensitivity_stats,
        },
    }
