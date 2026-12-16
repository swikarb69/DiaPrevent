"""Duplicate-profile investigation and exact (X, y) deduplication utilities."""

from __future__ import annotations

from typing import Any, Sequence

import numpy as np
import pandas as pd

from src.data.feature_groups import (
    ALL_FEATURES,
    DEDUP_ROW_ID_COL,
    ROW_ID_COL,
    SOURCE_ROW_ID_COL,
    TARGET_COL,
)


def analyze_duplicates(
    df: pd.DataFrame,
    feature_cols: Sequence[str] = ALL_FEATURES,
    target_col: str = TARGET_COL,
) -> dict[str, Any]:
    """Compute exact (X, y) duplicates, unique X profiles, and conflicting-label statistics."""
    cols = list(feature_cols)
    dup_xy = df.duplicated(subset=cols + [target_col], keep="first")
    dup_xy_by_class = {
        int(k): int(v)
        for k, v in df.loc[dup_xy, target_col].value_counts().sort_index().items()
    }

    grp = df.groupby(cols, sort=False)[target_col].agg(n="size", pos="sum", n_unique="nunique")
    conflict = grp[grp["n_unique"] > 1]
    pure_0 = grp[(grp["n_unique"] == 1) & (grp["pos"] == 0)]
    pure_1 = grp[(grp["n_unique"] == 1) & (grp["pos"] > 0)]
    irreducible_floor = int(np.minimum(conflict["pos"], conflict["n"] - conflict["pos"]).sum())

    return {
        "total_rows": int(len(df)),
        "unique_xy_rows": int(len(df) - dup_xy.sum()),
        "exact_xy_duplicates": int(dup_xy.sum()),
        "exact_xy_duplicate_pct": round(float(dup_xy.mean() * 100.0), 4),
        "exact_xy_duplicates_by_class": dup_xy_by_class,
        "unique_x_profiles": int(len(grp)),
        "repeated_x_profiles": int((grp["n"] > 1).sum()),
        "rows_in_repeated_x_profiles": int(grp.loc[grp["n"] > 1, "n"].sum()),
        "pure_0_profiles": int(len(pure_0)),
        "pure_1_profiles": int(len(pure_1)),
        "conflicting_x_profiles": int(len(conflict)),
        "rows_in_conflicting_profiles": int(conflict["n"].sum()),
        "conflicting_profile_class_0_rows": int((conflict["n"] - conflict["pos"]).sum()),
        "conflicting_profile_class_1_rows": int(conflict["pos"].sum()),
        "irreducible_conflict_minority_rows": irreducible_floor,
        "irreducible_conflict_floor_pct": round(float(irreducible_floor / len(df) * 100.0), 4),
    }


def build_deduplicated_xy_dataset(
    df: pd.DataFrame,
    feature_cols: Sequence[str] = ALL_FEATURES,
    target_col: str = TARGET_COL,
) -> pd.DataFrame:
    """Drop exact (X, y) duplicates only while retaining conflicting-label profiles.

    If ``row_id`` is present on ``df``, it is preserved as ``source_row_id`` for
    traceability back to the raw CSV, and ``dedup_row_id`` is assigned sequentially.
    """
    cols = list(feature_cols)
    working = df.copy()
    if ROW_ID_COL in working.columns:
        working = working.rename(columns={ROW_ID_COL: SOURCE_ROW_ID_COL})
    elif SOURCE_ROW_ID_COL not in working.columns:
        working.insert(0, SOURCE_ROW_ID_COL, np.arange(len(working), dtype=np.int64))

    dedup = working.drop_duplicates(subset=cols + [target_col], keep="first").reset_index(drop=True)
    if DEDUP_ROW_ID_COL in dedup.columns:
        dedup = dedup.drop(columns=[DEDUP_ROW_ID_COL])
    dedup.insert(0, DEDUP_ROW_ID_COL, np.arange(len(dedup), dtype=np.int64))
    return dedup
