"""設定の差し替え。環境変数から読んだ設定の一部だけを変えて、そのテストのアプリに使わせる。"""

from fastapi import FastAPI

from app.lib.config import get_settings


def with_settings(app: FastAPI, **overrides: object) -> None:
    settings = get_settings().model_copy(update=overrides)
    app.dependency_overrides[get_settings] = lambda: settings
