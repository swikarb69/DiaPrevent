"""Raw data loading, schema/domain validation, and split integrity checks."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Sequence

import numpy as np
import pandas as pd

from src.data.feature_groups import (
    ALL_FEATURES,
    BINARY_FEATURES,
    IDENTIFIER_COLS,
    ROW_ID_COL,
    TARGET_COL,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RAW_DATA_PATH = REPO_ROOT / "data" / "raw" / "diabetes_health_indicators.csv"
EXPECTED_RAW_SHA256 = "5449F01A01BED2B3326145B2A5679AD1215651F3BB8D826A9FA4E495C11A5EFF"
EXPECTED_RAW_ROWS = 253_680
EXPECTED_RAW_COLS = 22

DOMAIN_BOUNDS: dict[str, tuple[int, int]] = {
    **{col: (0, 1) for col in BINARY_FEATURES},
    TARGET_COL: (0, 1),
    "BMI": (10, 100),
    "GenHlth": (1, 5),
    "MentHlth": (0, 30),
    "PhysHlth": (0, 30),
    "Age": (1, 13),
    "Education": (1, 6),
    "Income": (1, 8),
}


def compute_file_sha256(file_path: Path) -> str:
    """Compute uppercase SHA-256 hex digest for a file without loading all bytes at once."""
    digest = hashlib.sha256()
    with file_path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def validate_dataset_schema(
    df: pd.DataFrame,
    expected_rows: int | None = None,
    allow_identifier_cols: bool = False,
) -> dict[str, Any]:
    """Validate columns, dtypes, missingness, target values, and domain bounds."""
    if df.empty:
        raise ValueError("Dataset dataframe is empty.")

    expected_core = set(ALL_FEATURES) | {TARGET_COL}
    present_cols = set(df.columns)

    if not allow_identifier_cols:
        leaked_ids = present_cols & IDENTIFIER_COLS
        if leaked_ids:
            raise ValueError(f"Identifier columns are not allowed in raw schema validation: {sorted(leaked_ids)}")
        if present_cols != expected_core:
            missing = sorted(expected_core - present_cols)
            extra = sorted(present_cols - expected_core)
            raise ValueError(f"Schema mismatch. Missing={missing}, Extra={extra}")
    else:
        missing = sorted(expected_core - present_cols)
        if missing:
            raise ValueError(f"Missing required columns: {missing}")

    if expected_rows is not None and len(df) != expected_rows:
        raise ValueError(f"Row count mismatch: expected {expected_rows:,}, found {len(df):,}.")

    null_counts = df[list(ALL_FEATURES) + [TARGET_COL]].isna().sum()
    if int(null_counts.sum()) > 0:
        bad_cols = null_counts[null_counts > 0].to_dict()
        raise ValueError(f"Unexpected missing values detected: {bad_cols}")

    for col in list(ALL_FEATURES) + [TARGET_COL]:
        if not pd.api.types.is_numeric_dtype(df[col]):
            raise TypeError(f"Column '{col}' must have numeric dtype; found {df[col].dtype}.")
        lo, hi = DOMAIN_BOUNDS[col]
        col_min = int(df[col].min())
        col_max = int(df[col].max())
        if col_min < lo or col_max > hi:
            raise ValueError(
                f"Column '{col}' out of valid domain [{lo}, {hi}]: observed [{col_min}, {col_max}]."
            )

    target_vals = set(df[TARGET_COL].unique().tolist())
    if not target_vals.issubset({0, 1}):
        raise ValueError(f"Invalid target values in '{TARGET_COL}': {sorted(target_vals)}")

    return {
        "num_rows": int(len(df)),
        "num_columns": int(df.shape[1]),
        "missing_values": 0,
        "target_counts": {int(k): int(v) for k, v in df[TARGET_COL].value_counts().sort_index().items()},
        "positive_rate": float(df[TARGET_COL].mean()),
    }


def load_raw_dataset(
    raw_path: Path = DEFAULT_RAW_DATA_PATH,
    verify_sha256: bool = True,
    expected_sha256: str = EXPECTED_RAW_SHA256,
    expected_rows: int | None = EXPECTED_RAW_ROWS,
) -> tuple[pd.DataFrame, str]:
    """Load and validate the immutable raw CSV, returning (dataframe, sha256)."""
    if not raw_path.exists():
        raise FileNotFoundError(
            f"Raw dataset not found at '{raw_path}'. Run `python src/data/acquire_dataset.py` first."
        )

    sha256 = compute_file_sha256(raw_path)
    if verify_sha256 and sha256 != expected_sha256.upper():
        raise ValueError(
            f"Raw dataset SHA-256 mismatch for '{raw_path}': expected {expected_sha256}, got {sha256}."
        )

    df = pd.read_csv(raw_path)
    validate_dataset_schema(df, expected_rows=expected_rows, allow_identifier_cols=False)
    return df, sha256


def attach_row_ids(df: pd.DataFrame, id_col: str = ROW_ID_COL) -> pd.DataFrame:
    """Return a copy with sequential 0-based tracking identifiers (never for model features)."""
    out = df.copy()
    out.insert(0, id_col, np.arange(len(out), dtype=np.int64))
    return out


def validate_split_assignment(
    df: pd.DataFrame,
    split_series: pd.Series,
    group_cols: Sequence[str],
    target_col: str = TARGET_COL,
    size_tol_pct: float = 1.0,
    target_tol_pp: float = 0.5,
) -> dict[str, Any]:
    """Verify protocol split assertions: membership, 0 signature overlap, proportions, and balance."""
    if len(split_series) != len(df):
        raise ValueError("Split assignment length does not match dataframe row count.")
    if split_series.isna().any():
        raise ValueError("Split assignment contains missing labels.")

    valid_labels = {"train", "val", "test"}
    observed_labels = set(split_series.unique().tolist())
    if observed_labels != valid_labels:
        raise ValueError(f"Expected partitions {sorted(valid_labels)}, got {sorted(observed_labels)}.")

    sig_ids = df.groupby(list(group_cols), sort=False).ngroup()
    split_arr = split_series.to_numpy()
    sigs_by_split = {
        sp: set(sig_ids[split_arr == sp].tolist())
        for sp in ("train", "val", "test")
    }

    overlap_tv = len(sigs_by_split["train"] & sigs_by_split["val"])
    overlap_tt = len(sigs_by_split["train"] & sigs_by_split["test"])
    overlap_vt = len(sigs_by_split["val"] & sigs_by_split["test"])
    total_overlap = overlap_tv + overlap_tt + overlap_vt
    if total_overlap != 0:
        raise AssertionError(
            f"Cross-partition signature overlap detected for {list(group_cols)}: "
            f"train∩val={overlap_tv}, train∩test={overlap_tt}, val∩test={overlap_vt}."
        )

    overall_pos_pct = float(df[target_col].mean() * 100.0)
    expected_pcts = {"train": 70.0, "val": 15.0, "test": 15.0}
    partition_stats: dict[str, dict[str, Any]] = {}

    for sp in ("train", "val", "test"):
        mask = split_arr == sp
        sub_y = df.loc[mask, target_col]
        row_count = int(mask.sum())
        row_pct = float(row_count / len(df) * 100.0)
        pos_count = int(sub_y.sum())
        neg_count = int(row_count - pos_count)
        pos_pct = float(sub_y.mean() * 100.0)

        if abs(row_pct - expected_pcts[sp]) > size_tol_pct:
            raise AssertionError(
                f"Partition '{sp}' size {row_pct:.2f}% exceeds ±{size_tol_pct:.2f}% tolerance "
                f"around {expected_pcts[sp]:.2f}%."
            )
        if abs(pos_pct - overall_pos_pct) > target_tol_pp:
            raise AssertionError(
                f"Partition '{sp}' positive rate {pos_pct:.3f}% deviates > ±{target_tol_pp:.2f} pp "
                f"from dataset prevalence {overall_pos_pct:.3f}%."
            )

        partition_stats[sp] = {
            "rows": row_count,
            "row_pct": round(row_pct, 4),
            "unique_groups": int(len(sigs_by_split[sp])),
            "class_0": neg_count,
            "class_1": pos_count,
            "positive_pct": round(pos_pct, 4),
        }

    return {
        "total_rows": int(len(df)),
        "total_unique_groups": int(sig_ids.nunique()),
        "overall_positive_pct": round(overall_pos_pct, 4),
        "cross_partition_overlap": {
            "train_val": overlap_tv,
            "train_test": overlap_tt,
            "val_test": overlap_vt,
        },
        "partitions": partition_stats,
    }
