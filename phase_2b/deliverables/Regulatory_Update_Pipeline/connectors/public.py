from regbase import *
from connectors.client import AccessError
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from concurrent.futures import ThreadPoolExecutor, as_completed


def soup_of(b):
    return BeautifulSoup(b.decode("utf-8-sig", errors="replace"), "html.parser")


def same_number(label, number):
    return re.search(r"(?<!\d)" + re.escape(key(number)) + r"(?!\d)", key(label)) is not None


class Official:
    def __init__(self, client):
        self.http = client

    def get(self, url):
        meta = self.http.get(url, "html", ttl=self.http.cfg["source_check_hours"])
        soup = soup_of(self.http.body(meta).read_bytes())
        return meta, soup

    def download_document(self, x):
        return self.http.get(x["url"], x["kind"])

    def fetch_appendices(self, ref):
        return self.fetch_metadata(ref)["links"]

    def check_for_updates(self, ref, prior):
        new = self.fetch_metadata(ref)
        return new, new["semantic_hash"] != prior.get("semantic_hash")

    def get_document_relationships(self, soup, base):
        return list(
            {
                urljoin(base, a["href"]).split("#")[0]: norm(a.get_text(" ", strip=True))
                for a in soup.select("a[href]")
                if ("/van-ban/" in a["href"] or "docid=" in a["href"])
                and norm(a.text)
                and len(norm(a.text)) > 22
            }.items()
        )

    def finish(self, obj, ref, meta):
        if not same_number(obj["title"], ref["number"]):
            raise AccessError("Document identifier mismatch " + ref["number"] + " " + obj["title"][:100])
        obj.update(
            document_id=docid(ref["number"]), number=ref["number"], url=ref["url"], source_id=self.source
        )
        obj["semantic_hash"] = digest(
            jsonstr(
                {
                    k: obj.get(k)
                    for k in ("number", "title", "signed", "effective", "published", "authority", "source_id")
                }
            )
        )
        obj["page"] = meta
        return obj


class Gazette(Official):
    source = "GAZETTE"

    def discover_documents(self, url):
        m, s = self.get(url)
        items = {}
        for a in s.select('a[href^="/van-ban/"]'):
            if "#" in a["href"] or not norm(a.text):
                continue
            u = urljoin(url, a["href"])
            v = norm(a.text)
            if len(v) > len(items.get(u, "")):
                items[u] = v
        if not items:
            raise AccessError("Unrecognized gazette index")
        return m, items

    def fetch_metadata(self, ref):
        url = ref["url"]
        m, s = self.get(url)
        title = s.find("h1", class_="title")
        if not title:
            raise AccessError("No gazette heading")
        label = norm(title.get_text(" ", strip=True))
        a = norm(title.parent.get_text(" ", strip=True))
        dates = re.search(r"Ban hành:\s*([\d/.-]+)\s*-\s*Hiệu lực:\s*([\d/.-]*)", a, re.I)
        vols = [
            (x["data-tepid"], x.get("title", ""), urljoin(url, x.get("data-href", "")))
            for x in s.select("[data-tepid]")
        ]
        links = []
        for e in s.select("a[data-file][href]"):
            name = e["data-file"]
            ext = name.rsplit(".", 1)[-1].lower()
            if ext not in ("docx", "doc", "pdf", "xlsx", "xls", "csv", "xml", "json"):
                continue
            if not any(x["url"] == e["href"] for x in links):
                links.append(
                    dict(url=urljoin(url, e["href"]), kind=ext, name=name, attachment_id=e.get("data-id"))
                )
        published = [
            iso(re.search(r"\d{4}-\d\d-\d\d", x[1])[0]) for x in vols if re.search(r"\d{4}-\d\d-\d\d", x[1])
        ]
        return self.finish(
            dict(
                title=label,
                signed=iso(dates[1]) if dates else None,
                effective=iso(dates[2]) if dates else None,
                published=min(published) if published else None,
                volumes=vols,
                links=links,
                related=self.get_document_relationships(s, url),
            ),
            ref,
            m,
        )


