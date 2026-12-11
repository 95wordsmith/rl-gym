"""Pagination helper shared by list services."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Generic, TypeVar

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

T = TypeVar("T")
MAX_PAGE_SIZE = 200


@dataclass
class Page(Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int

    def to_dict(self, serialize: Any) -> dict[str, Any]:
        return {
            "items": [serialize(item) for item in self.items],
            "total": self.total,
            "page": self.page,
            "page_size": self.page_size,
            "has_more": self.page * self.page_size < self.total,
        }


def clamp_page(page: int | None, page_size: int | None, default_size: int = 50) -> tuple[int, int]:
    return max(1, page or 1), max(1, min(page_size or default_size, MAX_PAGE_SIZE))


async def paginate(session: AsyncSession, statement: Select[Any], page: int | None, page_size: int | None, *, default_size: int = 50) -> Page[Any]:
    page, page_size = clamp_page(page, page_size, default_size)
    total = await session.scalar(select(func.count()).select_from(statement.order_by(None).subquery()))
    rows = (await session.scalars(statement.limit(page_size).offset((page - 1) * page_size))).all()
    return Page(items=list(rows), total=int(total or 0), page=page, page_size=page_size)
