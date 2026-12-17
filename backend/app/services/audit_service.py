"""Non-PHI security audit event persistence helper."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.logging import sanitize_log_mapping
from app.db.models.audit import AuditEvent


def record_audit_event(
    db: Session,
    *,
    event_type: str,
    status: str,
    user_id: uuid.UUID | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    ip_hash: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> AuditEvent:
    """Append a sanitized security/lifecycle audit event to the current transaction."""
    safe_metadata = sanitize_log_mapping(metadata) if metadata is not None else None
    event = AuditEvent(
        user_id=user_id,
        event_type=event_type,
        resource_type=resource_type,
        resource_id=resource_id,
        ip_hash=ip_hash,
        status=status,
        metadata_json=safe_metadata,
    )
    db.add(event)
    return event
