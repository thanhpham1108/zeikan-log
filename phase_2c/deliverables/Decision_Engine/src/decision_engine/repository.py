"""Read-only, content-pinned repositories. Build a replacement snapshot before swapping it in."""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from types import MappingProxyType
from typing import NamedTuple, Protocol

from .codec import (
    IntegrityError,
    canonical,
    digest,
    project_root,
    read,
    resources,
    strict_loads,
)
from .conditions import topological
from .registry import Registry

TABLE_FIELDS = {
    "hs_codes": "hs_code record_id full_description_vi description_vi unit source_id pdf_id pdf_page nomenclature_version effective_from effective_to",
    "sources": "source_id url",
    "rule_hs_mappings": "mapping_id rule_version_id record_id scope_id mapping_type effective_from effective_to verification_status",
    "scope_expressions": "scope_id provision_version_id original_expression_vi expression_type alignment_status",
    "rule_scopes": "rule_version_id scope_id",
    "regulatory_rules": "rule_version_id rule_id rule_hash effective_from effective_to verification_status",
    "regulatory_domains": "domain_id domain_name_vi",
    "document_types": "type_code name_vi",
    "phase1_attributes": "attribute_id table_name column_name business_name_vi",
}
A_TABLES = {"hs_codes", "sources"}
FIELDS = {k: v.split() for k, v in TABLE_FIELDS.items()}


def content_key(rows):
    h = hashlib.sha256()
    for v in sorted(rows):
        h.update(canonical(v).encode())
        h.update(b"\n")
    return h.hexdigest()


def parse_day(x):
    return x if type(x) is date else date.fromisoformat(x) if x else None


def hs_key(raw):
    if not isinstance(raw, str):
        return None
    raw = raw.strip()
    return (
        raw.replace(".", "")
        if re.fullmatch(r"(?:[0-9]{8}|[0-9]{4}\.[0-9]{2}\.[0-9]{2})", raw)
        else None
    )


class HS(NamedTuple):
    code: str
    record_id: str
    path: str
    label: str
    unit: str | None
    source_id: str
    pdf_id: str
    page: int
    version: str
    start: date
    end: date | None


class Mapping(NamedTuple):
    mapping_id: str
    source_version: str
    record_id: str
    scope_id: str
    method: str
    start: date
    end: date | None
    status: str


class Scope(NamedTuple):
    scope_id: str
    provision_id: str
    description: str
    kind: str
    alignment: str


class Repository(Protocol):
    def fetch(self, pins: dict) -> dict[str, list[tuple]]: ...


class LocalRepository:
    """Use actual Parquet from 2A and 2B. Never hydrate a missing table from invented data."""

    def __init__(self, root=None):
        self.root = Path(root).resolve() if root else project_root()

    def fetch(self, pins):
        import pyarrow as pa
        import pyarrow.parquet as pq

        def checked(key):
            x = pins["inputs"][key]
            b = (self.root / x["path"]).read_bytes()
            if hashlib.sha256(b).hexdigest() != x["sha256"]:
                raise IntegrityError("Nguồn khác bản kiểm toán " + key)
            return b

        for k in set(pins["inputs"]) - set(FIELDS):
            checked(k)
        data = {}
        for key, cols in FIELDS.items():
            t = pq.read_table(pa.BufferReader(checked(key)), columns=cols)
            data[key] = list(zip(*(t[k].to_pylist() for k in cols), strict=True))
        return data


class PostgresRepository:
    """For a DB-API psycopg connection to the audited staging tables, supplied by the caller."""

    def __init__(self, connection):
        self.connection = connection

    def fetch(self, pins):
        data = {}
        with self.connection.transaction(), self.connection.cursor() as c:
            c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            for table, fields in FIELDS.items():
                # Only compile-time table/field names, no SQL comes from case data.
                target = ("stage_" if table in A_TABLES else "") + table
                c.execute(
                    "SELECT " + ",".join('"' + x + '"' for x in fields) + ' FROM "' + target + '"'
                )
                seq = [tuple(r) for r in c.fetchall()]
                if content_key(seq) != pins["semantic"][table]:
                    raise IntegrityError("Bảng khác bản kiểm toán " + table)
                data[table] = seq
        return data


def unpack(bundle):
    return lambda p: bundle[p]


