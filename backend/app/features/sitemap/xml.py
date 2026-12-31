"""サイトマップの XML を組み立てる。"""

from dataclasses import dataclass
from datetime import datetime
from xml.sax.saxutils import escape

CHANGE_FREQUENCY = "weekly"
PRIORITY = "0.8"


@dataclass(frozen=True)
class SitemapEntry:
    loc: str
    lastmod: datetime | None


def render_sitemap(entries: list[SitemapEntry]) -> str:
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for entry in entries:
        lines.append("  <url>")
        lines.append(f"    <loc>{escape(entry.loc)}</loc>")
        if entry.lastmod is not None:
            lines.append(f"    <lastmod>{entry.lastmod.isoformat()}</lastmod>")
        lines.append(f"    <changefreq>{CHANGE_FREQUENCY}</changefreq>")
        lines.append(f"    <priority>{PRIORITY}</priority>")
        lines.append("  </url>")
    lines.append("</urlset>")
    return "\n".join(lines) + "\n"