class VanBan(Official):
    source = "VANBAN"

    def discover_documents(self, url):
        m, s = self.get(url)
        items = {
            urljoin(url, a["href"]): norm(a.get("title") or a.text)
            for a in s.select('a[href*="docid="]')
            if len(norm(a.get("title") or a.text)) > 12
        }
        if not items:
            raise AccessError("Unrecognized portal index")
        return m, items

    def fetch_metadata(self, ref):
        url = ref["url"]
        m, s = self.get(url)
        vals = {}
        for tr in s.select("tr"):
            cells = tr.find_all("td", recursive=False)
            if len(cells) == 2:
                vals[norm(cells[0].text)] = norm(cells[1].get_text(" ", strip=True))
        parent = ref.get("host_document", ref["number"])
        if not vals.get("Số ký hiệu") or not same_number(vals["Số ký hiệu"], parent):
            raise AccessError("Portal identity mismatch")
        links = []
        for a in s.select("a[href]"):
            u = urljoin(url, a["href"])
            name = urlparse(u).path.split("/")[-1]
            ext = name.split(".")[-1].lower()
            if (
                ext in ("docx", "pdf", "doc", "xlsx", "xls")
                and urlparse(u).hostname == "datafiles.chinhphu.vn"
                and not any(x["url"] == u for x in links)
            ):
                links.append(dict(url=u, kind=ext, name=name))
        # A later, separately signed correction is sometimes linked from the amended document's page.
        if ref.get("host_document"):
            chosen = [x for x in links if x["name"] == ref.get("signed_attachment")]
            if len(chosen) != 1:
                raise AccessError("Missing or ambiguous separately signed correction")
            return self.finish(
                dict(
                    title=ref["signed_title"],
                    signed=ref["signed"],
                    effective=ref["effective"],
                    published=None,
                    authority=vals.get("Cơ quan ban hành"),
                    volumes=[],
                    links=chosen,
                    related=[(url, parent)],
                ),
                ref,
                m,
            )
        links = [x for x in links if x["name"] not in ref.get("separate_documents", [])]
        return self.finish(
            dict(
                title=norm(s.title.text),
                signed=iso(vals.get("Ngày ban hành")),
                effective=iso(vals.get("Ngày có hiệu lực")),
                published=None,
                authority=vals.get("Cơ quan ban hành"),
                volumes=[],
                links=links,
                related=self.get_document_relationships(s, url),
            ),
            ref,
            m,
        )


ADAPTERS = {"GAZETTE": Gazette, "VANBAN": VanBan}


class FixedSignedPDF(Official):
    """Follow one published document URL. No remote search or extrapolation."""

    source = "QUACERT"

    def fetch_metadata(self, ref):
        url = ref["url"]
        meta = self.http.get(url, "pdf")
        if (
            urlparse(url).hostname
            != {"QUACERT": "quacert.gov.vn", "SKDS": "suckhoedoisong.qltns.mediacdn.vn"}[self.source]
            or meta["kind"] != "pdf"
        ):
            raise AccessError("Unexpected repository")
        obj = self.finish(
            dict(
                title=ref["signed_title"],
                signed=ref.get("signed"),
                effective=ref.get("effective"),
                published=None,
                volumes=[],
                links=[dict(url=url, kind="pdf", name=urlparse(url).path.rsplit("/", 1)[-1])],
                related=[],
                authority="Bộ Y tế" if self.source == "SKDS" else "Bộ Công Thương",
            ),
            ref,
            meta,
        )
        obj["assets"] = [dict(meta, name=obj["links"][0]["name"], attachment_id=None)]
        obj["errors"] = []
        return obj


class MedicinePDF(FixedSignedPDF):
    source = "SKDS"


DIRECT = {"QUACERT": FixedSignedPDF, "SKDS": MedicinePDF}


