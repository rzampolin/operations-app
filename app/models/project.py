from __future__ import annotations

import enum
import uuid

from sqlalchemy import Enum, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TenantBase


class ProjectStatus(str, enum.Enum):
    active = "active"
    paused = "paused"
    completed = "completed"
    cancelled = "cancelled"


class Project(TenantBase):
    """Work the Account does for a Customer."""

    __tablename__ = "projects"

    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[ProjectStatus] = mapped_column(
        Enum(ProjectStatus, native_enum=False), default=ProjectStatus.active
    )
    hourly_rate: Mapped[str | None] = mapped_column(String(20))  # overrides customer default
    budget_amount: Mapped[str | None] = mapped_column(String(20))

    # Relationships
    account: Mapped[Account] = relationship("Account", back_populates="projects")
    customer: Mapped[Customer] = relationship("Customer", back_populates="projects")
    time_entries: Mapped[list[TimeEntry]] = relationship(
        "TimeEntry", back_populates="project", cascade="all, delete-orphan"
    )


from app.models.account import Account  # noqa: E402
from app.models.customer import Customer  # noqa: E402
from app.models.time_entry import TimeEntry  # noqa: E402
