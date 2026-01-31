"""Bank account model."""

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


class AccountType(str, enum.Enum):
    """Types of bank accounts."""

    CHECKING = "checking"
    SAVINGS = "savings"
    MONEY_MARKET = "money_market"
    CERTIFICATE_OF_DEPOSIT = "certificate_of_deposit"


class AccountStatus(str, enum.Enum):
    """Account status."""

    ACTIVE = "active"
    FROZEN = "frozen"
    CLOSED = "closed"


class Account(Base):
    """Bank account model."""

    __tablename__ = "accounts"

    id = Column(Integer, primary_key=True, index=True)
    account_holder_id = Column(
        Integer, ForeignKey("account_holders.id"), nullable=False
    )
    account_number = Column(String(20), unique=True, index=True, nullable=False)
    account_type = Column(Enum(AccountType), nullable=False)
    status = Column(Enum(AccountStatus), default=AccountStatus.ACTIVE)
    balance = Column(Numeric(precision=15, scale=2), default=Decimal("0.00"))
    currency = Column(String(3), default="USD")
    interest_rate = Column(Numeric(precision=5, scale=4), default=Decimal("0.0000"))
    overdraft_limit = Column(Numeric(precision=15, scale=2), default=Decimal("0.00"))
    is_primary = Column(Boolean, default=False)
    opened_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    closed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    account_holder = relationship("AccountHolder", back_populates="accounts")
    transactions = relationship("Transaction", back_populates="account")
    cards = relationship("Card", back_populates="account")
    statements = relationship("Statement", back_populates="account")
