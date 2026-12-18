"""Stage 2 unit tests verifying the 10 approved MVP ORM models, constraints, indexes, and cascades."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import app.db.models  # noqa: F401 - register all MVP models on Base.metadata
import pytest
from app.core.config import Settings
from app.db.base import Base
from app.db.models import (
    DIABETES_CARE_STATUSES,
    MVP_TABLE_NAMES,
    Assessment,
    AssessmentResult,
    AuditEvent,
    AuthSession,
    CoachConversation,
    CoachMessage,
    PasswordResetToken,
    User,
    UserConsent,
    UserProfile,
)
from app.db.session import DatabaseManager
from sqlalchemy import CheckConstraint, UniqueConstraint, delete, select
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError
from sqlalchemy.schema import CreateTable

SECONDARY_TABLES = {
    "medical_reports",
    "extracted_report_values",
    "health_measurements",
    "activity_logs",
    "lifestyle_logs",
}


def test_metadata_registers_exactly_ten_mvp_tables() -> None:
    """Only the 10 approved MVP tables exist in SQLAlchemy metadata; secondary tables stay out."""
    registered = set(Base.metadata.tables.keys())
    assert registered == set(MVP_TABLE_NAMES)
    assert len(registered) == 10
    assert registered.isdisjoint(SECONDARY_TABLES)


def test_expected_columns_constraints_and_indexes() -> None:
    """Inspect table definitions for approved columns, constraints, and indexes."""
    tables = Base.metadata.tables

    assert {"id", "email", "password_hash", "is_active", "created_at", "updated_at"} <= set(
        tables["users"].c.keys()
    )
    assert "uq_users_email_lower" in {idx.name for idx in tables["users"].indexes}

    assert {
        "user_id",
        "display_name",
        "is_adult",
        "diabetes_care_status",
        "preferred_units",
        "age_bracket_default",
        "sex_default",
    } <= set(tables["user_profiles"].c.keys())
    assert any(isinstance(c, CheckConstraint) for c in tables["user_profiles"].constraints)

    assert "ix_auth_sessions_user_id_revoked_at" in {idx.name for idx in tables["auth_sessions"].indexes}
    assert "ix_auth_sessions_token_family_id" in {idx.name for idx in tables["auth_sessions"].indexes}
    assert "ix_password_reset_tokens_user_id_used_at" in {
        idx.name for idx in tables["password_reset_tokens"].indexes
    }
    assert "ix_user_consents_user_type_recorded_at" in {idx.name for idx in tables["user_consents"].indexes}
    assert "ix_assessments_user_id_created_at" in {idx.name for idx in tables["assessments"].indexes}
    assert "ix_assessment_results_user_id_created_at" in {
        idx.name for idx in tables["assessment_results"].indexes
    }
    assert "ix_coach_conversations_user_id_updated_at" in {
        idx.name for idx in tables["coach_conversations"].indexes
    }
    assert "ix_coach_messages_conversation_id_created_at" in {
        idx.name for idx in tables["coach_messages"].indexes
    }
    assert {"ix_audit_events_user_id_created_at", "ix_audit_events_event_type_created_at"} <= {
        idx.name for idx in tables["audit_events"].indexes
    }

    uq_names = {c.name for c in tables["assessment_results"].constraints if isinstance(c, UniqueConstraint)}
    assert "uq_assessment_results_assessment_model_config" in uq_names


def test_postgresql_dialect_ddl_compilation() -> None:
    """All 10 ORM models compile cleanly to PostgreSQL DDL using UUID, JSONB, and TIMESTAMPTZ."""
    pg_dialect = postgresql.dialect()
    compiled_ddl = {
        name: str(CreateTable(table).compile(dialect=pg_dialect))
        for name, table in Base.metadata.tables.items()
    }
    assert "UUID" in compiled_ddl["users"]
    assert "TIMESTAMP WITH TIME ZONE" in compiled_ddl["users"]
    assert "JSONB" in compiled_ddl["assessments"]
    assert "DOUBLE PRECISION" in compiled_ddl["assessment_results"]
    assert "ON DELETE CASCADE" in compiled_ddl["user_profiles"]
    assert "ON DELETE SET NULL" in compiled_ddl["audit_events"]
    assert "ON DELETE SET NULL" in compiled_ddl["coach_conversations"]


@pytest.fixture()
def sqlite_db(tmp_path: Path) -> DatabaseManager:
    db_path = tmp_path / "models_test.db"
    manager = DatabaseManager(
        Settings(_env_file=None, APP_ENV="test", DATABASE_URL=f"sqlite:///{db_path.as_posix()}")
    )
    Base.metadata.create_all(manager.engine)
    try:
        yield manager
    finally:
        manager.dispose()


def _synthetic_inputs() -> dict[str, int]:
    return {
        "Smoker": 0,
        "PhysActivity": 1,
        "Fruits": 1,
        "Veggies": 1,
        "HvyAlcoholConsump": 0,
        "HighBP": 1,
        "HighChol": 0,
        "CholCheck": 1,
        "Stroke": 0,
        "HeartDiseaseorAttack": 0,
        "GenHlth": 3,
        "MentHlth": 2,
        "PhysHlth": 0,
        "DiffWalk": 0,
        "AnyHealthcare": 1,
        "NoDocbcCost": 0,
        "BMI": 28,
        "Age": 7,
        "Sex": 0,
        "Education": 5,
        "Income": 6,
    }


def test_constraints_unique_checks_and_deletion_rules_on_sqlite(sqlite_db: DatabaseManager) -> None:
    """Verify check constraints, unique keys, cascade deletes, and ON DELETE SET NULL preservation."""
    now = datetime.now(timezone.utc)
    with sqlite_db.session() as session:
        user = User(
            email="synthetic.user@example.edu", password_hash="$argon2id$v=19$m=65536,t=3,p=2$fake$hash"
        )
        session.add(user)
        session.flush()

        assert "none" in DIABETES_CARE_STATUSES
        profile = UserProfile(
            user_id=user.id, display_name="Test", is_adult=True, diabetes_care_status="none"
        )
        session.add(profile)

        auth_sess = AuthSession(
            user_id=user.id,
            token_family_id=uuid.uuid4(),
            refresh_token_hash="a" * 64,
            expires_at=now + timedelta(days=7),
        )
        reset_tok = PasswordResetToken(
            user_id=user.id,
            token_hash="b" * 64,
            expires_at=now + timedelta(minutes=15),
        )
        consent = UserConsent(
            user_id=user.id,
            consent_type="privacy_policy",
            policy_version="2026.1",
            accepted=True,
        )
        assessment = Assessment(
            user_id=user.id,
            inputs_json=_synthetic_inputs(),
            bmi_used=28,
            age_bracket=7,
            gen_hlth=3,
        )
        session.add_all([auth_sess, reset_tok, consent, assessment])
        session.flush()

        result = AssessmentResult(
            assessment_id=assessment.id,
            user_id=user.id,
            model_family="xgboost",
            config_id="xgb_d5_lr0.05_unweighted",
            artifact_sha256="c" * 64,
            protocol_version="phase3_v1",
            predicted_probability=0.1742,
            tau_screen=Decimal("0.16"),
            tau_f1=Decimal("0.23"),
            meets_screening_operating_point=True,
            meets_f1_operating_point=False,
            result_tier="research_screening_band",
            limitations_note="Experimental cross-sectional research output.",
        )
        convo = CoachConversation(
            user_id=user.id,
            assessment_id=assessment.id,
            pathway_mode="adult_assessment",
            title="Understanding screening output",
        )
        session.add_all([result, convo])
        session.flush()

        msg = CoachMessage(
            conversation_id=convo.id, role="user", content="What does high blood pressure mean?"
        )
        audit = AuditEvent(user_id=user.id, event_type="assessment_created", status="success")
        session.add_all([msg, audit])
        session.commit()

        user_id = user.id
        assessment_id = assessment.id
        convo_id = convo.id
        audit_id = audit.id

    # Case-insensitive email uniqueness enforced
    with pytest.raises(IntegrityError):
        with sqlite_db.session() as session:
            session.add(User(email="SYNTHETIC.USER@example.edu", password_hash="x"))
            session.commit()

    # CheckConstraint enforcement on user_profiles & assessments & assessment_results
    with pytest.raises(IntegrityError):
        with sqlite_db.session() as session:
            session.add(User(email="badstatus@example.edu", password_hash="x"))
            session.flush()
            u2 = session.execute(select(User).where(User.email == "badstatus@example.edu")).scalar_one()
            session.add(UserProfile(user_id=u2.id, is_adult=True, diabetes_care_status="bad_status"))
            session.commit()

    with pytest.raises(IntegrityError):
        with sqlite_db.session() as session:
            session.add(
                AssessmentResult(
                    assessment_id=assessment_id,
                    user_id=user_id,
                    model_family="xgboost",
                    config_id="xgb_d5_lr0.05_unweighted",  # duplicate UNIQUE(assessment_id, model_family, config_id)
                    artifact_sha256="d" * 64,
                    protocol_version="phase3_v1",
                    predicted_probability=0.20,
                    tau_screen=Decimal("0.16"),
                    tau_f1=Decimal("0.23"),
                    meets_screening_operating_point=True,
                    meets_f1_operating_point=False,
                    result_tier="research_screening_band",
                    limitations_note="dup",
                )
            )
            session.commit()

    # Deleting assessment preserves coach_conversations with assessment_id = NULL (ON DELETE SET NULL)
    with sqlite_db.session() as session:
        session.execute(delete(Assessment).where(Assessment.id == assessment_id))
        session.commit()

    with sqlite_db.session() as session:
        convo_after = session.get(CoachConversation, convo_id)
        assert convo_after is not None
        assert convo_after.assessment_id is None
        assert session.execute(select(AssessmentResult)).scalars().all() == []

    # Deleting user cascades to sessions/profile/consents/coach_conversations while audit_events survives with user_id=NULL
    with sqlite_db.session() as session:
        session.execute(delete(User).where(User.id == user_id))
        session.commit()

    with sqlite_db.session() as session:
        assert session.get(UserProfile, user_id) is None
        assert session.get(CoachConversation, convo_id) is None
        audit_after = session.get(AuditEvent, audit_id)
        assert audit_after is not None
        assert audit_after.user_id is None
