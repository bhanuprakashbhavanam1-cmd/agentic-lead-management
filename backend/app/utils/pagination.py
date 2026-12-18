import math
from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class PaginatedResult(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    total_pages: int


def build_paginated_result(
    items: list[T], total: int, page: int, page_size: int
) -> PaginatedResult[T]:
    total_pages = max(1, math.ceil(total / max(1, page_size)))
    return PaginatedResult(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )
