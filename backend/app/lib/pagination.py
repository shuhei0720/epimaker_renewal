"""一覧のページ分け。"""

from pydantic import BaseModel


def page_window(*, page: int, per_page: int) -> tuple[int, int]:
    """(読み飛ばす件数, 取得する件数) を返す。page は1始まり。"""
    return ((page - 1) * per_page, per_page)


class Page[T](BaseModel):
    items: list[T]
    page: int
    per_page: int
    total: int
