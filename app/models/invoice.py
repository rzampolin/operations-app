from __future__ import annotations

import enum
import uuid
from datetime import date, datetime

from sqlalchemy import (
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TenantBase


class InvoiceStatus(str, enum.Enum):
    draft = "draft"
    sent = "sent"
    paid = "paid"
    overdue = "overdue"
    cancelled = "cancelled"


class Invoice(TenantBase):
    """Invoice the Account sends to a Customer."""

    __tablename__ = "invoices"

    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("team_members.id", ondelete="SET NULL"), nullable=True
    )

    # Invoice identity
    invoice_number: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[InvoiceStatus] = mapped_column(
        Enum(InvoiceStatus, native_enum=False), default=InvoiceStatus.draft
    )

    # Dates
    issue_date: Mapped[date] = mapped_column(Date, nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    paid_date: Mapped[date | None] = mapped_column(Date)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Amounts (stored as strings for decimal precision)
    subtotal: Mapped[str] = mapped_column(String(20), default="0")
    tax_rate: Mapped[str | None] = mapped_column(String(10))
    tax_amount: Mapped[str] = mapped_column(String(20), default="0")
    total: Mapped[str] = mapped_column(String(20), default="0")

    # Content
    notes: Mapped[str | None] = mapped_column(Text)
    footer: Mapped[str | None] = mapped_column(Text)
    payment_terms_days: Mapped[int] = mapped_column(Integer, default=30)

    # File references
    pdf_path: Mapped[str | None] = mapped_column(String(500))
    drive_file_id: Mapped[str | None] = mapped_column(String(255))
    drive_share_link: Mapped[str | None] = mapped_column(String(500))

    # Gmail references
    gmail_message_id: Mapped[str | None] = mapped_column(String(255))
    gmail_thread_id: Mapped[str | None] = mapped_column(String(255))

    # Relationships
    account: Mapped[Account] = relationship("Account", back_populates="invoices")
    customer: Mapped[Customer] = relationship("Customer", back_populates="invoices")
    line_items: Mapped[list[LineItem]] = relationship(
        "LineItem",
        back_populates="invoice",
        cascade="all, delete-orphan",
        order_by="LineItem.sort_order",
    )


class LineItem(TenantBase):
    """A single line on an Invoice."""

    __tablename__ = "line_items"

    invoice_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False, index=True
    )
    time_entry_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("time_entries.id", ondelete="SET NULL"), nullable=True
    )

    description: Mapped[str] = mapped_column(Text, nullable=False)
    quantity: Mapped[str] = mapped_column(String(20), nullable=False)  # hours or units
    unit_price: Mapped[str] = mapped_column(String(20), nullable=False)
    amount: Mapped[str] = mapped_column(String(20), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    # Relationships
    account: Mapped[Account] = relationship("Account")
    invoice: Mapped[Invoice] = relationship("Invoice", back_populates="line_items")


from app.models.account import Account  # noqa: E402
from app.models.customer import Customer  # noqa: E402
