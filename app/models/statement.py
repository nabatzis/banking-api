"""Statement model for account statements."""

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    Column,
    DateTime,
    Date,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.core.database import Base


class Statement(Base):
    """Statement model for monthly account statements."""

    __tablename__ = "statements"

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=False)
    statement_number = Column(String(50), unique=True, index=True, nullable=False)
    period_start = Column(Date, nullable=False)
    period_end = Column(Date, nullable=False)
    opening_balance = Column(Numeric(precision=15, scale=2), nullable=False)
    closing_balance = Column(Numeric(precision=15, scale=2), nullable=False)
    total_deposits = Column(Numeric(precision=15, scale=2), default=Decimal("0.00"))
    total_withdrawals = Column(Numeric(precision=15, scale=2), default=Decimal("0.00"))
    total_fees = Column(Numeric(precision=15, scale=2), default=Decimal("0.00"))
    total_interest = Column(Numeric(precision=15, scale=2), default=Decimal("0.00"))
    transaction_count = Column(Integer, default=0)
    statement_data = Column(Text, nullable=True)
    generated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    # Relationships
    account = relationship("Account", back_populates="statements")
