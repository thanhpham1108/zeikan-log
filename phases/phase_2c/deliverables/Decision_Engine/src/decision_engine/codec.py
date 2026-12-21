"""Stable, strict JSON I/O shared by CLI, evidence and replay."""

from __future__ import annotations

import hashlib
import json
import os
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pydantic import BaseModel


class IntegrityError(ValueError):
    pass


def json_default(x):
    if isinstance(x, Decimal):
        return format(x, "f")
    if isinstance(x, (date, datetime)):
        return x.isoformat()
    if isinstance(x, BaseModel):
        return x.model_dump(mode="json")
    raise TypeError("Kiểu không hỗ trợ " + type(x).__name__)


def canonical(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
        default=json_default,
    )


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def sha_file(p):
    with Path(p).open("rb") as r:
        return hashlib.file_digest(r, "sha256").hexdigest()


def strict_loads(data):
    def reject(s):
        raise ValueError("JSON có số thực hoặc giá trị không hữu hạn. Dùng chuỗi thập phân")

    def pairs(items):
        out = {}
        for k, v in items:
            if k in out:
                raise ValueError("Khóa JSON trùng lặp")
            out[k] = v
        return out

    try:
        return json.loads(data, object_pairs_hook=pairs, parse_constant=reject, parse_float=reject)
    except RecursionError as e:
        raise ValueError("JSON quá sâu") from e


def read(path):
    return strict_loads(Path(path).read_bytes())


def resources():
    folder = Path(__file__).resolve().parent
    return folder if (folder / "rules").is_dir() else folder.parents[1]


def project_root():
    if os.environ.get("ZEIKAN_PROJECT_ROOT"):
        return Path(os.environ["ZEIKAN_PROJECT_ROOT"]).resolve()
    for base in (Path.cwd().resolve(), Path(__file__).resolve().parent):
        for p in (base, *base.parents):
            if (p / "phase_2b/deliverables/Regulatory_Dataset").is_dir() and (
                p / "vietnam-hs-codes"
            ).is_dir():
                return p
    raise FileNotFoundError(
        "Không tìm thấy Phase 2A và 2B. Đặt ZEIKAN_PROJECT_ROOT hoặc chạy thử bằng fixture."
    )


def json_schema(model, mode="validation"):
    body = model.model_json_schema(mode=mode, ref_template="#/definitions/{model}")
    if "$defs" in body:
        body["definitions"] = body.pop("$defs")
    return {"$schema": "http://json-schema.org/draft-07/schema#", **body}
