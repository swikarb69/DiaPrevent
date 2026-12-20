"""Package and verify the self-contained DiaPrevent runtime ML model bundle.

Copies or verifies the frozen Phase 3 XGBoost Primary C artifacts (`model.joblib`,
`run_summary.json`) against their SHA-256 digests and generates an anonymized
100-row transformed SHAP background matrix (`shap_background_100.npz`) without
exposing raw BRFSS survey records to the web runtime.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import tarfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import shap
import sklearn
import xgboost as xgb

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.data.feature_groups import RANDOM_SEED, ROW_ID_COL, TARGET_COL  # noqa: E402
from src.evaluation.explainability import (  # noqa: E402
    DEFAULT_BACKGROUND_SIZE,
    sample_stratified_rows,
)

EXPECTED_MODEL_JOBLIB_SHA256 = "6C96570E42E0E7FF3B674BA104BC5288BF414C7C8215E4ECA4B7863A476EAAEF"
EXPECTED_RUN_SUMMARY_SHA256 = "ABE4ABDA2EBCBC2F0C9554836BAE95AE50FB077A49A223E19F88DB2D62229565"
EXPECTED_BACKGROUND_ROW_IDS_SHA256 = "b56ab3af1265c411e87b162a1e7f6508f35e7d6b07be0269bdbd53f4bb1e1b19"


def compute_sha256(path: Path) -> str:
    """Compute uppercase hexadecimal SHA-256 digest of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def _verify_file_digest(path: Path, expected_sha256: str) -> str:
    if not path.is_file():
        raise FileNotFoundError(f"Required bundle file not found: {path}")
    actual = compute_sha256(path)
    if actual != expected_sha256.upper():
        raise ValueError(
            f"SHA-256 mismatch for {path.name}: expected {expected_sha256.upper()}, got {actual}"
        )
    return actual


def build_bundle(
    *,
    source_model_dir: Path,
    train_csv_path: Path,
    output_dir: Path,
    verify_only: bool = False,
) -> dict[str, Any]:
    """Build or verify a standalone MODEL_BUNDLE_DIR for backend ML inference."""
    if verify_only:
        model_sha = _verify_file_digest(output_dir / "model.joblib", EXPECTED_MODEL_JOBLIB_SHA256)
        summary_sha = _verify_file_digest(output_dir / "run_summary.json", EXPECTED_RUN_SUMMARY_SHA256)
        manifest_path = output_dir / "bundle_manifest.json"
        if not manifest_path.is_file():
            raise FileNotFoundError(f"Missing bundle_manifest.json in {output_dir}")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        bg_path = output_dir / "shap_background_100.npz"
        if bg_path.is_file():
            bg_sha = compute_sha256(bg_path)
            expected_bg_sha = str(
                manifest.get("files", {}).get("shap_background_100.npz", {}).get("sha256", "")
            ).upper()
            if expected_bg_sha and bg_sha != expected_bg_sha:
                raise ValueError(
                    f"SHA-256 mismatch for shap_background_100.npz: expected {expected_bg_sha}, got {bg_sha}"
                )
        return {
            "status": "verified",
            "output_dir": str(output_dir),
            "model_sha256": model_sha,
            "run_summary_sha256": summary_sha,
        }

    src_model = source_model_dir / "model.joblib"
    src_summary = source_model_dir / "run_summary.json"
    model_sha = _verify_file_digest(src_model, EXPECTED_MODEL_JOBLIB_SHA256)
    summary_sha = _verify_file_digest(src_summary, EXPECTED_RUN_SUMMARY_SHA256)

    if not train_csv_path.is_file():
        raise FileNotFoundError(f"Training split required for SHAP background not found: {train_csv_path}")

    pipeline = joblib.load(src_model)
    prep = pipeline.named_steps["preprocessor"]
    expected_in = list(prep.feature_names_in_)
    transformed_names = list(prep.get_feature_names_out())

    train_df = pd.read_csv(train_csv_path, usecols=[ROW_ID_COL, TARGET_COL, *expected_in])
    bg_df = sample_stratified_rows(
        train_df,
        n_samples=DEFAULT_BACKGROUND_SIZE,
        target_col=TARGET_COL,
        seed=RANDOM_SEED,
    )
    bg_ids = bg_df[ROW_ID_COL].to_numpy(dtype=np.int64)
    row_id_hash = hashlib.sha256(bg_ids.tobytes()).hexdigest()
    if row_id_hash != EXPECTED_BACKGROUND_ROW_IDS_SHA256:
        raise ValueError(
            f"SHAP background row_id digest mismatch: expected {EXPECTED_BACKGROUND_ROW_IDS_SHA256}, got {row_id_hash}"
        )

    xt_bg = np.asarray(prep.transform(bg_df[expected_in]), dtype=np.float64)

    output_dir.mkdir(parents=True, exist_ok=True)
    dst_model = output_dir / "model.joblib"
    dst_summary = output_dir / "run_summary.json"
    dst_bg = output_dir / "shap_background_100.npz"

    shutil.copy2(src_model, dst_model)
    shutil.copy2(src_summary, dst_summary)
    np.savez_compressed(
        dst_bg,
        xt_bg=xt_bg,
        transformed_names=np.asarray(transformed_names, dtype=object),
        expected_in=np.asarray(expected_in, dtype=object),
    )

    manifest = {
        "bundle_version": "phase3_xgb_primary_c_v1",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "background_row_ids_sha256": row_id_hash,
        "runtime_versions": {
            "python": sys.version.split()[0],
            "xgboost": xgb.__version__,
            "scikit_learn": sklearn.__version__,
            "shap": shap.__version__,
            "joblib": joblib.__version__,
            "numpy": np.__version__,
            "pandas": pd.__version__,
        },
        "files": {
            "model.joblib": {"sha256": model_sha, "size_bytes": dst_model.stat().st_size},
            "run_summary.json": {"sha256": summary_sha, "size_bytes": dst_summary.stat().st_size},
            "shap_background_100.npz": {
                "sha256": compute_sha256(dst_bg),
                "size_bytes": dst_bg.stat().st_size,
            },
        },
    }
    (output_dir / "bundle_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Bootstrap or verify DiaPrevent MODEL_BUNDLE_DIR")
    parser.add_argument(
        "--source-dir",
        type=Path,
        default=REPO_ROOT / "artifacts" / "phase3" / "xgboost" / "primary" / "C",
    )
    parser.add_argument(
        "--train-csv",
        type=Path,
        default=REPO_ROOT / "data" / "processed" / "primary" / "train.csv",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=REPO_ROOT / "artifacts" / "bundle",
    )
    parser.add_argument("--verify-only", action="store_true")
    parser.add_argument(
        "--package-tar",
        type=Path,
        default=None,
        help="Optional output .tar.gz path bundling verified artifacts for cloud deployment.",
    )
    args = parser.parse_args()

    result = build_bundle(
        source_model_dir=args.source_dir,
        train_csv_path=args.train_csv,
        output_dir=args.output_dir,
        verify_only=args.verify_only or (args.package_tar is not None),
    )
    if args.package_tar is not None:
        args.package_tar.parent.mkdir(parents=True, exist_ok=True)
        bundle_files = ("model.joblib", "run_summary.json", "shap_background_100.npz", "bundle_manifest.json")
        with tarfile.open(args.package_tar, "w:gz") as tf:
            for name in sorted(bundle_files):
                tf.add(args.output_dir / name, arcname=name)
        result["archive_path"] = str(args.package_tar)
        result["archive_sha256"] = compute_sha256(args.package_tar)
        result["archive_size_bytes"] = args.package_tar.stat().st_size
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
