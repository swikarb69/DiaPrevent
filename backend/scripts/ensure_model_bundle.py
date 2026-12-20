"""Fail-closed SHA-256 verification and optional verified HTTPS bootstrap for MODEL_BUNDLE_DIR."""

from __future__ import annotations

import hashlib
import os
import shutil
import sys
import tarfile
import tempfile
from pathlib import Path

import httpx

EXPECTED_FILES_SHA256: dict[str, str] = {
    "model.joblib": "6C96570E42E0E7FF3B674BA104BC5288BF414C7C8215E4ECA4B7863A476EAAEF",
    "run_summary.json": "ABE4ABDA2EBCBC2F0C9554836BAE95AE50FB077A49A223E19F88DB2D62229565",
    "shap_background_100.npz": "02A3DC3367B547A15F28F04D6E837630EDFC6A6128B3C8BA58E361F1CE2FB71A",
}
REQUIRED_BUNDLE_FILES: tuple[str, ...] = tuple(EXPECTED_FILES_SHA256.keys()) + ("bundle_manifest.json",)
MAX_BUNDLE_ARCHIVE_BYTES = 25 * 1024 * 1024


def compute_sha256(path: Path) -> str:
    """Return uppercase hexadecimal SHA-256 digest of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def verify_bundle_dir(bundle_dir: Path) -> None:
    """Raise ValueError or FileNotFoundError unless all verified bundle artifacts match SHA-256."""
    for name in REQUIRED_BUNDLE_FILES:
        file_path = bundle_dir / name
        if not file_path.is_file():
            raise FileNotFoundError(f"Missing required model bundle file: {name}")
    for name, expected_sha in EXPECTED_FILES_SHA256.items():
        actual_sha = compute_sha256(bundle_dir / name)
        if actual_sha != expected_sha:
            raise ValueError(
                f"SHA-256 verification failed for {name}: expected {expected_sha}, got {actual_sha}"
            )


def _safe_extract_tar_gz(archive_path: Path, staging_dir: Path) -> None:
    """Safely extract regular files from a gzip tarball without path traversal or symlinks."""
    resolved_root = staging_dir.resolve()
    with tarfile.open(archive_path, mode="r:gz") as tf:
        for member in tf.getmembers():
            if not member.isfile():
                continue
            member_name = Path(member.name).name
            if member_name not in REQUIRED_BUNDLE_FILES:
                continue
            dest = (resolved_root / member_name).resolve()
            if dest.parent != resolved_root:
                raise ValueError(f"Unsafe archive entry path rejected: {member.name}")
            src_fh = tf.extractfile(member)
            if src_fh is None:
                raise ValueError(f"Unable to read archive entry: {member.name}")
            with src_fh, dest.open("wb") as out_fh:
                shutil.copyfileobj(src_fh, out_fh)


def ensure_model_bundle(
    *,
    bundle_dir: Path,
    download_url: str | None = None,
    archive_sha256: str | None = None,
    timeout_seconds: float = 30.0,
) -> bool:
    """Ensure verified ML artifacts exist in `bundle_dir`, failing closed on any defect."""
    try:
        verify_bundle_dir(bundle_dir)
        return True
    except (FileNotFoundError, ValueError):
        pass

    clean_url = (download_url or "").strip()
    if not clean_url:
        return False
    if not clean_url.startswith("https://"):
        raise ValueError("MODEL_BUNDLE_DOWNLOAD_URL must use HTTPS.")

    with tempfile.TemporaryDirectory(prefix="diaprevent_bundle_") as tmp_name:
        tmp_dir = Path(tmp_name)
        archive_path = tmp_dir / "bundle.tar.gz"

        with httpx.Client(follow_redirects=True, verify=True, timeout=timeout_seconds) as client:
            with client.stream("GET", clean_url) as response:
                response.raise_for_status()
                total_bytes = 0
                with archive_path.open("wb") as out_fh:
                    for chunk in response.iter_bytes(chunk_size=65536):
                        total_bytes += len(chunk)
                        if total_bytes > MAX_BUNDLE_ARCHIVE_BYTES:
                            raise ValueError("Downloaded model bundle archive exceeds 25 MB safety cap.")
                        out_fh.write(chunk)

        if archive_sha256:
            expected_archive_sha = archive_sha256.strip().upper()
            actual_archive_sha = compute_sha256(archive_path)
            if actual_archive_sha != expected_archive_sha:
                raise ValueError(
                    f"Archive SHA-256 mismatch: expected {expected_archive_sha}, got {actual_archive_sha}"
                )

        extracted_dir = tmp_dir / "extracted"
        extracted_dir.mkdir(parents=True, exist_ok=True)
        _safe_extract_tar_gz(archive_path, extracted_dir)
        verify_bundle_dir(extracted_dir)

        bundle_dir.mkdir(parents=True, exist_ok=True)
        for name in REQUIRED_BUNDLE_FILES:
            shutil.copy2(extracted_dir / name, bundle_dir / name)

    verify_bundle_dir(bundle_dir)
    return True


def main() -> int:
    bundle_dir_raw = (os.environ.get("MODEL_BUNDLE_DIR") or "").strip()
    if not bundle_dir_raw:
        print("MODEL_BUNDLE_DIR is not set; skipping model bundle bootstrap.")
        return 0
    bundle_dir = Path(bundle_dir_raw)
    download_url = (os.environ.get("MODEL_BUNDLE_DOWNLOAD_URL") or "").strip() or None
    archive_sha256 = (os.environ.get("MODEL_BUNDLE_ARCHIVE_SHA256") or "").strip() or None

    try:
        ready = ensure_model_bundle(
            bundle_dir=bundle_dir,
            download_url=download_url,
            archive_sha256=archive_sha256,
        )
    except Exception as exc:
        print(
            f"ERROR: Model bundle verification/download failed ({type(exc).__name__}): {exc}", file=sys.stderr
        )
        return 1

    if not ready:
        print(
            "WARNING: MODEL_BUNDLE_DIR is missing verified artifacts and MODEL_BUNDLE_DOWNLOAD_URL is unset; "
            "backend will fail closed on ML readiness.",
            file=sys.stderr,
        )
        return 1

    print(f"Verified model bundle ready in {bundle_dir}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
