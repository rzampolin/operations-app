from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TenantBase


class AuditLog(TenantBase):
    """Every write operation, attributed to the TeamMember who triggered it."""

    __tablename__ = "audit_logs"

    team_member_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("team_members.id", ondelete="SET NULL"), nullable=True, index=True
    )

    action: Mapped[str] = mapped_column(String(50), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(50), nullable=False)
    resource_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    ip_address: Mapped[str | None] = mapped_column(String(45))
    details: Mapped[str | None] = mapped_column(Text)  # JSON-encoded extra context

    # Relationships
    account: Mapped[Account] = relationship("Account", back_populates="audit_logs")


from app.models.account import Account  # noqa: E402
