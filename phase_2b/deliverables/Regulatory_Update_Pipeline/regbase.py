"""Shared paths and deterministic identities, no connection to the production application."""

from pathlib import Path
from datetime import datetime, timezone, date, timedelta
from zoneinfo import ZoneInfo
import json, hashlib, os, re, unicodedata, tempfile, threading

BASE = Path(__file__).resolve().parent
PHASE = BASE.parents[1]
WORK = Path(os.environ.get("REG_WORK", PHASE / "working")).resolve()
OUT = Path(os.environ.get("REG_OUT", BASE.parent / "Regulatory_Dataset")).resolve()
HS = Path(os.environ.get("REG_HS", PHASE.parent / "vietnam-hs-codes")).resolve()
P1 = Path(os.environ.get("REG_PHASE1", PHASE.parent / "deliverables")).resolve()
CFG = BASE / "config"
TZ = ZoneInfo("Asia/Ho_Chi_Minh")
CUTOFF = "2026-12-20"
NOM = "VN-TT31-2022"
PARSER = "1.0.3"
VERSION = "2026.12.20-r2"
SHEET_PARSER = "1.0.4"


def parser_version(assets):
    return SHEET_PARSER if any(x.get("kind") == "xlsx" for x in assets) else PARSER


def now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def today():
    return datetime.now(TZ).date().isoformat()


def jsonstr(d):
    return json.dumps(
        d, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str, allow_nan=False
    )


def digest(b):
    return hashlib.sha256(b if isinstance(b, bytes) else b.encode()).hexdigest()


def uid(kind, *parts):
    return kind + "-" + digest(jsonstr(parts))[:20]


def filehash(file):
    with Path(file).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read(path, default=None):
    p = Path(path)
    return json.loads(p.read_text("utf-8")) if p.exists() else default


def write(path, obj):
    path = Path(path)
    path.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write((json.dumps(obj, ensure_ascii=False, indent=2, default=str, allow_nan=False) + "\n").encode())
        f.flush()
        os.fsync(f.fileno())
    Path(f.name).replace(path)


_log = threading.Lock()


def log(path, obj):
    path = Path(path)
    path.parent.mkdir(exist_ok=True, parents=True)
    with _log, path.open("a", encoding="utf8") as f:
        f.write(jsonstr(obj) + "\n")


def norm(s):
    return " ".join(
        unicodedata.normalize("NFC", str(s or "")).replace("\xad", "").replace("\u200b", "").split()
    )


def fold(s):
    return "".join(
        c
        for c in unicodedata.normalize("NFD", norm(s).lower().replace("đ", "d").replace("ð", "d"))
        if not unicodedata.combining(c)
    )


def key(s):
    return re.sub(r"[^a-z0-9]+", "-", fold(s)).strip("-")


def iso(s):
    if not s:
        return None
    m = re.search(r"(\d{1,2})\s*(?:[/.-]|tháng)\s*(\d{1,2})\s*(?:[/.-]|năm)\s*(\d{4})", str(s), re.I)
    try:
        if m:
            return date(int(m[3]), int(m[2]), int(m[1])).isoformat()
        return date.fromisoformat(str(s)[:10]).isoformat()
    except ValueError:
        return None


def valid_on(at, start, end=None):
    return bool(start and start <= at and (not end or at < end))


def policy():
    return read(CFG / "policy.json")


def docid(number):
    return "VN-" + key(number).upper()
