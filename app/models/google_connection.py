from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, LargeBinary, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class GoogleConnection(TimestampMixin, Base):
    """Encrypted Google OAuth tokens for an Account's ops user. 1:1 with Account."""

    __tablename__ = "google_connections"

    account_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("accounts.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )

    # The Google Workspace email, e.g. ops@friendcorp.com
    google_email: Mapped[str] = mapped_column(String(255))

    # Encrypted tokens (Fernet)
    encrypted_access_token: Mapped[bytes | None] = mapped_column(LargeBinary)
    encrypted_refresh_token: Mapped[bytes | None] = mapped_column(LargeBinary)
    token_expiry: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Scopes granted
    scopes: Mapped[str | None] = mapped_column(Text)  # comma-separated

    # Connection health
    is_connected: Mapped[bool] = mapped_column(Boolean, default=True)
    last_error: Mapped[str | None] = mapped_column(Text)
    last_refreshed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    disconnected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Relationship
    account: Mapped[Account] = relationship("Account", back_populates="google_connection")


from app.models.account import Account  # noqa: E402
