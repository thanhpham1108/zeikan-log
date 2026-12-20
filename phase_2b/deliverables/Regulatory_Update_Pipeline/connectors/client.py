"""Cache only successful content. Conditional HTTPS, bounded retries and partial resumes."""

from regbase import *
import requests, time
from urllib.parse import urlsplit, urljoin
from email.utils import parsedate_to_datetime
from collections import Counter


class AccessError(RuntimeError):
    pass


class Client:
    def __init__(self, mode="offline", work=WORK, settings=None, session=None):
        if mode not in ("offline", "incremental", "fill", "refresh"):
            raise ValueError(mode)
        self.mode = mode
        self.root = Path(work)
        self.raw = self.root / "raw"
        self.raw.mkdir(parents=True, exist_ok=True)
        self.index = self.root / "interim" / "http"
        self.index.mkdir(parents=True, exist_ok=True)
        self.cfg = settings or policy()
        self.last = {}
        self.lock = threading.Lock()
        self.local = threading.local()
        self.session = session
        self.stats = Counter()
        self.start = now()

    def _session(self):
        if self.session:
            return self.session
        if not hasattr(self.local, "session"):
            self.local.session = requests.Session()
            self.local.session.headers.update(
                {
                    "User-Agent": "ZeikanResearch/1.0 (public legal documents, manual one-shot)",
                    "Accept-Encoding": "identity",
                }
            )
        return self.local.session

    def _gate(self, url):
        loc = urlsplit(url)
        host = loc.hostname
        if (
            loc.scheme != "https"
            or host not in self.cfg["hosts"]
            or loc.username
            or loc.port not in (None, 443)
        ):
            raise AccessError("Not an allowed public HTTPS origin")
        with self.lock:
            if self.stats["requests"] >= self.cfg["request_budget"]:
                raise AccessError("Request budget exhausted")
            wait = self.cfg["min_delay_s"] - (time.monotonic() - self.last.get(host, 0))
            if wait > 0:
                time.sleep(wait)
            self.stats["requests"] += 1
            self.last[host] = time.monotonic()

    def path(self, url):
        return self.index / (digest(url) + ".json")

    def body(self, meta):
        p = self.raw / meta["file"]
        if not p.exists() or filehash(p) != meta["sha256"]:
            raise AccessError("Cache digest mismatch")
        return p

    def _log(self, url, state, **extras):
        log(
            self.root / "logs" / "requests.jsonl",
            dict(at=now(), run=self.start, url=url, state=state, **extras),
        )

    def get(self, url, kind="html", *, ttl=None):
        record = self.path(url)
        old = read(record)
        cfg = self.cfg
        if old:
            self.body(old)
            age = (datetime.now(timezone.utc) - datetime.fromisoformat(old["checked_at"])).total_seconds()
            if self.mode in ("offline", "fill") or (
                self.mode == "incremental" and age < 3600 * (cfg["refresh_hours"] if ttl is None else ttl)
            ):
                self.stats["reuse"] += 1
                return old
        if self.mode == "offline":
            raise AccessError("Not cached offline")
        part = record.with_suffix(".part")
        validator = record.with_suffix(".partmeta")
        for attempt in range(cfg["attempts"]):
            backoff = cfg["retry_base_s"] * 2**attempt
            try:
                prior = read(validator, {})
                offset = part.stat().st_size if part.exists() and prior.get("token") else 0
                headers = {}
                if offset:
                    headers = {"Range": f"bytes={offset}-", "If-Range": prior["token"]}
                elif old:
                    if old.get("etag"):
                        headers["If-None-Match"] = old["etag"]
                    if old.get("last_modified"):
                        headers["If-Modified-Since"] = old["last_modified"]
                loc = url
                for jump in range(5):
                    self._gate(loc)
                    response = self._session().get(
                        loc,
                        headers=headers,
                        timeout=(cfg["connect_timeout_s"], cfg["read_timeout_s"]),
                        allow_redirects=False,
                        stream=True,
                    )
                    self._log(loc, "HTTP", status=response.status_code, attempt=attempt)
                    if response.is_redirect:
                        loc = urljoin(loc, response.headers["Location"])
                        response.close()
                        continue
                    break
                else:
                    raise AccessError("Redirect limit")
                with response as r:
                    status = r.status_code
                    if status == 304 and old:
                        old["checked_at"] = now()
                        old["check_status"] = 304
                        write(record, old)
                        self.stats["not_modified"] += 1
                        return old
                    if status == 416 and offset:
                        validator.unlink(missing_ok=True)
                        raise IOError("Restart stale partial download")
                    if status in (408, 429, 500, 502, 503, 504):
                        limit = r.headers.get("Retry-After")
                        if limit:
                            try:
                                wait = (
                                    float(limit)
                                    if limit.isdigit()
                                    else (
                                        parsedate_to_datetime(limit) - datetime.now(timezone.utc)
                                    ).total_seconds()
                                )
                            except Exception:
                                wait = 60
                            if wait > 90:
                                raise AccessError("Deferred by server")
                            backoff = max(backoff, wait)
                        raise IOError("HTTP " + str(status))
                    if status not in (200, 206):
                        raise AccessError("HTTP " + str(status))
                    token = r.headers.get("ETag") or r.headers.get("Last-Modified")
                    expected = None
                    if status == 206:
                        ran = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", r.headers.get("Content-Range", ""))
                        if (
                            not offset
                            or not ran
                            or int(ran[1]) != offset
                            or (token and token != prior["token"])
                        ):
                            validator.unlink(missing_ok=True)
                            raise IOError("Invalid partial response")
                        expected = int(ran[3])
                    else:
                        offset = 0
                    if int(r.headers.get("Content-Length", 0)) + offset > cfg["max_file_bytes"]:
                        raise AccessError("Download size limit")
                    write(validator, dict(token=token))
                    with part.open("ab" if offset else "wb") as f:
                        for buf in r.iter_content(65536):
                            f.write(buf)
                            if f.tell() > cfg["max_file_bytes"]:
                                raise AccessError("Download size limit")
                    size = part.stat().st_size
                    if expected and expected != size:
                        raise IOError("Incomplete range")
                    if (
                        status == 200
                        and "Content-Length" in r.headers
                        and not r.headers.get("Content-Encoding")
                        and size != int(r.headers["Content-Length"])
                    ):
                        raise IOError("Incomplete response")
                    with part.open("rb") as f:
                        b = f.read(512)
                    magic = {
                        "pdf": b"%PDF",
                        "doc": b"\xd0\xcf",
                        "docx": b"PK",
                        "xlsx": b"PK",
                        "xls": b"\xd0\xcf",
                    }
                    if size < 4 or (kind in magic and not b.startswith(magic[kind])):
                        validator.unlink(missing_ok=True)
                        raise AccessError("Unexpected file signature for " + kind)
                    if kind == "html" and b"<" not in b:
                        raise AccessError("Unexpected HTML response")
                    h = filehash(part)
                    name = h + "." + kind
                    if (self.raw / name).exists() and filehash(self.raw / name) == h:
                        part.unlink()
                        self.stats["deduplicated"] += 1
                    else:
                        part.replace(self.raw / name)
                    validator.unlink(missing_ok=True)
                    stamp = now()
                    m = dict(
                        url=url,
                        final_url=loc,
                        kind=kind,
                        sha256=h,
                        file=name,
                        bytes=size,
                        status=status,
                        check_status=status,
                        etag=r.headers.get("ETag"),
                        last_modified=r.headers.get("Last-Modified"),
                        content_type=r.headers.get("Content-Type"),
                        retrieved_at=old["retrieved_at"] if old and old["sha256"] == h else stamp,
                        checked_at=stamp,
                    )
                    self.stats["unchanged" if old and old["sha256"] == h else "acquired"] += 1
                    log(self.root / "logs" / "acquisitions.jsonl", m)
                    write(record, m)
                    return m
            except AccessError as e:
                self._log(url, "BLOCKED", message=str(e))
                raise
            except (OSError, requests.RequestException) as e:
                self._log(url, "ERROR", message=str(e)[:300], attempt=attempt)
                if attempt + 1 == cfg["attempts"]:
                    raise AccessError(str(e)) from e
                time.sleep(backoff)
