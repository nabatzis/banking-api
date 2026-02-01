"""Pydantic schemas for bank accounts."""

from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field

from app.models.account import AccountType, AccountStatus


class AccountBase(BaseModel):
    """Base account schema."""

    account_type: AccountType
    currency: str = Field(default="USD", max_length=3)


class AccountCreate(AccountBase):
    """Schema for creating an account."""

    initial_deposit: Decimal = Field(default=Decimal("0.00"), ge=0)
    is_primary: bool = False


class AccountUpdate(BaseModel):
    """Schema for updating an account."""

    status: Optional[AccountStatus] = None
    interest_rate: Optional[Decimal] = Field(None, ge=0, le=1)
    overdraft_limit: Optional[Decimal] = Field(None, ge=0)
    is_primary: Optional[bool] = None


class AccountResponse(AccountBase):
    """Schema for account response."""

    id: int
    account_holder_id: int
    account_number: str
    status: AccountStatus
    balance: Decimal
    interest_rate: Decimal
    overdraft_limit: Decimal
    is_primary: bool
    opened_at: datetime
    closed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class AccountSummary(BaseModel):
    """Brief account summary."""

    id: int
    account_number: str
    account_type: AccountType
    balance: Decimal
    currency: str
    status: AccountStatus

    class Config:
        from_attributes = True