def collect(client, ref, also_pdf=False):
    if ref.get("source") in DIRECT:
        return DIRECT[ref["source"]](client).fetch_metadata(ref)
    adapter = ADAPTERS[ref.get("source", "GAZETTE")](client)
    obj = adapter.fetch_metadata(ref)
    links = obj["links"]
    bykind = {k: [x for x in links if x["kind"] == k] for k in ("docx", "doc", "pdf", "xlsx", "xls")}
    word = bykind["docx"] + bykind["doc"]
    sheets = bykind["xlsx"] + bykind["xls"]
    selected = word + sheets
    if also_pdf or ref.get("pdf") or not selected or len(bykind["pdf"]) > len(word):
        selected += bykind["pdf"]
    if ref.get("pdf_only"):
        selected = bykind["pdf"]
    if not selected:
        raise AccessError("No supported published attachments for " + ref["number"])
    assets = []
    errors = []
    for x in selected:
        try:
            # A few Gazette stream URLs return 500 while the same numbered issue has an official PDF link.
            alt = next(
                (
                    u
                    for i, _, u in obj["volumes"]
                    if x["kind"] == "pdf" and i == x.get("attachment_id") and u.endswith(".pdf")
                ),
                None,
            )
            use_mirror = (
                alt
                and client.mode != "refresh"
                and not client.path(x["url"]).exists()
                and client.path(alt).exists()
            )
            record = adapter.download_document(dict(url=alt, kind="pdf") if use_mirror else x)
            assets.append(dict(record, name=x["name"], attachment_id=x.get("attachment_id")))
        except AccessError as e:
            errors.append({"name": x["name"], "error": str(e)[:200]})
            if x["kind"] == "pdf":
                alt = next(
                    (u for i, _, u in obj["volumes"] if i == x.get("attachment_id") and u.endswith(".pdf")),
                    None,
                )
                if alt and not use_mirror:
                    try:
                        record = adapter.download_document(dict(url=alt, kind="pdf"))
                        assets.append(dict(record, name=x["name"], attachment_id=x.get("attachment_id")))
                        errors.pop()
                    except AccessError:
                        pass
    if not assets:
        raise AccessError("Attachment acquisition failed " + str(errors)[:200])
    obj["assets"] = assets
    obj["errors"] = errors
    return obj


class MinistryTrade(Official):
    """MOIT case decisions announced on a public article with linked PDF."""

    source = "MOIT"

    def discover_documents(self, url):
        m, s = self.get(url)
        items = {
            urljoin(url, a["href"]): norm(a.get("title") or a.text)
            for a in s.select('a[href*="/tin-tuc/"]')
            if len(norm(a.get("title") or a.text)) > 22
        }
        if not items:
            raise AccessError("Unrecognized MOIT index")
        return m, items

    def fetch_metadata(self, ref):
        url = ref["url"]
        m, s = self.get(url)
        body = norm(s.get_text(" ", strip=True))
        num = ref["number"]
        if not same_number(body, num):
            raise AccessError("Case number mismatch")
        if not s.h1:
            raise AccessError("Missing case heading")
        title = ref.get("signed_title") or "Quyết định số " + num + " · " + norm(s.h1.text)
        dt = s.select_one('meta[property*="time"]')
        links = []
        for a in s.select('a[href*=".pdf"]'):
            u = urljoin(url, a["href"])
            name = urlparse(u).path.rsplit("/", 1)[-1]
            if ref["number"].split("/")[0] in name or same_number(a.text, num):
                links.append(dict(url=u, kind="pdf", name=name))
        obj = dict(
            title=title,
            signed=ref.get("signed"),
            effective=ref.get("effective"),
            published=iso(dt.get("content", "")[:10]) if dt else None,
            volumes=[],
            links=links,
            related=[],
            authority="Bộ Công Thương",
        )
        return self.finish(obj, ref, m)


ADAPTERS["MOIT"] = MinistryTrade
