from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class Account(TimestampMixin, Base):
    """A customer company using ClientFlow. The tenant boundary."""

    __tablename__ = "accounts"

    # Business info
    business_name: Mapped[str] = mapped_column(String(255))
    business_address: Mapped[str | None] = mapped_column(Text)
    business_email: Mapped[str | None] = mapped_column(String(255))
    business_phone: Mapped[str | None] = mapped_column(String(50))
    logo_path: Mapped[str | None] = mapped_column(String(500))

    # Invoice settings
    invoice_prefix: Mapped[str] = mapped_column(String(10), default="INV")
    invoice_next_number: Mapped[int] = mapped_column(Integer, default=1)
    default_tax_rate: Mapped[str | None] = mapped_column(String(10))  # e.g. "8.25"
    default_payment_terms_days: Mapped[int] = mapped_column(Integer, default=30)
    invoice_footer_notes: Mapped[str | None] = mapped_column(Text)

    # Scheduling settings
    timezone: Mapped[str] = mapped_column(String(50), default="America/New_York")
    working_hours_start: Mapped[str] = mapped_column(String(5), default="09:00")
    working_hours_end: Mapped[str] = mapped_column(String(5), default="17:00")
    working_days: Mapped[str] = mapped_column(String(20), default="1,2,3,4,5")  # ISO weekdays
    buffer_minutes: Mapped[int] = mapped_column(Integer, default=15)
    default_meeting_duration: Mapped[int] = mapped_column(Integer, default=60)  # minutes

    # State
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    setup_completed: Mapped[bool] = mapped_column(Boolean, default=False)
    deactivated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Relationships
    google_connection: Mapped[GoogleConnection | None] = relationship(
        "GoogleConnection", back_populates="account", uselist=False, cascade="all, delete-orphan"
    )
    team_members: Mapped[list[TeamMember]] = relationship(
        "TeamMember", back_populates="account", cascade="all, delete-orphan"
    )
    customers: Mapped[list[Customer]] = relationship(
        "Customer", back_populates="account", cascade="all, delete-orphan"
    )
    projects: Mapped[list[Project]] = relationship(
        "Project", back_populates="account", cascade="all, delete-orphan"
    )
    invoices: Mapped[list[Invoice]] = relationship(
        "Invoice", back_populates="account", cascade="all, delete-orphan"
    )
    appointments: Mapped[list[Appointment]] = relationship(
        "Appointment", back_populates="account", cascade="all, delete-orphan"
    )
    audit_logs: Mapped[list[AuditLog]] = relationship(
        "AuditLog", back_populates="account", cascade="all, delete-orphan"
    )


# Avoid circular imports — these are for type-checking the relationship annotations
from app.models.appointment import Appointment  # noqa: E402
from app.models.audit_log import AuditLog  # noqa: E402
from app.models.customer import Customer  # noqa: E402
from app.models.google_connection import GoogleConnection  # noqa: E402
from app.models.invoice import Invoice  # noqa: E402
from app.models.project import Project  # noqa: E402
from app.models.team_member import TeamMember  # noqa: E402
