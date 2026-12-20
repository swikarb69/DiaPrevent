"""Tests for fail-closed verified ML model bundle acquisition (`backend/scripts/ensure_model_bundle.py`)."""

from __future__ import annotations

import io
import sys
import tarfile
from pathlib import Path

import httpx
import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from ensure_model_bundle import EXPECTED_FILES_SHA256, compute_sha256, ensure_model_bundle  # noqa: E402


def _make_tar_gz(entries: list[tuple[str, bytes]]) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        for name, data in entries:
            info = tarfile.TarInfo(name=name)
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))
    return buf.getvalue()


def test_ensure_bundle_rejects_http_and_archive_sha_mismatch(tmp_path: Path) -> None:
    """Non-HTTPS URLs and mismatched archive SHA-256 digests fail closed cleanly."""
    with pytest.raises(ValueError, match="HTTPS"):
        ensure_model_bundle(bundle_dir=tmp_path / "b1", download_url="http://example.com/bundle.tar.gz")

    archive_bytes = _make_tar_gz([("model.joblib", b"fake"), ("run_summary.json", b"{}")])
    transport = httpx.MockTransport(lambda req: httpx.Response(200, content=archive_bytes, request=req))

    orig_client = httpx.Client

    class _PatchedClient(orig_client):
        def __init__(self, **kwargs):
            kwargs.pop("verify", None)
            super().__init__(transport=transport, **kwargs)

    import ensure_model_bundle as mod  # type: ignore[import-not-found]

    orig_attr = mod.httpx.Client
    mod.httpx.Client = _PatchedClient  # type: ignore[misc]
    try:
        with pytest.raises(ValueError, match="Archive SHA-256 mismatch"):
            ensure_model_bundle(
                bundle_dir=tmp_path / "b2",
                download_url="https://github.com/swikarb69/DiaPrevent/releases/download/v1/bundle.tar.gz",
                archive_sha256="F" * 64,
            )
    finally:
        mod.httpx.Client = orig_attr  # type: ignore[misc]


def test_ensure_bundle_succeeds_from_real_verified_tarball_and_rejects_tamper(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Valid verified artifacts unpack atomically; tampered inner payload leaves destination empty."""
    real_bundle = Path(__file__).resolve().parents[2] / "artifacts" / "bundle"
    if not real_bundle.is_dir():
        pytest.skip("Local artifacts/bundle not present in workspace.")

    valid_entries = [
        (name, (real_bundle / name).read_bytes())
        for name in ("model.joblib", "run_summary.json", "shap_background_100.npz", "bundle_manifest.json")
    ]
    valid_tar = _make_tar_gz(valid_entries)
    tmp_tar_file = tmp_path / "valid.tar.gz"
    tmp_tar_file.write_bytes(valid_tar)
    valid_tar_sha = compute_sha256(tmp_tar_file)

    import ensure_model_bundle as mod  # type: ignore[import-not-found]

    orig_client = httpx.Client

    def _patch_bytes(payload: bytes) -> None:
        transport = httpx.MockTransport(lambda req: httpx.Response(200, content=payload, request=req))

        class _PatchedClient(orig_client):
            def __init__(self, **kwargs):
                kwargs.pop("verify", None)
                super().__init__(transport=transport, **kwargs)

        monkeypatch.setattr(mod.httpx, "Client", _PatchedClient)

    _patch_bytes(valid_tar)
    target_dir = tmp_path / "downloaded_bundle"
    assert (
        ensure_model_bundle(
            bundle_dir=target_dir,
            download_url="https://github.com/swikarb69/DiaPrevent/releases/download/v1/bundle.tar.gz",
            archive_sha256=valid_tar_sha,
        )
        is True
    )
    assert compute_sha256(target_dir / "model.joblib") == EXPECTED_FILES_SHA256["model.joblib"]

    # Second run succeeds offline from cache without downloading again
    monkeypatch.setattr(mod.httpx, "Client", lambda **_kw: (_ for _ in ()).throw(AssertionError("no fetch")))
    assert ensure_model_bundle(bundle_dir=target_dir) is True

    # Tampered inner file fails closed and does not populate destination
    tampered_entries = [
        (name, b"corrupt" if name == "model.joblib" else data) for name, data in valid_entries
    ]
    _patch_bytes(_make_tar_gz(tampered_entries))
    bad_dir = tmp_path / "bad_bundle"
    with pytest.raises(ValueError, match="SHA-256 verification failed"):
        ensure_model_bundle(
            bundle_dir=bad_dir,
            download_url="https://github.com/swikarb69/DiaPrevent/releases/download/v1/bundle.tar.gz",
        )
    assert not bad_dir.exists()
