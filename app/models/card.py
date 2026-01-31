"""Card model for debit and credit cards."""

import enum
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Boolean,
)
from sqlalchemy.orm import relationship

from app.core.database import Base


class CardType(str, enum.Enum):
    """Types of cards."""

    DEBIT = "debit"
    CREDIT = "credit"


class CardStatus(str, enum.Enum):
    """Card status."""

    ACTIVE = "active"
    INACTIVE = "inactive"
    BLOCKED = "blocked"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class Card(Base):
    """Card model for debit and credit cards."""

    __tablename__ = "cards"

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=False)
    card_type = Column(Enum(CardType), nullable=False)
    card_number_last_four = Column(String(4), nullable=False)
    card_number_hash = Column(String(255), nullable=False)
    expiry_month = Column(Integer, nullable=False)
    expiry_year = Column(Integer, nullable=False)
    cvv_hash = Column(String(255), nullable=False)
    status = Column(Enum(CardStatus), default=CardStatus.ACTIVE)
    daily_limit = Column(Numeric(precision=15, scale=2), default=Decimal("5000.00"))
    monthly_limit = Column(Numeric(precision=15, scale=2), default=Decimal("50000.00"))
    is_contactless = Column(Boolean, default=True)
    is_international = Column(Boolean, default=False)
    pin_hash = Column(String(255), nullable=True)
    issued_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    account = relationship("Account", back_populates="cards")
