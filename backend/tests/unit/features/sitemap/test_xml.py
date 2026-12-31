from datetime import UTC, datetime
from xml.etree import ElementTree

from app.features.sitemap.xml import SitemapEntry, render_sitemap

NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}


def test_URLと更新日と更新頻度と優先度を出す() -> None:
    xml = render_sitemap(
        [
            SitemapEntry(loc="https://x.example/", lastmod=None),
            SitemapEntry(
                loc="https://x.example/episode/show/5",
                lastmod=datetime(2026, 3, 4, 15, 30, tzinfo=UTC),
            ),
        ]
    )
    root = ElementTree.fromstring(xml)  # noqa: S314 - 自分で生成したXML
    urls = root.findall("s:url", NS)
    assert [url.findtext("s:loc", namespaces=NS) for url in urls] == [
        "https://x.example/",
        "https://x.example/episode/show/5",
    ]
    assert urls[0].find("s:lastmod", NS) is None
    assert urls[1].findtext("s:lastmod", namespaces=NS) == "2026-03-04T15:30:00+00:00"
    for url in urls:
        assert url.findtext("s:changefreq", namespaces=NS) == "weekly"
        assert url.findtext("s:priority", namespaces=NS) == "0.8"


def test_特殊文字をエスケープする() -> None:
    xml = render_sitemap([SitemapEntry(loc="https://x.example/?a=1&b=<2>", lastmod=None)])
    assert "&amp;" in xml and "&lt;2&gt;" in xml
    root = ElementTree.fromstring(xml)  # noqa: S314
    assert root.find("s:url", NS).findtext("s:loc", namespaces=NS) == "https://x.example/?a=1&b=<2>"


def test_XML宣言から始まる() -> None:
    assert render_sitemap([]).startswith('<?xml version="1.0" encoding="UTF-8"?>')
