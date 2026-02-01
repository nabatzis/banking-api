"""Pydantic schemas for statements."""

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel

from app.schemas.transaction import TransactionResponse


class StatementRequest(BaseModel):
    """Schema for requesting a statement."""

    period_start: date
    period_end: date


class StatementResponse(BaseModel):
    """Schema for statement response."""

    id: int
    account_id: int
    statement_number: str
    period_start: date
    period_end: date
    opening_balance: Decimal
    closing_balance: Decimal
    total_deposits: Decimal
    total_withdrawals: Decimal
    total_fees: Decimal
    total_interest: Decimal
    transaction_count: int
    generated_at: datetime
    created_at: datetime

    class Config:
        from_attributes = True


class StatementDetail(StatementResponse):
    """Schema for detailed statement with transactions."""

    transactions: list[TransactionResponse]


class StatementListResponse(BaseModel):
    """Schema for listing statements."""

    statements: list[StatementResponse]
    total_count: int
