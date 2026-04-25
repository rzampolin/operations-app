from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import Boolean, Date, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TenantBase


class TimeEntry(TenantBase):
    """Billable time on a Project."""

    __tablename__ = "time_entries"

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    team_member_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("team_members.id", ondelete="SET NULL"), nullable=True, index=True
    )

    description: Mapped[str | None] = mapped_column(Text)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    hours: Mapped[str] = mapped_column(String(10), nullable=False)  # e.g. "2.5"
    hourly_rate: Mapped[str | None] = mapped_column(String(20))  # snapshot at time of entry
    is_billable: Mapped[bool] = mapped_column(Boolean, default=True)
    is_invoiced: Mapped[bool] = mapped_column(Boolean, default=False)
    invoice_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("invoices.id", ondelete="SET NULL"), nullable=True, index=True
    )

    # Relationships
    account: Mapped[Account] = relationship("Account")
    project: Mapped[Project] = relationship("Project", back_populates="time_entries")


from app.models.account import Account  # noqa: E402
from app.models.project import Project  # noqa: E402
