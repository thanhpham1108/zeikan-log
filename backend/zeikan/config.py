"""Configuration for the free development stack. Never expose these values to a browser."""

import os
import re
from functools import lru_cache
from pathlib import Path

import certifi
from dotenv import dotenv_values
from sqlalchemy.engine import URL, make_url

ROOT = Path(__file__).resolve().parents[2]
STATE = Path(os.getenv("ZEIKAN_STATE", ROOT / ".local")).resolve()
TESSDATA = ROOT / ".local/tessdata"
if (TESSDATA / "eng.traineddata").exists():
    os.environ.setdefault("TESSDATA_PREFIX", str(TESSDATA))


@lru_cache
def settings():
    return {
        **dotenv_values(ROOT / ".env.local"),
        **dotenv_values(STATE / "settings.env"),
        **os.environ,
    }


def database_url(*, direct: bool = False) -> URL:
    cfg = settings()
    key = "DATABASE_URL_UNPOOLED" if direct else "DATABASE_URL"
    raw = cfg.get(key)
    if not raw:
        raise RuntimeError(f"Thiếu cấu hình {key}.")
    if any(
        os.environ.get(k) for k in ("PGHOST", "PGHOSTADDR", "PGSERVICE", "PGSERVICEFILE", "PGPORT")
    ):
        raise RuntimeError("Không dùng cấu hình định tuyến libpq bên ngoài cho ZEIKAN.")
    url = make_url(raw)
    if url.get_backend_name() != "postgresql" or not url.database:
        raise RuntimeError("Cần chỉ định cơ sở dữ liệu PostgreSQL.")
    url = url.set(drivername="postgresql+psycopg")
    if url.host is None:
        # Permit exactly one explicit Unix socket directory for isolated tests.
        socket_dir = url.query.get("host")
        if (
            set(url.query) != {"host"}
            or not isinstance(socket_dir, str)
            or not socket_dir.startswith("/")
            or "," in socket_dir
            or ":" in socket_dir
            or "\x00" in socket_dir
            or not Path(socket_dir).is_dir()
        ):
            raise RuntimeError("Cần một thư mục Unix socket cục bộ rõ ràng.")
        return url
    if set(url.query) - {"channel_binding", "sslmode"} or any(
        not isinstance(v, str) for v in url.query.values()
    ):
        raise RuntimeError("Tham số ngoài cấu hình PostgreSQL cho phép.")
    # This application is the development stack. Reject accidental use of a hosted
    # production URL, even if someone checks out the default branch in another shell.
    if url.host not in ("127.0.0.1", "localhost", "::1"):
        if (
            not url.host.endswith(".neon.tech")
            or len(url.host) > 253
            or not all(
                re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                for label in url.host.split(".")
            )
            or cfg.get("NEON_BRANCH") != "zeikan-dev"
            or url.port not in (5432, None)
        ):
            raise RuntimeError("Cần nhánh Neon zeikan-dev riêng để khởi động máy chủ.")
        if (
            not cfg.get("NEON_BRANCH_ID", "").startswith("br-")
            or cfg.get("ZEIKAN_DEV_BRANCH_ID") != cfg["NEON_BRANCH_ID"]
        ):
            raise RuntimeError("ID nhánh Neon không khớp cấu hình phát triển.")
        label, domain = url.host.split(".", 1)
        target = label.removesuffix("-pooler")
        if (
            not target
            or target != cfg.get("ZEIKAN_DEV_ENDPOINT")
            or f"{target}.{domain}" != cfg.get("ZEIKAN_DEV_HOST")
        ):
            raise RuntimeError("Địa chỉ PostgreSQL khác địa chỉ dev đã xác nhận.")
        if direct and "-pooler." in url.host:
            raise RuntimeError("Alembic cần kết nối PostgreSQL trực tiếp.")
        url = url.update_query_dict({"sslmode": "verify-full", "sslrootcert": certifi.where()})
    return url
