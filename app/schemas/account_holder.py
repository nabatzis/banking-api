"""Pydantic schemas for account holders."""

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator


class AccountHolderBase(BaseModel):
    """Base account holder schema."""

    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    date_of_birth: date
    phone_number: Optional[str] = Field(None, max_length=20)
    address: Optional[str] = Field(None, max_length=500)
    city: Optional[str] = Field(None, max_length=100)
    state: Optional[str] = Field(None, max_length=100)
    postal_code: Optional[str] = Field(None, max_length=20)
    country: str = Field(default="USA", max_length=100)
    tax_id: Optional[str] = Field(None, max_length=50)

    @field_validator("date_of_birth")
    @classmethod
    def validate_age(cls, v: date) -> date:
        today = date.today()
        age = today.year - v.year - ((today.month, today.day) < (v.month, v.day))
        if age < 18:
            raise ValueError("Account holder must be at least 18 years old")
        return v


class AccountHolderCreate(AccountHolderBase):
    """Schema for creating an account holder."""

    pass


class AccountHolderUpdate(BaseModel):
    """Schema for updating an account holder."""

    first_name: Optional[str] = Field(None, min_length=1, max_length=100)
    last_name: Optional[str] = Field(None, min_length=1, max_length=100)
    phone_number: Optional[str] = Field(None, max_length=20)
    address: Optional[str] = Field(None, max_length=500)
    city: Optional[str] = Field(None, max_length=100)
    state: Optional[str] = Field(None, max_length=100)
    postal_code: Optional[str] = Field(None, max_length=20)
    country: Optional[str] = Field(None, max_length=100)


class AccountHolderResponse(AccountHolderBase):
    """Schema for account holder response."""

    id: int
    user_id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
