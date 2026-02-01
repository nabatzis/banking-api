"""Common Pydantic schemas used across the API."""

from typing import Generic, TypeVar, Optional

from pydantic import BaseModel

T = TypeVar("T")


class APIResponse(BaseModel, Generic[T]):
    """Standard API response wrapper."""

    success: bool = True
    message: Optional[str] = None
    data: Optional[T] = None


class ErrorResponse(BaseModel):
    """Schema for error responses."""

    success: bool = False
    error: str
    detail: Optional[str] = None


class PaginationParams(BaseModel):
    """Schema for pagination parameters."""

    page: int = 1
    page_size: int = 20

    @property
    def skip(self) -> int:
        return (self.page - 1) * self.page_size


class HealthCheck(BaseModel):
    """Schema for health check response."""

    status: str
    database: str
    version: str
    environment: str
