"""Generic async SQLAlchemy repository base class."""

import uuid
from typing import Generic, TypeVar

from sqlalchemy import asc, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from app.db.base import Base

ModelT = TypeVar("ModelT", bound=Base)


class BaseRepository(Generic[ModelT]):
    """Reusable CRUD and query helpers for ORM models."""

    def __init__(self, session: AsyncSession, model: type[ModelT]) -> None:
        self.session = session
        self.model = model

    async def get_by_id(self, entity_id: uuid.UUID) -> ModelT | None:
        """Fetch a single entity by primary key UUID."""
        return await self.session.get(self.model, entity_id)

    async def create(self, instance: ModelT) -> ModelT:
        """Persist a new ORM instance and flush to populate generated defaults."""
        self.session.add(instance)
        await self.session.flush()
        await self.session.refresh(instance)
        return instance

    async def delete(self, instance: ModelT) -> None:
        """Delete an ORM instance and flush."""
        await self.session.delete(instance)
        await self.session.flush()

    @staticmethod
    def apply_sorting(
        stmt,
        sortable_fields: dict[str, InstrumentedAttribute],
        sort_by: str,
        sort_order: str,
        default_col: InstrumentedAttribute,
    ):
        """Apply safe allow-listed column sorting to a SQLAlchemy select statement."""
        column = sortable_fields.get(sort_by, default_col)
        order_fn = asc if sort_order.lower() == "asc" else desc
        return stmt.order_by(order_fn(column))

    async def count_and_fetch(self, stmt, offset: int, limit: int) -> tuple[list[ModelT], int]:
        """Execute count query and paginated fetch for a given select statement."""
        count_stmt = select(func.count()).select_from(stmt.order_by(None).subquery())
        total = int((await self.session.scalar(count_stmt)) or 0)
        result = await self.session.scalars(stmt.offset(offset).limit(limit))
        return list(result.all()), total
