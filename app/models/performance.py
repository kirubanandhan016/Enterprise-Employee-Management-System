"""Performance review ORM model."""

import uuid
from datetime import date
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, Date, ForeignKey, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.employee import Employee

JSONType = JSON().with_variant(JSONB(), "postgresql")


class PerformanceReview(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Employee performance review, goals, ratings, and manager feedback."""

    __tablename__ = "performance_reviews"
    __table_args__ = (
        UniqueConstraint(
            "employee_id",
            "review_period",
            name="uq_performance_reviews_emp_period",
        ),
    )

    employee_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("employees.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    reviewer_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("employees.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    review_period: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    review_date: Mapped[date] = mapped_column(Date, nullable=False)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    goals: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list, nullable=False)
    strengths: Mapped[str | None] = mapped_column(Text, nullable=True)
    areas_for_improvement: Mapped[str | None] = mapped_column(Text, nullable=True)
    manager_feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    employee_comments: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="draft", index=True, nullable=False)

    employee: Mapped["Employee"] = relationship(
        "Employee",
        back_populates="performance_reviews",
        foreign_keys=[employee_id],
    )
    reviewer: Mapped["Employee | None"] = relationship(
        "Employee",
        foreign_keys=[reviewer_id],
    )
