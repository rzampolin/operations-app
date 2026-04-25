from __future__ import annotations

from sqlalchemy import Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TenantBase


class Customer(TenantBase):
    """A customer OF the Account — the business's client."""

    __tablename__ = "customers"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)  # encrypted at app layer
    company: Mapped[str | None] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(50))
    address: Mapped[str | None] = mapped_column(Text)
    default_hourly_rate: Mapped[str | None] = mapped_column(String(20))
    payment_terms_days: Mapped[int | None] = mapped_column(Integer)
    notes: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(default=True)

    # Relationships
    account: Mapped[Account] = relationship("Account", back_populates="customers")
    projects: Mapped[list[Project]] = relationship(
        "Project", back_populates="customer", cascade="all, delete-orphan"
    )
    invoices: Mapped[list[Invoice]] = relationship(
        "Invoice", back_populates="customer", cascade="all, delete-orphan"
    )
    appointments: Mapped[list[Appointment]] = relationship(
        "Appointment", back_populates="customer", cascade="all, delete-orphan"
    )


from app.models.account import Account  # noqa: E402
from app.models.appointment import Appointment  # noqa: E402
from app.models.invoice import Invoice  # noqa: E402
from app.models.project import Project  # noqa: E402
