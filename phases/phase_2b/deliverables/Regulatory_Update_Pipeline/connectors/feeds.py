"""Read-only supplementary official RSS. Preserve both issue and document feeds."""

from regbase import *
from defusedxml import ElementTree as et
from urllib.parse import urlsplit
from email.utils import parsedate_to_datetime

FEEDS = {
    "DOCUMENT_RSS": "https://congbao.chinhphu.vn/cac-van-ban-moi-ban-hanh.rss",
    "ISSUE_RSS": "https://congbao.chinhphu.vn/cac-so-cong-bao-moi-dang.rss",
}


def gazette_feed(client, channel):
    u = FEEDS[channel]
    m = client.get(u, "xml", ttl=client.cfg["source_check_hours"])
    root = et.fromstring(client.body(m).read_bytes())
    items = {}
    for x in root.findall(".//item"):
        url = norm(x.findtext("link"))
        p = urlsplit(url)
        if p.scheme != "https" or p.hostname != "congbao.chinhphu.vn":
            continue
        dt = x.findtext("pubDate")
        try:
            dt = parsedate_to_datetime(dt).date().isoformat()
        except (ValueError, TypeError, OverflowError):
            dt = None
        items[url] = dict(
            title=norm(x.findtext("title")), description=norm(x.findtext("description")), publication_hint=dt
        )
    if not items:
        raise ValueError("Empty RSS")
    return m, items
