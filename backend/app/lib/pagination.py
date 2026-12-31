"""一覧のページ分けと、パスで受け取るIDの型（どちらも上限を入口で確かめる）。"""

from typing import Annotated

from fastapi import Path, Query
from pydantic import BaseModel

# これより先は DB の扱える範囲を超えうるので、入口で断る（500 にしない）
MAX_PAGE = 1_000_000
MAX_ID = 2**63 - 1

PageNumber = Annotated[int, Query(ge=1, le=MAX_PAGE)]
RecordId = Annotated[int, Path(le=MAX_ID)]


def page_window(*, page: int, per_page: int) -> tuple[int, int]:
    """(読み飛ばす件数, 取得する件数) を返す。page は1始まり。"""
    return ((page - 1) * per_page, per_page)


class Page[T](BaseModel):
    items: list[T]
    page: int
    per_page: int
    total: int
