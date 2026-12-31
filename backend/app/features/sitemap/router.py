"""サイトマップ（/sitemap.xml）。"""

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.features.episodes import service as episodes_service
from app.features.sitemap.xml import SitemapEntry, render_sitemap
from app.lib.config import Settings, get_settings
from app.lib.db import get_db

router = APIRouter(tags=["sitemap"])

CACHE = "public, max-age=3600"


@router.get("/sitemap.xml", include_in_schema=False)
def sitemap(db: Session = Depends(get_db), settings: Settings = Depends(get_settings)) -> Response:
    origin = settings.app_origin
    entries = [SitemapEntry(loc=f"{origin}/", lastmod=None)]
    entries += [
        SitemapEntry(loc=f"{origin}/episode/show/{episode_id}", lastmod=updated_at)
        for episode_id, updated_at in episodes_service.list_for_sitemap(db)
    ]
    return Response(
        content=render_sitemap(entries),
        media_type="application/xml",
        headers={"Cache-Control": CACHE},
    )
