"""Pydantic schemas for transactions."""

from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field

from app.models.transaction import TransactionType, TransactionStatus


class TransactionBase(BaseModel):
    """Base transaction schema."""

    amount: Decimal = Field(..., gt=0, description="Transaction amount (must be positive)")
    description: Optional[str] = Field(None, max_length=500)


class DepositCreate(TransactionBase):
    """Schema for creating a deposit."""

    pass


class WithdrawalCreate(TransactionBase):
    """Schema for creating a withdrawal."""

    pass


class TransferCreate(BaseModel):
    """Schema for creating a transfer between accounts."""

    from_account_id: int
    to_account_id: int
    amount: Decimal = Field(..., gt=0)
    description: Optional[str] = Field(None, max_length=500)


class TransactionResponse(BaseModel):
    """Schema for transaction response."""

    id: int
    account_id: int
    transaction_type: TransactionType
    status: TransactionStatus
    amount: Decimal
    balance_after: Decimal
    currency: str
    description: Optional[str] = None
    reference_number: str
    related_transaction_id: Optional[int] = None
    transaction_date: datetime
    created_at: datetime

    class Config:
        from_attributes = True


class TransactionHistory(BaseModel):
    """Schema for transaction history response."""

    transactions: list[TransactionResponse]
    total_count: int
    page: int
    page_size: int
    total_pages: int


class TransferResponse(BaseModel):
    """Schema for transfer response."""

    transfer_id: str
    from_transaction: TransactionResponse
    to_transaction: TransactionResponse
    amount: Decimal
    status: str
