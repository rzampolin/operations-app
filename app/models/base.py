from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Uuid, func
from sqlalchemy.orm import DeclarativeBase, Mapped, declared_attr, mapped_column


class Base(DeclarativeBase):
    """Base class for all models."""

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid.uuid4, sort_order=-10
    )


class TimestampMixin:
    """Adds created_at and updated_at to any model."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        sort_order=900,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        sort_order=901,
    )


class TenantBase(TimestampMixin, Base):
    """Abstract base for all tenant-scoped models.

    Every subclass automatically gets an indexed account_id FK.
    The tenant isolation guard in db.py enforces that all queries
    against TenantBase subclasses include an account_id filter.
    """

    __abstract__ = True

    @declared_attr
    def account_id(cls) -> Mapped[uuid.UUID]:
        return mapped_column(
            Uuid,
            ForeignKey("accounts.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
            sort_order=-5,
        )

