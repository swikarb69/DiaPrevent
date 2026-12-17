"""Integration tests for user profile CRUD, append-only consents, export, and deletion."""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import Settings
from app.db.models.audit import AuditEvent
from app.db.models.auth import User, UserConsent, UserProfile
from app.main import create_app

ALEMBIC_INI_PATH = Path(__file__).resolve().parents[1] / "alembic.ini"


def _migrated_app(tmp_path: Path):
    db_file = tmp_path / "profile_consent_test.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    alembic_cfg = Config(str(ALEMBIC_INI_PATH))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(alembic_cfg, "head")

    cfg = Settings(
        _env_file=None,
        APP_ENV="test",
        DATABASE_URL=db_url,
        JWT_SECRET_KEY="P" * 48,
        CORS_ALLOWED_ORIGINS=["http://localhost:5173"],
    )
    return create_app(cfg)


def _register_and_auth_headers(
    client: TestClient,
    *,
    email: str = "alex.profile@example.edu",
    is_adult: bool = True,
    care_status: str = "none",
    consents: list[dict[str, object]] | None = None,
) -> tuple[str, dict[str, str]]:
    if consents is None:
        consents = [
            {"consent_type": "privacy_policy", "policy_version": "2026.1", "accepted": True}
        ]
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassphrase!2026",
            "display_name": "Alex",
            "is_adult_attested": is_adult,
            "diabetes_care_status": care_status,
            "consents": consents,
        },
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    return resp.json()["user"]["id"], {"Authorization": f"Bearer {token}"}


def test_profile_fetch_requires_auth_and_returns_consents_and_eligibility(tmp_path: Path) -> None:
    """Profile endpoint requires Bearer auth and accurately reports pathway & consents."""
    app = _migrated_app(tmp_path)
    with TestClient(app) as client:
        unauth = client.get("/api/v1/profile")
        assert unauth.status_code == 401

        user_id, headers = _register_and_auth_headers(client)
        prof = client.get("/api/v1/profile", headers=headers)
        assert prof.status_code == 200
        body = prof.json()
        assert body["user_id"] == user_id
        assert body["email"] == "alex.profile@example.edu"
        assert body["display_name"] == "Alex"
        assert body["is_adult"] is True
        assert body["diabetes_care_status"] == "none"
        assert body["pathway"] == "adult_assessment"
        assert body["preferred_units"] == "metric"
        assert body["onboarding_complete"] is True
        assert body["consents"]["privacy_policy"]["accepted"] is True
        assert body["consents"]["research_ml_disclaimer"] is None
        assert body["consents"]["ai_coach_disclaimer"] is None
        assert body["eligibility"]["eligible_for_research_ml"] is False
        assert body["eligibility"]["block_reason_code"] == "MISSING_REQUIRED_CONSENT"
        assert body["eligibility"]["missing_consents"] == ["research_ml_disclaimer"]


def test_profile_patch_updates_preferences_and_rejects_escalation_or_bad_status(tmp_path: Path) -> None:
    """PATCH /profile validates domains, updates pathway dynamically, and forbids is_adult override."""
    app = _migrated_app(tmp_path)
    with TestClient(app) as client:
        _, headers = _register_and_auth_headers(client, care_status="unsure")

        # Update care status & survey defaults
        updated = client.patch(
            "/api/v1/profile",
            headers=headers,
            json={
                "display_name": "  Alex R. ",
                "preferred_units": "imperial",
                "diabetes_care_status": "none",
                "age_bracket_default": 6,
                "sex_default": 1,
            },
        )
        assert updated.status_code == 200
        u = updated.json()
        assert u["display_name"] == "Alex R."
        assert u["preferred_units"] == "imperial"
        assert u["diabetes_care_status"] == "none"
        assert u["pathway"] == "adult_assessment"
        assert u["age_bracket_default"] == 6
        assert u["sex_default"] == 1

        # Partial update leaves existing fields intact
        partial = client.patch(
            "/api/v1/profile",
            headers=headers,
            json={"diabetes_care_status": "prediabetes"},
        )
        assert partial.status_code == 200
        assert partial.json()["preferred_units"] == "imperial"
        assert partial.json()["pathway"] == "prediabetes_support"
        assert partial.json()["eligibility"]["block_reason_code"] == "KNOWN_PREDIABETES_PATHWAY"

        # Invalid care status or extra `is_adult` escalation attempt fails with 422
        bad_status = client.patch(
            "/api/v1/profile",
            headers=headers,
            json={"diabetes_care_status": "cured"},
        )
        assert bad_status.status_code == 422

        escalation = client.patch(
            "/api/v1/profile",
            headers=headers,
            json={"is_adult": True},
        )
        assert escalation.status_code == 422

        bad_age = client.patch(
            "/api/v1/profile",
            headers=headers,
            json={"age_bracket_default": 14},
        )
        assert bad_age.status_code == 422


