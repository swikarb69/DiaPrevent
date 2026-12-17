"""Cryptographic password hashing (Argon2id), JWT access tokens, and opaque token helpers."""

from __future__ import annotations

import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from jwt import InvalidTokenError

from app.core.config import Settings

MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 128

# Parameters matching docs/architecture/security_privacy_and_medical_safety.md Section 1
ARGON2_TIME_COST = 3
ARGON2_MEMORY_COST_KIB = 65536
ARGON2_PARALLELISM = 2
ARGON2_HASH_LEN = 32
ARGON2_SALT_LEN = 16

_PASSWORD_HASHER = PasswordHasher(
    time_cost=ARGON2_TIME_COST,
    memory_cost=ARGON2_MEMORY_COST_KIB,
    parallelism=ARGON2_PARALLELISM,
    hash_len=ARGON2_HASH_LEN,
    salt_len=ARGON2_SALT_LEN,
    type=Type.ID,
)

# Pre-computed constant-work dummy hash used to equalize unknown-email login timing.
DUMMY_PASSWORD_HASH: str = _PASSWORD_HASHER.hash("DiaPrevent-Timing-Equalization-Dummy-Key!2026")


class PasswordPolicyError(ValueError):
    """Raised when a candidate password violates length or type policy."""


class TokenValidationError(Exception):
    """Raised when an access token fails signature, claim, algorithm, or expiry checks."""


@dataclass(frozen=True)
class AccessTokenClaims:
    """Verified minimal claims extracted from a DiaPrevent Bearer JWT."""

    user_id: uuid.UUID
    jti: uuid.UUID
    issued_at: datetime
    expires_at: datetime


def validate_password_policy(password: str) -> str:
    """Enforce exact Phase 4 password length bounds (`12..128` chars) without logging."""
    if not isinstance(password, str):
        raise PasswordPolicyError("Password must be a string.")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise PasswordPolicyError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters long.")
    if len(password) > MAX_PASSWORD_LENGTH:
        raise PasswordPolicyError(f"Password must not exceed {MAX_PASSWORD_LENGTH} characters.")
    if not password.strip():
        raise PasswordPolicyError("Password cannot consist solely of whitespace.")
    return password


def hash_password(plain_password: str) -> str:
    """Hash a validated plaintext password using Argon2id."""
    validated = validate_password_policy(plain_password)
    return _PASSWORD_HASHER.hash(validated)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored Argon2id PHC string safely."""
    if not isinstance(plain_password, str) or not isinstance(password_hash, str):
        return False
    if not plain_password or len(plain_password) > MAX_PASSWORD_LENGTH or not password_hash:
        return False
    try:
        return bool(_PASSWORD_HASHER.verify(password_hash, plain_password))
    except (VerifyMismatchError, InvalidHashError, VerificationError):
        return False


def password_needs_rehash(password_hash: str) -> bool:
    """Report whether an existing Argon2id hash should be upgraded on next login."""
    try:
        return _PASSWORD_HASHER.check_needs_rehash(password_hash)
    except InvalidHashError:
        return True


def normalize_email(email: str) -> str:
    """Normalize email addresses consistently for case-insensitive lookup/storage."""
    return email.strip().lower()


def generate_opaque_token(num_bytes: int = 32) -> str:
    """Generate a CSPRNG URL-safe opaque token (`256` bits by default)."""
    if num_bytes < 16:
        raise ValueError("Opaque token entropy must be at least 16 bytes.")
    return secrets.token_urlsafe(num_bytes)


def hash_token_sha256(raw_token: str) -> str:
    """Compute a 64-character lowercase SHA-256 hex digest of an opaque token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def hash_ip_address(ip_address: str | None) -> str | None:
    """Hash client IP address for privacy-preserving security audit trails."""
    if not ip_address:
        return None
    cleaned = ip_address.strip()
    if not cleaned:
        return None
    return hashlib.sha256(cleaned.encode("utf-8")).hexdigest()


def create_access_token(
    *,
    user_id: uuid.UUID,
    settings: Settings,
    expires_delta: timedelta | None = None,
) -> tuple[str, int]:
    """Create a short-lived signed JWT containing only minimal identity claims."""
    if settings.JWT_SECRET_KEY is None:
        raise RuntimeError("JWT signing key is not initialized.")

    now = datetime.now(timezone.utc)
    delta = expires_delta if expires_delta is not None else timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    exp = now + delta
    claims = {
        "sub": str(user_id),
        "jti": str(uuid.uuid4()),
        "iss": settings.JWT_ISSUER,
        "aud": settings.JWT_AUDIENCE,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "type": "access",
    }
    encoded = jwt.encode(
        claims,
        settings.JWT_SECRET_KEY.get_secret_value(),
        algorithm=settings.JWT_ALGORITHM,
    )
    return encoded, max(0, int(delta.total_seconds()))


def decode_access_token(token: str, *, settings: Settings) -> AccessTokenClaims:
    """Verify signature, pinned algorithm, issuer, audience, expiry, and minimal claims."""
    if not token or not isinstance(token, str) or settings.JWT_SECRET_KEY is None:
        raise TokenValidationError("Invalid access token.")

    try:
        header = jwt.get_unverified_header(token)
    except InvalidTokenError as exc:
        raise TokenValidationError("Malformed access token header.") from exc

    if header.get("alg") != settings.JWT_ALGORITHM:
        raise TokenValidationError("Unsupported JWT signing algorithm.")

    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY.get_secret_value(),
            algorithms=[settings.JWT_ALGORITHM],
            issuer=settings.JWT_ISSUER,
            audience=settings.JWT_AUDIENCE,
            options={
                "require": ["sub", "jti", "iss", "aud", "iat", "exp", "type"],
                "verify_signature": True,
                "verify_exp": True,
                "verify_iat": True,
                "verify_iss": True,
                "verify_aud": True,
            },
        )
    except InvalidTokenError as exc:
        raise TokenValidationError("Access token verification failed.") from exc

    if payload.get("type") != "access":
        raise TokenValidationError("Invalid access token type.")

    try:
        user_id = uuid.UUID(str(payload["sub"]))
        jti = uuid.UUID(str(payload["jti"]))
        issued_at = datetime.fromtimestamp(int(payload["iat"]), tz=timezone.utc)
        expires_at = datetime.fromtimestamp(int(payload["exp"]), tz=timezone.utc)
    except (ValueError, TypeError) as exc:
        raise TokenValidationError("Invalid access token identity claims.") from exc

    return AccessTokenClaims(
        user_id=user_id,
        jti=jti,
        issued_at=issued_at,
        expires_at=expires_at,
    )
