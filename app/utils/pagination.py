"""Pagination calculation helpers."""

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class PaginationParams:
    """Normalized pagination parameters."""

    page: int = 1
    page_size: int = 20

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size

    @property
    def limit(self) -> int:
        return self.page_size


def total_pages_for(total: int, page_size: int) -> int:
    """Calculate total page count cleanly."""
    if total <= 0 or page_size <= 0:
        return 0
    return math.ceil(total / page_size)