def test_consent_history_is_append_only_and_supports_revocation(tmp_path: Path) -> None:
    """Consent updates append immutable rows and latest status flips accurately on revocation."""
    app = _migrated_app(tmp_path)
    with TestClient(app) as client:
        _, headers = _register_and_auth_headers(client)

        grant = client.post(
            "/api/v1/privacy/consents",
            headers=headers,
            json={
                "consent_type": "research_ml_disclaimer",
                "policy_version": "2026.1",
                "accepted": True,
            },
        )
        assert grant.status_code == 201
        assert grant.json()["accepted"] is True

        revoke = client.post(
            "/api/v1/privacy/consents",
            headers=headers,
            json={
                "consent_type": "research_ml_disclaimer",
                "policy_version": "2026.1",
                "accepted": False,
            },
        )
        assert revoke.status_code == 201
        assert revoke.json()["accepted"] is False

        ledger = client.get("/api/v1/privacy/consents", headers=headers)
        assert ledger.status_code == 200
        data = ledger.json()
        assert data["latest"]["privacy_policy"]["accepted"] is True
        assert data["latest"]["research_ml_disclaimer"]["accepted"] is False
        assert data["latest"]["ai_coach_disclaimer"] is None
        ml_entries = [h for h in data["history"] if h["consent_type"] == "research_ml_disclaimer"]
        assert len(ml_entries) == 2
        assert ml_entries[0]["accepted"] is False
        assert ml_entries[1]["accepted"] is True


def test_privacy_export_and_account_deletion_cascade(tmp_path: Path) -> None:
    """Export returns non-secret records; account deletion requires valid password and cascades."""
    app = _migrated_app(tmp_path)
    with TestClient(app) as client:
        user_id, headers = _register_and_auth_headers(
            client,
            consents=[
                {"consent_type": "privacy_policy", "policy_version": "2026.1", "accepted": True},
                {"consent_type": "ai_coach_disclaimer", "policy_version": "2026.1", "accepted": True},
            ],
        )

        # User B isolation check
        _, headers_b = _register_and_auth_headers(client, email="bob.other@example.edu")

        export_resp = client.get("/api/v1/privacy/export", headers=headers)
        assert export_resp.status_code == 200
        assert "attachment;" in export_resp.headers.get("content-disposition", "")
        export_json = export_resp.json()
        assert export_json["account"]["id"] == user_id
        assert export_json["account"]["email"] == "alex.profile@example.edu"
        assert "password_hash" not in export_resp.text
        assert export_json["profile"]["display_name"] == "Alex"
        assert len(export_json["consents"]) == 2
        assert export_json["assessments"] == []
        assert export_json["coach_conversations"] == []

        # Wrong password rejected before deleting anything
        bad_del = client.request(
            "DELETE",
            "/api/v1/privacy/account",
            headers=headers,
            json={"password": "WrongPassword!999"},
        )
        assert bad_del.status_code == 401
        assert bad_del.json()["error"]["code"] == "INVALID_PASSWORD"

        # Correct password deletes User A cleanly and keeps anonymized audit events
        ok_del = client.request(
            "DELETE",
            "/api/v1/privacy/account",
            headers=headers,
            json={"password": "StrongPassphrase!2026"},
        )
        assert ok_del.status_code == 204

        # Existing token is now unusable because User A no longer exists
        after_prof = client.get("/api/v1/profile", headers=headers)
        assert after_prof.status_code == 401

        # User B remains completely unaffected
        bob_prof = client.get("/api/v1/profile", headers=headers_b)
        assert bob_prof.status_code == 200
        assert bob_prof.json()["email"] == "bob.other@example.edu"

    with app.state.db.session() as session:
        remaining_emails = session.execute(select(User.email)).scalars().all()
        assert remaining_emails == ["bob.other@example.edu"]

        # Zero orphaned profiles/consents for deleted user
        deleted_events = (
            session.execute(
                select(AuditEvent).where(AuditEvent.event_type == "account_deleted")
            )
            .scalars()
            .all()
        )
        assert len(deleted_events) == 1
        assert deleted_events[0].user_id is None
        assert deleted_events[0].resource_id == user_id
        assert session.execute(select(UserProfile)).scalars().all()
        assert session.execute(select(UserConsent)).scalars().all()
