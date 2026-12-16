"""Generate and load reproducible Phase 2 processed splits and manifests."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

import pandas as pd

from src.data.duplicates import analyze_duplicates, build_deduplicated_xy_dataset
from src.data.feature_groups import (
    ALL_FEATURES,
    DEDUP_ROW_ID_COL,
    EXPERIMENTS,
    IDENTIFIER_COLS,
    RANDOM_SEED,
    ROW_ID_COL,
    SENSITIVITY_SPLIT_EXPERIMENTS,
    SOURCE_ROW_ID_COL,
    TARGET_COL,
    build_feature_group_manifest,
    get_experiment_features,
)
from src.data.splitting import generate_protocol_splits
from src.data.validation import (
    DEFAULT_RAW_DATA_PATH,
    EXPECTED_RAW_ROWS,
    EXPECTED_RAW_SHA256,
    REPO_ROOT,
    attach_row_ids,
    compute_file_sha256,
    load_raw_dataset,
)

DEFAULT_PROCESSED_DIR = REPO_ROOT / "data" / "processed"


def _write_partition_csvs(
    df_with_ids: pd.DataFrame,
    split_series: pd.Series,
    output_dir: Path,
) -> dict[str, dict[str, Any]]:
    """Write train.csv, val.csv, test.csv and return file paths with SHA-256 checksums."""
    output_dir.mkdir(parents=True, exist_ok=True)
    written: dict[str, dict[str, Any]] = {}
    split_arr = split_series.to_numpy()
    for part in ("train", "val", "test"):
        part_df = df_with_ids.loc[split_arr == part].reset_index(drop=True)
        part_path = output_dir / f"{part}.csv"
        part_df.to_csv(part_path, index=False)
        written[part] = {
            "path": str(part_path),
            "rows": int(len(part_df)),
            "sha256": compute_file_sha256(part_path),
        }
    return written


def prepare_processed_artifacts(
    raw_path: Path = DEFAULT_RAW_DATA_PATH,
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
    verify_sha256: bool = True,
    expected_sha256: str = EXPECTED_RAW_SHA256,
    expected_rows: int | None = EXPECTED_RAW_ROWS,
    seed: int = RANDOM_SEED,
) -> dict[str, Any]:
    """Execute full Phase 2 preprocessing artifact generation under data/processed/."""
    raw_df, raw_sha256 = load_raw_dataset(
        raw_path=raw_path,
        verify_sha256=verify_sha256,
        expected_sha256=expected_sha256,
        expected_rows=expected_rows,
    )
    raw_with_ids = attach_row_ids(raw_df, id_col=ROW_ID_COL)
    duplicate_summary = analyze_duplicates(raw_df, feature_cols=ALL_FEATURES, target_col=TARGET_COL)
    dedup_df = build_deduplicated_xy_dataset(raw_with_ids, feature_cols=ALL_FEATURES, target_col=TARGET_COL)

    splits_bundle = generate_protocol_splits(raw_df=raw_df, dedup_df=dedup_df, seed=seed)

    primary_dir = processed_dir / "primary"
    dedup_dir = processed_dir / "dedup"
    manifests_dir = processed_dir / "manifests"
    manifests_dir.mkdir(parents=True, exist_ok=True)

    primary_files = _write_partition_csvs(
        raw_with_ids, splits_bundle["primary"]["split"], primary_dir
    )
    dedup_files = _write_partition_csvs(
        dedup_df, splits_bundle["dedup"]["split"], dedup_dir
    )

    # Primary & deduplicated split membership manifests
    primary_manifest = pd.DataFrame({
        ROW_ID_COL: raw_with_ids[ROW_ID_COL].to_numpy(),
        "group_id": splits_bundle["primary"]["group_id"].to_numpy(),
        "split": splits_bundle["primary"]["split"].to_numpy(),
        TARGET_COL: raw_with_ids[TARGET_COL].to_numpy(),
    })
    primary_manifest_path = manifests_dir / "primary_split_manifest.csv"
    primary_manifest.to_csv(primary_manifest_path, index=False)

    dedup_manifest = pd.DataFrame({
        DEDUP_ROW_ID_COL: dedup_df[DEDUP_ROW_ID_COL].to_numpy(),
        SOURCE_ROW_ID_COL: dedup_df[SOURCE_ROW_ID_COL].to_numpy(),
        "group_id": splits_bundle["dedup"]["group_id"].to_numpy(),
        "split": splits_bundle["dedup"]["split"].to_numpy(),
        TARGET_COL: dedup_df[TARGET_COL].to_numpy(),
    })
    dedup_manifest_path = manifests_dir / "dedup_split_manifest.csv"
    dedup_manifest.to_csv(dedup_manifest_path, index=False)

    # Experiment-specific reduced-signature sensitivity split manifest (compact, no feature duplication)
    sens_data: dict[str, Any] = {
        ROW_ID_COL: raw_with_ids[ROW_ID_COL].to_numpy(),
        TARGET_COL: raw_with_ids[TARGET_COL].to_numpy(),
    }
    for exp_id in SENSITIVITY_SPLIT_EXPERIMENTS:
        col_name = EXPERIMENTS[exp_id].manifest_column
        assert col_name is not None
        sens_data[col_name] = splits_bundle["sensitivity"]["splits"][exp_id].to_numpy()
    sens_manifest = pd.DataFrame(sens_data)
    sens_manifest_path = manifests_dir / "sensitivity_splits.csv"
    sens_manifest.to_csv(sens_manifest_path, index=False)

    # Feature groups & metadata manifests
    feature_manifest = build_feature_group_manifest()
    feature_manifest_path = manifests_dir / "feature_groups.json"
    feature_manifest_path.write_text(json.dumps(feature_manifest, indent=2), encoding="utf-8")

    metadata_manifest: dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "protocol_reference": "reports/phase2_research_protocol.md",
        "random_seed": seed,
        "raw_dataset": {
            "path": str(raw_path),
            "sha256": raw_sha256,
            "rows": int(raw_df.shape[0]),
            "columns": int(raw_df.shape[1]),
            "target_counts": {
                int(k): int(v) for k, v in raw_df[TARGET_COL].value_counts().sort_index().items()
            },
        },
        "duplicate_analysis": duplicate_summary,
        "deduplicated_dataset": {
            "rows": int(dedup_df.shape[0]),
            "target_counts": {
                int(k): int(v) for k, v in dedup_df[TARGET_COL].value_counts().sort_index().items()
            },
            "positive_rate_pct": round(float(dedup_df[TARGET_COL].mean() * 100.0), 4),
        },
        "splits": {
            "primary_c": splits_bundle["primary"]["stats"],
            "dedup_c": splits_bundle["dedup"]["stats"],
            "sensitivity": splits_bundle["sensitivity"]["stats"],
        },
        "artifacts": {
            "primary_partitions": primary_files,
            "dedup_partitions": dedup_files,
            "primary_split_manifest": {
                "path": str(primary_manifest_path),
                "sha256": compute_file_sha256(primary_manifest_path),
            },
            "dedup_split_manifest": {
                "path": str(dedup_manifest_path),
                "sha256": compute_file_sha256(dedup_manifest_path),
            },
            "sensitivity_splits_manifest": {
                "path": str(sens_manifest_path),
                "sha256": compute_file_sha256(sens_manifest_path),
            },
            "feature_groups_manifest": {
                "path": str(feature_manifest_path),
                "sha256": compute_file_sha256(feature_manifest_path),
            },
        },
    }
    metadata_manifest_path = manifests_dir / "dataset_metadata.json"
    metadata_manifest_path.write_text(json.dumps(metadata_manifest, indent=2), encoding="utf-8")
    return metadata_manifest


def load_experiment_splits(
    experiment_id: str,
    mode: Literal["primary", "sensitivity", "dedup"] = "primary",
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
) -> tuple[pd.DataFrame, pd.Series, pd.DataFrame, pd.Series, pd.DataFrame, pd.Series]:
    """Load (X_train, y_train, X_val, y_val, X_test, y_test) without any identifier columns."""
    features = get_experiment_features(experiment_id)
    spec = EXPERIMENTS[experiment_id]

    if mode in ("primary", "dedup"):
        subdir = processed_dir / mode
        train_df = pd.read_csv(subdir / "train.csv")
        val_df = pd.read_csv(subdir / "val.csv")
        test_df = pd.read_csv(subdir / "test.csv")
    elif mode == "sensitivity":
        if not spec.has_sensitivity_split or spec.manifest_column is None:
            raise ValueError(
                f"Experiment '{experiment_id}' does not have a separate sensitivity split; use mode='primary'."
            )
        # Reassemble complete row-ordered dataframe from primary partition CSVs via row_id
        primary_parts = [
            pd.read_csv(processed_dir / "primary" / f"{part}.csv")
            for part in ("train", "val", "test")
        ]
        full_df = (
            pd.concat(primary_parts, ignore_index=True)
            .sort_values(ROW_ID_COL, kind="mergesort")
            .reset_index(drop=True)
        )
        sens_manifest = pd.read_csv(
            processed_dir / "manifests" / "sensitivity_splits.csv",
            usecols=[ROW_ID_COL, spec.manifest_column],
        )
        merged = full_df.merge(sens_manifest, on=ROW_ID_COL, how="inner")
        col = spec.manifest_column
        train_df = merged.loc[merged[col] == "train"].reset_index(drop=True)
        val_df = merged.loc[merged[col] == "val"].reset_index(drop=True)
        test_df = merged.loc[merged[col] == "test"].reset_index(drop=True)
    else:
        raise ValueError(f"Unsupported mode '{mode}'. Expected 'primary', 'sensitivity', or 'dedup'.")

    assert not (set(features) & IDENTIFIER_COLS), "Identifier columns cannot appear in model features."
    return (
        train_df[features].copy(),
        train_df[TARGET_COL].copy(),
        val_df[features].copy(),
        val_df[TARGET_COL].copy(),
        test_df[features].copy(),
        test_df[TARGET_COL].copy(),
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for generating processed Phase 2 artifacts."""
    parser = argparse.ArgumentParser(
        description="Generate reproducible Phase 2 split and preprocessing artifacts."
    )
    parser.add_argument("--raw-path", type=Path, default=DEFAULT_RAW_DATA_PATH)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_PROCESSED_DIR)
    parser.add_argument("--seed", type=int, default=RANDOM_SEED)
    parser.add_argument("--skip-sha256", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for Phase 2 preprocessing artifact generation."""
    args = parse_args(argv)
    metadata = prepare_processed_artifacts(
        raw_path=args.raw_path,
        processed_dir=args.output_dir,
        verify_sha256=not args.skip_sha256,
        seed=args.seed,
    )
    p = metadata["splits"]["primary_c"]["partitions"]
    d = metadata["splits"]["dedup_c"]["partitions"]
    print(f"Raw SHA-256 verified: {metadata['raw_dataset']['sha256']}")
    print(
        f"Primary split (seed={args.seed}): "
        f"train={p['train']['rows']:,} ({p['train']['positive_pct']:.3f}% pos), "
        f"val={p['val']['rows']:,} ({p['val']['positive_pct']:.3f}% pos), "
        f"test={p['test']['rows']:,} ({p['test']['positive_pct']:.3f}% pos)"
    )
    print(
        f"Dedup split   (seed={args.seed}): "
        f"train={d['train']['rows']:,} ({d['train']['positive_pct']:.3f}% pos), "
        f"val={d['val']['rows']:,} ({d['val']['positive_pct']:.3f}% pos), "
        f"test={d['test']['rows']:,} ({d['test']['positive_pct']:.3f}% pos)"
    )
    print(f"Artifacts saved under: {args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
