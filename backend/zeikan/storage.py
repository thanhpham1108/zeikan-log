"""Storage of original bytes is separate from evidence and declaration records."""

import os
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import httpx
import olefile
from defusedxml import ElementTree

from zeikan.config import STATE, settings

MAX_BYTES = 20 * 1024 * 1024
MAX_FILES = 30
MAX_REQUEST = 64 * 1024 * 1024
MIMES = {
    "pdf": "application/pdf",
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "xls": "application/vnd.ms-excel",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "xlsm": "application/vnd.ms-excel.sheet.macroEnabled.12",
    "msg": "application/vnd.ms-outlook",
}
OLE = bytes.fromhex("d0cf11e0a1b11ae1")
WORKBOOK_TYPES = {
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml",
    "xlsm": "application/vnd.ms-excel.sheet.macroEnabled.main+xml",
}


def _office_format(b: bytes) -> str:
    # A shared container signature does not identify the application. Establish
    # the format before a content hash is registered across the organization.
    try:
        if b.startswith(OLE):
            with olefile.OleFileIO(BytesIO(b)) as ole:
                msg = ole.exists("__properties_version1.0")
                xls = ole.exists("Workbook") or ole.exists("Book")
                if msg != xls:
                    return "msg" if msg else "xls"
        elif b.startswith(b"PK\x03\x04"):
            with ZipFile(BytesIO(b)) as archive:
                info = archive.infolist()
                if len(info) > 2500 or sum(i.file_size for i in info) > 100 * 1024 * 1024:
                    raise ValueError("Bảng tính vượt giới hạn giải nén.")
                if any(
                    archive.namelist().count(key) != 1
                    for key in ("[Content_Types].xml", "xl/workbook.xml")
                ):
                    raise ValueError("Thiếu cấu trúc bảng tính.")
                if archive.getinfo("[Content_Types].xml").file_size > 1024 * 1024:
                    raise ValueError("Mô tả bảng tính quá lớn.")
                root = ElementTree.fromstring(archive.read("[Content_Types].xml"))
                declarations = [
                    node.get("ContentType")
                    for node in root
                    if node.get("PartName") == "/xl/workbook.xml"
                ]
                for kind, mime in WORKBOOK_TYPES.items():
                    if declarations == [mime]:
                        return kind
    except Exception:
        # OleFileIO, zipfile and XML decoders have different exception families.
        # Never return parser internals or client-provided metadata.
        raise ValueError("Cấu trúc tệp Office không hợp lệ hoặc vượt giới hạn.") from None
    raise ValueError("Không xác định được loại tệp Office.")


def file_name(name: str) -> str:
    return "".join(c for c in Path(name.replace("\\", "/")).name if c.isprintable())[:240]


def validated_type(name: str, b: bytes) -> str:
    ext = Path(name).suffix[1:].lower()
    if not b or len(b) > MAX_BYTES:
        raise ValueError("Tệp rỗng hoặc vượt 20 MiB.")
    if ext not in MIMES:
        raise ValueError("Định dạng chưa hỗ trợ.")
    if ext in ("xlsx", "xlsm", "xls", "msg"):
        if _office_format(b) != ext:
            raise ValueError("Nội dung Office không phù hợp phần mở rộng.")
    else:
        prefixes = {
            "pdf": b"%PDF-",
            "jpg": b"\xff\xd8\xff",
            "jpeg": b"\xff\xd8\xff",
            "png": b"\x89PNG\r\n\x1a\n",
        }
        if not b.startswith(prefixes[ext]):
            raise ValueError("Nội dung tệp không phù hợp phần mở rộng.")
    return MIMES[ext]


class LocalR2:
    def __init__(self):
        port = int(os.environ.get("ZEIKAN_R2_PORT", "18091"))
        self.client = httpx.Client(
            base_url=f"http://127.0.0.1:{port}/",
            headers={"Authorization": "Bearer " + (STATE / "r2.token").read_text().strip()},
            timeout=30,
            trust_env=False,
        )

    def put(self, key, data):
        self.client.put(key, content=data).raise_for_status()

    def read(self, key):
        return self.client.get(key).raise_for_status().content

    def ready(self):
        self.client.get("health").raise_for_status()


class PrivateR2:
    def __init__(self, cfg):
        import re

        import boto3

        account = cfg["R2_ACCOUNT_ID"]
        if not re.fullmatch("[0-9a-f]{32}", account):
            raise ValueError("R2 account ID is not valid.")
        self.bucket = cfg["R2_BUCKET"]
        self.client = boto3.client(
            "s3",
            region_name="auto",
            endpoint_url=f"https://{account}.r2.cloudflarestorage.com",
            aws_access_key_id=cfg["R2_ACCESS_KEY_ID"],
            aws_secret_access_key=cfg["R2_SECRET_ACCESS_KEY"],
        )

    def put(self, key, data):
        self.client.put_object(
            Bucket=self.bucket, Key=key, Body=data, ContentType="application/octet-stream"
        )

    def read(self, key):
        return self.client.get_object(Bucket=self.bucket, Key=key)["Body"].read(MAX_BYTES + 1)

    def ready(self):
        self.client.head_bucket(Bucket=self.bucket)


@lru_cache
def store():
    cfg = settings()
    mode = cfg.get("ZEIKAN_STORAGE", "local-r2")
    if mode == "local-r2":
        return LocalR2()
    if mode == "r2":
        return PrivateR2(cfg)
    raise ValueError("Unknown storage mode.")


def read_blob(blob):
    data = store().read(blob.object_key)
    if sha256(data).hexdigest() != blob.sha256 or len(data) != blob.size:
        raise ValueError("Tệp lưu trữ khác bản tiếp nhận.")
    return data
