from __future__ import annotations

import enum
import uuid

from sqlalchemy import Enum, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TenantBase


class MessageDirection(str, enum.Enum):
    outbound = "outbound"
    inbound = "inbound"


class MessageLog(TenantBase):
    """Emails between the Account and Customers, sent via the Account's ops Gmail."""

    __tablename__ = "message_logs"

    customer_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("customers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    team_member_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("team_members.id", ondelete="SET NULL"), nullable=True, index=True
    )

    direction: Mapped[MessageDirection] = mapped_column(
        Enum(MessageDirection, native_enum=False), nullable=False
    )
    subject: Mapped[str | None] = mapped_column(String(500))
    body_preview: Mapped[str | None] = mapped_column(Text)  # first ~500 chars, no PII tokens
    template_used: Mapped[str | None] = mapped_column(String(100))

    # Gmail references
    gmail_message_id: Mapped[str | None] = mapped_column(String(255), unique=True)
    gmail_thread_id: Mapped[str | None] = mapped_column(String(255), index=True)

    # Sender/recipient (not encrypted — these are business emails, not PII in the same sense)
    from_email: Mapped[str | None] = mapped_column(String(255))
    to_email: Mapped[str | None] = mapped_column(String(255))

    # Relationships
    account: Mapped[Account] = relationship("Account")


from app.models.account import Account  # noqa: E402
