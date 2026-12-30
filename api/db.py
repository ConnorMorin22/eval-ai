"""Tables used so far (spec section 6.1). Later slices add the rest by migration."""

import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Iterator

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Numeric, String, create_engine, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from api.config import settings

STATES = (
    "setup", "interviewing", "drafting", "judging", "refining", "confirming", "building", "ready",
)  # fmt: skip


def now() -> datetime:
    return datetime.now(timezone.utc)


def one_of(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class Base(DeclarativeBase):
    type_annotation_map = {datetime: DateTime(timezone=True), dict[str, Any]: JSONB}


class Project(Base):
    __tablename__ = "project"
    __table_args__ = (
        CheckConstraint(one_of("state", STATES), name="project_state"),
        CheckConstraint(one_of("demo_kind", ("fresh", "completed")), name="project_demo_kind"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(120))
    state: Mapped[str] = mapped_column(default="setup")
    fde_token_hash: Mapped[str] = mapped_column(unique=True)
    expert_token_hash: Mapped[str] = mapped_column(unique=True)
    demo_kind: Mapped[str | None]
    spend_usd: Mapped[Decimal] = mapped_column(Numeric(10, 4), default=Decimal(0))
    spend_cap_usd: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("5.00"))
    created_at: Mapped[datetime] = mapped_column(default=now)
    expires_at: Mapped[datetime]


class FrameworkVersion(Base):
    __tablename__ = "framework_version"
    __table_args__ = (
        CheckConstraint(
            one_of("status", ("working", "draft", "pending_signoff", "approved")),
            name="framework_version_status",
        ),
        CheckConstraint(
            "(status = 'approved') = (number IS NOT NULL)", name="framework_version_number"
        ),
        Index("framework_version_unique_number", "project_id", "number", unique=True),
        Index(
            "framework_version_one_open",
            "project_id",
            unique=True,
            postgresql_where=text("status <> 'approved'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("project.id", ondelete="CASCADE"))
    number: Mapped[int | None]
    status: Mapped[str]
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("framework_version.id", ondelete="CASCADE")
    )
    content: Mapped[dict[str, Any]]
    approved_at: Mapped[datetime | None]


class CalibrationRun(Base):
    __tablename__ = "calibration_run"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("framework_version.id", ondelete="CASCADE"), index=True
    )
    results: Mapped[dict[str, Any]]
    created_at: Mapped[datetime] = mapped_column(default=now)


engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


def get_session() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session
