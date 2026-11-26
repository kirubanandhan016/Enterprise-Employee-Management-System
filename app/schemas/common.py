"""Shared Pydantic response schemas."""

from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict

T = TypeVar("T")


class ORMBaseSchema(BaseModel):
    """Base schema configured for SQLAlchemy ORM attributes."""

    model_config = ConfigDict(from_attributes=True)


class MessageResponse(BaseModel):
    """Standard operation status message."""

    message: str


class PaginatedResponse(BaseModel, Generic[T]):
    """Standard paginated collection wrapper."""

    items: list[T]
    total: int
    page: int
    page_size: int
    total_pages: int
