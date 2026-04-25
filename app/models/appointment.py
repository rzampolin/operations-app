from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TenantBase


class AppointmentStatus(str, enum.Enum):
    scheduled = "scheduled"
    confirmed = "confirmed"
    cancelled = "cancelled"
    completed = "completed"
    no_show = "no_show"


class Appointment(TenantBase):
    """Scheduled meeting between the Account and a Customer."""

    __tablename__ = "appointments"

    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    team_member_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("team_members.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("team_members.id", ondelete="SET NULL"), nullable=True
    )

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[AppointmentStatus] = mapped_column(
        Enum(AppointmentStatus, native_enum=False), default=AppointmentStatus.scheduled
    )

    # Google Calendar reference
    calendar_event_id: Mapped[str | None] = mapped_column(String(255))
    calendar_event_link: Mapped[str | None] = mapped_column(String(500))

    # Gmail reference (for the invite email)
    gmail_message_id: Mapped[str | None] = mapped_column(String(255))

    # Relationships
    account: Mapped[Account] = relationship("Account", back_populates="appointments")
    customer: Mapped[Customer] = relationship("Customer", back_populates="appointments")


from app.models.account import Account  # noqa: E402
from app.models.customer import Customer  # noqa: E402
