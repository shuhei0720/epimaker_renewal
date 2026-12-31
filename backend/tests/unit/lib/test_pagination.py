from app.lib.pagination import page_window


def test_1ページ目は先頭から() -> None:
    assert page_window(page=1, per_page=10) == (0, 10)


def test_3ページ目は20件飛ばす() -> None:
    assert page_window(page=3, per_page=10) == (20, 10)


def test_件数が5件ずつなら2ページ目は5件飛ばす() -> None:
    assert page_window(page=2, per_page=5) == (5, 5)
