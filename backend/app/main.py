"""アプリの組み立て。ここではルーターと共通処理をつなぐだけにする。"""

from pathlib import Path

from fastapi import FastAPI

from app.features.ai.router import router as ai_router
from app.features.auth.router import router as auth_router
from app.features.comments.router import router as comments_router
from app.features.contact.router import router as contact_router
from app.features.episodes.router import router as episodes_router
from app.features.health.router import router as health_router
from app.features.oauth.router import router as oauth_router
from app.features.sitemap.router import router as sitemap_router
from app.features.users.admin_router import router as admin_router
from app.features.users.router import router as users_router
from app.lib.config import Settings, config_problems, config_warnings, get_settings
from app.lib.logging import log_error, log_info, log_warn
from app.lib.request_context import install_request_context


def create_app(settings: Settings | None = None) -> FastAPI:
    if settings is not None:
        get_settings.cache_clear()
    active = settings or get_settings()
    app = FastAPI(title="EpiMaker API", docs_url=None, redoc_url=None, openapi_url=None)
    if settings is not None:
        app.dependency_overrides[get_settings] = lambda: active

    problems = config_problems(active)
    if problems:
        log_error("config.invalid", missing=problems)
    warnings = config_warnings(active)
    if warnings and active.is_production:
        log_warn("config.incomplete", missing=warnings)
    # 接続元IPの決め方（回数制限の単位）は Vercel 上かどうかで変わる。どちらで動いているかを残す
    log_info("app.started", production=active.is_production, onVercel=active.on_vercel)
    install_request_context(app, active, problems)

    routers = (
        health_router,
        auth_router,
        oauth_router,
        users_router,
        admin_router,
        episodes_router,
        comments_router,
        ai_router,
        contact_router,
        sitemap_router,
    )
    for router in routers:
        app.include_router(router)

    if active.frontend_dist and Path(active.frontend_dist).is_dir():
        app.frontend("/", directory=active.frontend_dist, fallback="index.html")
    return app