class Snapshot:
    def __init__(
        self,
        repository: Repository | None = None,
        *,
        bundle_dir=None,
        fixture=None,
        expected_digest=None,
    ):
        import fastjsonschema

        from .codec import json_schema
        from .registry import Rule

        home = Path(bundle_dir or resources()).resolve()
        rawpins = (home / "config/pins.json").read_bytes()
        self.identity = hashlib.sha256(rawpins).hexdigest()
        if not expected_digest:
            from .pin import RELEASE_DIGEST

            expected_digest = RELEASE_DIGEST
        if self.identity != expected_digest:
            raise IntegrityError("Phiên bản gói chưa được chọn hoặc sai dấu kiểm")
        pins = strict_loads(rawpins)
        bundle = {}
        for path, h in pins["resources"].items():
            f = (home / path).resolve()
            if not f.is_relative_to(home):
                raise IntegrityError("Đường dẫn nguồn sai")
            b = f.read_bytes()
            if hashlib.sha256(b).hexdigest() != h:
                raise IntegrityError("Gói đã thay đổi " + path)
            bundle[path] = strict_loads(b)
        self.fixture = fixture is not None
        self.cutoff = parse_day(pins["cutoff"])
        self.version = pins["nomenclature"]
        self.rule_release = pins["release"]
        self.pins = pins
        self.codes = bundle["config/codes.json"]
        self.attrs = bundle["config/phase1.json"]
        self.labels = bundle["config/facts_vi.json"]
        self.domains = bundle["config/domains.json"]
        self.doc_types = bundle["config/document_types.json"]
        self.hs_pages = bundle["config/hs_pages.json"]["changes"]
        self.evidence = bundle["config/evidence.json"]
        self.special = bundle["config/special.json"]
        self.known_at = datetime.fromisoformat(self.special["known_at"])
        self.scope_refs = bundle["config/scope_citations.json"]
        self.formulas = {f["formula_id"]: f for f in bundle["rules/formulas.json"]}
        self.formula_order = topological({k: f["dependencies"] for k, f in self.formulas.items()})
        if len(self.formulas) != len(bundle["rules/formulas.json"]):
            raise IntegrityError("Trùng công thức")
        if any(
            not set(x["references"]) <= self.evidence.keys()
            or not set(x["attributes"]) <= self.attrs.keys()
            for x in self.formulas.values()
        ):
            raise IntegrityError("Sai tham chiếu công thức")
        self.tables = bundle["rules/decisions.json"]
        self.tech = bundle["rules/technical.json"]
        legal = bundle["rules/phase2b.json"] + bundle["rules/amendments.json"]
        if self.fixture:
            if repository is not None:
                raise ValueError("Tách kho giả lập và kho nghiên cứu")
            fake = read(fixture)
            if fake.get("mode") != "FIXTURE":
                raise ValueError("Thiếu nhãn giả lập")
            self.identity = "FIXTURE-" + digest(fake)
            self.version = fake["nomenclature"]
            data = fake["tables"]
            legal = fake["rules"]
            self.evidence = {
                **{k: v for k, v in self.evidence.items() if not k.startswith("PV-")},
                **fake["evidence"],
            }
            self.scope_refs = {"sources": {}, "locations": {}}
            self.hs_pages = {}
            self.rule_release = "FIXTURE-1"
        else:
            repo = repository or LocalRepository()
            data = repo.fetch(pins)
            if not isinstance(repo, (LocalRepository, PostgresRepository)):
                if set(data) != set(FIELDS) or any(
                    content_key(data[t]) != pins["semantic"][t] for t in data
                ):
                    raise IntegrityError("Kho ngoài khác bản đã kiểm toán")
            if (
                dict(data["regulatory_domains"]) != self.domains
                or dict(data["document_types"]) != self.doc_types
            ):
                raise IntegrityError("Sai danh mục mở rộng")
            if {r[0]: list(r[1:]) for r in data["phase1_attributes"]} != {
                k: [a["table"], a["column"], a["vi"]] for k, a in self.attrs.items()
            }:
                raise IntegrityError("Lệch chỉ tiêu Phase 1")

        def loadrows(k, cls, idx):
            typed = []
            for t in data[k]:
                x = list(t)
                for i in idx:
                    x[i] = parse_day(x[i])
                typed.append(cls(*x))
            return typed

        self.hs = {x.code: x for x in loadrows("hs_codes", HS, (9, 10))}
        self.sources = dict(data["sources"])
        self.scopes = {s[0]: Scope(*s) for s in data["scope_expressions"]}
        if any(
            s.provision_id not in self.evidence
            and s.provision_id not in self.scope_refs["locations"]
            for s in self.scopes.values()
        ):
            raise IntegrityError("Thiếu định vị căn cứ phạm vi")
        self.mapping = defaultdict(list)
        self.scope_rules = defaultdict(set)
        self.by_record = {row.record_id: row.code for row in self.hs.values()}
        self.mapped_versions = set()
        for x in loadrows("rule_hs_mappings", Mapping, (5, 6)):
            self.mapping[self.by_record[x.record_id]].append(x)
            self.mapped_versions.add(x.source_version)
        for k, x in data["rule_scopes"]:
            self.scope_rules[x].add(k)
        self.mapping = MappingProxyType(
            {k: tuple(sorted(z, key=lambda m: m.mapping_id)) for k, z in self.mapping.items()}
        )
        self.scope_rules = MappingProxyType({k: frozenset(z) for k, z in self.scope_rules.items()})
        all_rules = [*self.tech, *legal]
        spec = bundle["schemas/rule.schema.json"]
        if spec != json_schema(Rule):
            raise IntegrityError("Kiểu quy tắc và JSON Schema khác nhau")
        validator = fastjsonschema.compile(spec, use_default=False)
        for r in all_rules:
            validator(r)
        self.registry = Registry(
            all_rules,
            attributes=self.attrs,
            facts=set(self.labels) | set(bundle["config/features.json"]),
            evidence=self.evidence,
            domains=self.domains,
            handlers={"validation", "regulatory"},
            document_types=self.doc_types,
        )
        expected = {x[0]: x[1] for x in data["regulatory_rules"]}
        if {
            r.source_version_id: r.rule_id
            for r in self.registry.rules.values()
            if r.handler == "regulatory"
        } != expected:
            raise IntegrityError("Sai khóa phiên bản 2B")
        self.regulations = tuple(
            sorted(
                (r for r in self.registry.rules.values() if r.handler == "regulatory"),
                key=lambda r: (r.rule_id, r.rule_version),
            )
        )
        self.requirements = {d.requirement_id: d for r in self.regulations for d in r.requirements}
        self.versions = {
            "snapshot": self.identity,
            "catalog": self.rule_release,
            "hs": self.version,
            "phase_1": pins["phase1"] if not self.fixture else "FIXTURE",
            "regulatory": pins["regulatory"] if not self.fixture else "FIXTURE",
            "cutoff": str(self.cutoff),
            "models": "1.0",
            "regulatory_manifest": pins["inputs"]["manifest_b"]["sha256"]
            if not self.fixture
            else "FIXTURE",
            "currency_reference": self.codes["currency_publication"],
            "references": pins["resources"]["config/evidence.json"],
            "formulas": pins["resources"]["rules/formulas.json"],
        }
        self._check_tables()

    def _check_tables(self):
        from itertools import product

        seen = set()
        for t in self.tables:
            if t["id"] in seen:
                raise IntegrityError("Trùng bảng quyết định")
            seen.add(t["id"])
            dims = t["dimensions"]
            expected = set(product(*dims.values()))
            matched = set()
            for r in t["rows"]:
                key = tuple(r["when"][k] for k in dims)
                if key not in expected or key in matched or not r["outcome"]:
                    raise IntegrityError("Bảng chồng lấn hoặc giá trị lạ")
                matched.add(key)
            if expected != matched:
                raise IntegrityError("Bảng quyết định chưa đủ")
            if not self.fixture and not set(t["rules"]) <= (
                set(self.registry.versions) | set(self.formulas)
            ):
                raise IntegrityError("Khóa bảng quyết định sai")
        self._choices = {
            t["id"]: {tuple(sorted(r["when"].items())): r["outcome"] for r in t["rows"]}
            for t in self.tables
        }

    def decide(self, table, **facts):
        try:
            return self._choices[table][tuple(sorted(facts.items()))]
        except KeyError as e:
            raise ValueError("Tổ hợp không hợp lệ cho " + table) from e

    def citation(self, key):
        if key in self.evidence:
            return self.evidence[key]
        source, loc = self.scope_refs["locations"][key]
        return dict(
            self.scope_refs["sources"][source],
            reference_id=key,
            provision_id=key,
            article=loc,
            claim_vi="Vị trí của phạm vi hàng trong danh mục nguồn. Đối chiếu mô tả, ghi chú và ngoại lệ.",
            limitations_vi="Liên kết mã là ứng viên, cần thẩm định đúng phiên bản và nội dung.",
        )

    def in_period(self, key, on):
        rec = self.citation(key)
        return bool(
            on
            and (not rec["effective_from"] or rec["effective_from"] <= str(on))
            and (not rec["effective_to"] or str(on) < rec["effective_to"])
        )

    def lookup(self, raw, version, on):
        code = hs_key(raw)
        if not code:
            return "INVALID_FORMAT", None
        if not version or not on:
            return "INSUFFICIENT_INFORMATION", None
        if version != self.version:
            return "UNSUPPORTED_VERSION", None
        entry = self.hs.get(code)
        if not entry:
            return "NOT_IN_SNAPSHOT", None
        if not entry.start <= on or (entry.end and on >= entry.end):
            return "OUT_OF_PERIOD", None
        return "MATCH", entry

    def hs_view(self, entry):
        if not entry:
            return None
        pages = self.hs_pages.get(entry.code, {}).get("pages", [entry.page])
        return dict(
            hs_code=entry.code,
            record_id=entry.record_id,
            label_vi=entry.label,
            path_vi=entry.path,
            unit=entry.unit,
            version=entry.version,
            pages=pages,
            source=self.sources.get(entry.pdf_id, "") + "#page=" + str(entry.page),
        )
