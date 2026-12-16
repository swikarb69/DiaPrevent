"""Reproducible acquisition script for the UCI CDC Diabetes Health Indicators dataset.

Downloads UCI Dataset ID 891 via ``ucimlrepo``, validates the returned
features and target data, combines them into a single CSV under
``data/raw/diabetes_health_indicators.csv``, and reports dimensions and target
distribution without silently overwriting existing local data.
"""

from __future__ import annotations

import argparse
import os
import ssl
import sys
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

import certifi
import pandas as pd
from ucimlrepo import DatasetNotFoundError, fetch_ucirepo

UCI_DATASET_ID = 891
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT_PATH = REPO_ROOT / "data" / "raw" / "diabetes_health_indicators.csv"


def _resolve_ca_bundle() -> str:
    """Return an explicit CA bundle path, honoring SSL_CERT_FILE when present."""
    env_ca = os.environ.get("SSL_CERT_FILE")
    if env_ca and Path(env_ca).is_file():
        return env_ca
    return certifi.where()


@contextmanager
def _configured_tls_context() -> Iterator[None]:
    """Use an explicit CA bundle for urllib/pandas when needed on Windows/proxies.

    Full TLS certificate verification remains enabled; this only avoids Python's
    Windows certificate-store ASN.1 load error or certifi ignoring SSL_CERT_FILE.
    """
    ca_bundle = _resolve_ca_bundle()
    orig_certifi_where = certifi.where
    orig_default_https_ctx = ssl._create_default_https_context

    def _create_verified_context(*_args: object, **_kwargs: object) -> ssl.SSLContext:
        return ssl.create_default_context(cafile=ca_bundle)

    certifi.where = lambda: ca_bundle
    ssl._create_default_https_context = _create_verified_context
    try:
        yield
    finally:
        certifi.where = orig_certifi_where
        ssl._create_default_https_context = orig_default_https_ctx


def _fetch_uci_dataset(dataset_id: int) -> object:
    """Fetch dataset from UCI, falling back to explicit CA bundle on TLS env errors."""
    try:
        return fetch_ucirepo(id=dataset_id)
    except (ConnectionError, ssl.SSLError, OSError) as exc:
        # Retry once with explicit CA bundle when proxy/Windows cert-store causes TLS error.
        if isinstance(exc, ssl.SSLError) or "connect" in str(exc).lower() or os.environ.get("SSL_CERT_FILE"):
            with _configured_tls_context():
                return fetch_ucirepo(id=dataset_id)
        raise


def _print_target_distribution(df: pd.DataFrame, target_cols: list[str]) -> None:
    """Print class counts and percentages for each target column."""
    for col in target_cols:
        counts = df[col].value_counts(dropna=False).sort_index()
        pcts = (counts / len(df) * 100.0).round(4)
        print(f"\nTarget distribution for '{col}':")
        for label, count in counts.items():
            print(f"  class {label}: {count:,} ({pcts.loc[label]:.4f}%)")


def _print_dataset_summary(
    df: pd.DataFrame,
    feature_cols: list[str],
    target_cols: list[str],
    dataset_name: str,
    dataset_id: int,
    output_path: Path,
) -> None:
    """Print dataset dimensions, columns, and target summary."""
    print(f"Dataset: {dataset_name} (UCI ID: {dataset_id})")
    print(f"Saved path: {output_path}")
    print(f"Dimensions: {df.shape[0]:,} rows x {df.shape[1]} columns")
    print(f"Features ({len(feature_cols)}): {feature_cols}")
    print(f"Target ({len(target_cols)}): {target_cols}")
    _print_target_distribution(df, target_cols)


def acquire_dataset(output_path: Path, force: bool = False) -> int:
    """Download UCI dataset 891 and save combined features + targets to CSV.

    Returns 0 on success (including when existing data is preserved), 1 on error.
    """
    if output_path.exists() and not force:
        if output_path.stat().st_size == 0:
            print(
                f"Existing file at '{output_path}' is empty. Re-run with --force to replace it.",
                file=sys.stderr,
            )
            return 1

        try:
            existing_df = pd.read_csv(output_path)
        except Exception as exc:
            print(
                f"Existing file at '{output_path}' could not be read ({exc}). "
                "Re-run with --force to re-download.",
                file=sys.stderr,
            )
            return 1

        print(
            f"Dataset already exists at '{output_path}' ({existing_df.shape[0]:,} rows x "
            f"{existing_df.shape[1]} columns). Skipping download; pass --force to overwrite."
        )
        return 0

    print(f"Fetching UCI dataset ID {UCI_DATASET_ID} via ucimlrepo...")
    try:
        dataset = _fetch_uci_dataset(UCI_DATASET_ID)
    except DatasetNotFoundError as exc:
        print(f"Error: UCI dataset ID {UCI_DATASET_ID} was not found: {exc}", file=sys.stderr)
        return 1
    except (ConnectionError, ssl.SSLError, TimeoutError, OSError) as exc:
        print(
            f"Network/TLS error while fetching UCI dataset ID {UCI_DATASET_ID}: {exc}",
            file=sys.stderr,
        )
        return 1
    except Exception as exc:
        print(
            f"Unexpected error while fetching UCI dataset ID {UCI_DATASET_ID}: {exc}",
            file=sys.stderr,
        )
        return 1

    if dataset is None or getattr(dataset, "data", None) is None:
        print("Error: UCI response did not contain a valid data payload.", file=sys.stderr)
        return 1

    features = dataset.data.features
    targets = dataset.data.targets
    metadata = getattr(dataset, "metadata", {}) or {}

    if features is None or targets is None:
        print("Error: Features or target dataframe is missing from UCI payload.", file=sys.stderr)
        return 1
    if features.empty or targets.empty:
        print("Error: Downloaded features or target dataframe is empty.", file=sys.stderr)
        return 1
    if len(features) != len(targets):
        print(
            f"Error: Row mismatch between features ({len(features)}) and targets ({len(targets)}).",
            file=sys.stderr,
        )
        return 1

    feature_cols = list(features.columns)
    target_cols = list(targets.columns)
    combined_df = pd.concat([features, targets], axis=1)

    if combined_df.empty:
        print("Error: Combined dataset is empty.", file=sys.stderr)
        return 1

    output_path.parent.mkdir(parents=True, exist_ok=True)
    combined_df.to_csv(output_path, index=False)

    if not output_path.exists() or output_path.stat().st_size == 0:
        print(f"Error: Saved file '{output_path}' is missing or empty.", file=sys.stderr)
        return 1

    dataset_name = str(metadata.get("name") or "Unknown UCI Dataset")
    dataset_id = int(metadata.get("uci_id") or UCI_DATASET_ID)
    _print_dataset_summary(
        df=combined_df,
        feature_cols=feature_cols,
        target_cols=target_cols,
        dataset_name=dataset_name,
        dataset_id=dataset_id,
        output_path=output_path,
    )
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments for dataset acquisition."""
    parser = argparse.ArgumentParser(
        description="Acquire the CDC Diabetes Health Indicators dataset (UCI ID 891)."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
        help=f"Destination CSV path (default: {DEFAULT_OUTPUT_PATH})",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite the local CSV if it already exists.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    args = parse_args(argv)
    return acquire_dataset(output_path=args.output, force=args.force)


if __name__ == "__main__":
    raise SystemExit(main())
