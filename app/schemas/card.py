"""Pydantic schemas for cards."""

from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field, field_validator

from app.models.card import CardType, CardStatus


class CardBase(BaseModel):
    """Base card schema."""

    card_type: CardType


class CardCreate(CardBase):
    """Schema for creating a card."""

    pin: str = Field(..., min_length=4, max_length=4)
    daily_limit: Decimal = Field(default=Decimal("5000.00"), gt=0)
    monthly_limit: Decimal = Field(default=Decimal("50000.00"), gt=0)
    is_contactless: bool = True
    is_international: bool = False

    @field_validator("pin")
    @classmethod
    def validate_pin(cls, v: str) -> str:
        if not v.isdigit():
            raise ValueError("PIN must contain only digits")
        return v


class CardUpdate(BaseModel):
    """Schema for updating a card."""

    status: Optional[CardStatus] = None
    daily_limit: Optional[Decimal] = Field(None, gt=0)
    monthly_limit: Optional[Decimal] = Field(None, gt=0)
    is_contactless: Optional[bool] = None
    is_international: Optional[bool] = None


class CardPinChange(BaseModel):
    """Schema for changing card PIN."""

    current_pin: str = Field(..., min_length=4, max_length=4)
    new_pin: str = Field(..., min_length=4, max_length=4)

    @field_validator("current_pin", "new_pin")
    @classmethod
    def validate_pin(cls, v: str) -> str:
        if not v.isdigit():
            raise ValueError("PIN must contain only digits")
        return v


class CardResponse(BaseModel):
    """Schema for card response."""

    id: int
    account_id: int
    card_type: CardType
    card_number_last_four: str
    expiry_month: int
    expiry_year: int
    status: CardStatus
    daily_limit: Decimal
    monthly_limit: Decimal
    is_contactless: bool
    is_international: bool
    issued_at: datetime
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CardListResponse(BaseModel):
    """Schema for listing cards."""

    cards: list[CardResponse]
    total_count: int
