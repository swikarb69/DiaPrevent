"""Stage 1 unit tests for Argon2id hashing, JWT validation, opaque tokens, and auth config."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from app.core.config import Settings
from app.core.security import (
    ARGON2_MEMORY_COST_KIB,
    ARGON2_PARALLELISM,
    ARGON2_TIME_COST,
    MAX_PASSWORD_LENGTH,
    MIN_PASSWORD_LENGTH,
    PasswordPolicyError,
    TokenValidationError,
    create_access_token,
    decode_access_token,
    generate_opaque_token,
    hash_ip_address,
    hash_password,
    hash_token_sha256,
    normalize_email,
    verify_password,
)
from pydantic import ValidationError


def _test_settings(**overrides: object) -> Settings:
    base = {
        "_env_file": None,
        "APP_ENV": "test",
        "JWT_SECRET_KEY": "A" * 40,
    }
    base.update(overrides)
    return Settings(**base)  # type: ignore[arg-type]


def test_argon2id_hashing_parameters_salts_and_verification() -> None:
    """Passwords hash with Argon2id (64 MiB, t=3, p=2), distinct salts, and safe verification."""
    pw = "StrongResearchPass!2026"
    h1 = hash_password(pw)
    h2 = hash_password(pw)

    assert h1 != h2
    assert h1.startswith(
        f"$argon2id$v=19$m={ARGON2_MEMORY_COST_KIB},t={ARGON2_TIME_COST},p={ARGON2_PARALLELISM}$"
    )
    assert verify_password(pw, h1) is True
    assert verify_password(pw, h2) is True
    assert verify_password("WrongPassword!2026", h1) is False
    assert verify_password(pw, "corrupted_hash") is False
    assert verify_password("x" * (MAX_PASSWORD_LENGTH + 1), h1) is False


def test_password_policy_bounds() -> None:
    """Short, blank, and oversized passwords fail validation cleanly."""
    with pytest.raises(PasswordPolicyError):
        hash_password("short")
    with pytest.raises(PasswordPolicyError):
        hash_password(" " * MIN_PASSWORD_LENGTH)
    with pytest.raises(PasswordPolicyError):
        hash_password("a" * (MAX_PASSWORD_LENGTH + 1))


def test_access_token_minimal_claims_and_validation() -> None:
    """Valid access token carries minimal claims only and rejects every invalid variant."""
    cfg = _test_settings()
    uid = uuid.uuid4()
    token, expires_in = create_access_token(user_id=uid, settings=cfg)
    assert expires_in == 900

    claims = decode_access_token(token, settings=cfg)
    assert claims.user_id == uid

    raw_payload = jwt.decode(
        token,
        cfg.JWT_SECRET_KEY.get_secret_value(),  # type: ignore[union-attr]
        algorithms=[cfg.JWT_ALGORITHM],
        issuer=cfg.JWT_ISSUER,
        audience=cfg.JWT_AUDIENCE,
    )
    assert set(raw_payload.keys()) == {"sub", "jti", "iss", "aud", "iat", "exp", "type"}
    assert "email" not in raw_payload
    assert "diabetes_care_status" not in raw_payload

    # Expired token rejected
    expired, _ = create_access_token(user_id=uid, settings=cfg, expires_delta=timedelta(seconds=-10))
    with pytest.raises(TokenValidationError):
        decode_access_token(expired, settings=cfg)

    # Wrong signature rejected
    other_cfg = _test_settings(JWT_SECRET_KEY="B" * 40)
    with pytest.raises(TokenValidationError):
        decode_access_token(token, settings=other_cfg)

    # Wrong issuer / wrong audience rejected
    wrong_iss = _test_settings(JWT_ISSUER="other-issuer")
    wrong_aud = _test_settings(JWT_AUDIENCE="other-client")
    with pytest.raises(TokenValidationError):
        decode_access_token(token, settings=wrong_iss)
    with pytest.raises(TokenValidationError):
        decode_access_token(token, settings=wrong_aud)

    # Missing required claim rejected
    now = datetime.now(timezone.utc)
    no_jti = jwt.encode(
        {
            "sub": str(uid),
            "iss": cfg.JWT_ISSUER,
            "aud": cfg.JWT_AUDIENCE,
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=5)).timestamp()),
            "type": "access",
        },
        cfg.JWT_SECRET_KEY.get_secret_value(),  # type: ignore[union-attr]
        algorithm="HS256",
    )
    with pytest.raises(TokenValidationError):
        decode_access_token(no_jti, settings=cfg)

    # Unsupported algorithm (`HS512` and `none`) rejected
    hs512_tok = jwt.encode(raw_payload, "C" * 64, algorithm="HS512")
    none_tok = jwt.encode(raw_payload, "", algorithm="none")
    with pytest.raises(TokenValidationError):
        decode_access_token(hs512_tok, settings=cfg)
    with pytest.raises(TokenValidationError):
        decode_access_token(none_tok, settings=cfg)

    # Malformed string rejected
    with pytest.raises(TokenValidationError):
        decode_access_token("not.a.jwt", settings=cfg)


def test_opaque_tokens_sha256_email_and_ip_hashing() -> None:
    """256-bit opaque tokens produce distinct URL-safe strings and 64-char SHA-256 hashes."""
    t1 = generate_opaque_token()
    t2 = generate_opaque_token()
    assert t1 != t2
    assert len(t1) >= 40
    h1 = hash_token_sha256(t1)
    assert len(h1) == 64
    assert h1 == hash_token_sha256(t1)
    assert h1 != t1
    assert normalize_email("  Alice.Test@Example.EDU ") == "alice.test@example.edu"
    assert len(hash_ip_address("127.0.0.1") or "") == 64
    assert hash_ip_address("  ") is None


def test_security_settings_fail_closed_in_staging_and_production() -> None:
    """Missing, placeholder, or short JWT secrets and insecure cookies fail validation."""
    with pytest.raises(ValidationError):
        Settings(_env_file=None, APP_ENV="production", DATABASE_URL="postgresql://u:p@localhost:5432/db")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, APP_ENV="staging", JWT_SECRET_KEY="short_secret")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, APP_ENV="development", JWT_SECRET_KEY="changeme")
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            APP_ENV="production",
            DATABASE_URL="postgresql://u:p@localhost:5432/db",
            JWT_SECRET_KEY="Z" * 40,
            COOKIE_SECURE=False,
        )
    prod = Settings(
        _env_file=None,
        APP_ENV="production",
        DATABASE_URL="postgresql://u:p@localhost:5432/db",
        JWT_SECRET_KEY="Z" * 40,
    )
    assert prod.COOKIE_SECURE is True
