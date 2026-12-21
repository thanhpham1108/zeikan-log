"""AHTN alignment via Phase 2A keys. Never infer leaf codes arithmetically."""

from regbase import *
from collections import defaultdict
import pyarrow.parquet as pq
from bisect import bisect_left, bisect_right

PHASE2A = HS / "data/processed/hs_codes.parquet"


class Inventory:
    def __init__(self, path=PHASE2A):
        self.data = {}
        self.prefix = defaultdict(list)
        self.section = defaultdict(list)
        for x in pq.read_table(
            path,
            columns="record_id hs_code chapter_code heading_code subheading_code node_id hierarchy_node_ids section_id nomenclature_version description_vi full_description_vi full_description_en effective_from effective_to source_id source_order unit".split(),
        ).to_pylist():
            c = x["hs_code"]
            if x["nomenclature_version"] != NOM or not re.fullmatch("[0-9]{8}", c) or c in self.data:
                raise ValueError("Check inventory edition and unique text keys")
            self.data[c] = x
            for size in (2, 4, 6, 8):
                self.prefix[c[:size]].append(c)
            self.section[x["section_id"]].append(c)
        self.order = sorted(self.data, key=lambda c: self.data[c]["source_order"])
        self.index = {c: i for i, c in enumerate(self.order)}
        if len(set(v["record_id"] for v in self.data.values())) != len(self.data):
            raise ValueError("Duplicate source record")

    def expand(self, expr):
        if expr.get("target_version", NOM) != NOM:
            raise ValueError("Wrong nomenclature")
        kind = expr["kind"]
        values = expr.get("codes", [])
        if kind in ("UNRESOLVED", "GENERAL_APPLICABILITY", "DESCRIPTION_ONLY", "STRUCTURAL"):
            return []
        if kind == "SECTION":
            if not expr.get("allow_descendants") or expr["section_id"] not in self.section:
                return []
            codes = list(self.section[expr["section_id"]])
        elif kind == "EXPLICIT_RANGE":
            if (
                len(values) != 2
                or len(values[0]) != len(values[1])
                or not all(self.prefix.get(c) for c in values)
            ):
                raise ValueError("Unknown endpoints")
            if not expr.get("allow_descendants") and len(values[0]) < 8:
                return []
            a = self.index[self.prefix[values[0]][0]]
            b = self.index[self.prefix[values[1]][-1]]
            if b < a:
                raise ValueError("Inverted range")
            codes = self.order[a : b + 1]
        elif kind == "DESCRIPTION_MATCH":
            if not expr.get("basis") or not all(x in self.data for x in values):
                raise ValueError("Explicit review basis required")
            codes = values
        elif kind in ("EXPLICIT_EXACT", "EXPLICIT_LIST", "EXPLICIT_PREFIX", "MIXED_CONDITIONS"):
            codes = []
            for c in values:
                if c not in self.prefix:
                    raise ValueError("Unknown HS " + c)
                if len(c) < 8 and not expr.get("allow_descendants"):
                    continue
                codes += self.prefix[c]
        else:
            raise ValueError("Unknown expression type")
        exclude = expr.get("exclude", [])
        if not all(x in self.prefix for x in exclude):
            raise ValueError("Unknown exclusion")
        return list(dict.fromkeys(c for c in codes if not any(c.startswith(y) for y in exclude)))


def canonical(token):
    token = norm(token)
    if re.fullmatch(r"(?i)chương\s+\d{1,2}", token):
        return token.split()[-1].zfill(2)
    if re.fullmatch(r"\d{2}(?:\.\d\d){1,3}|\d{4}(?:\.\d\d){1,2}|\d{4}\s\d\d\s\d\d|(?:\d{2}){1,4}", token):
        return re.sub(r"\D", "", token)
    return None


CODE = re.compile(
    r"(?<![\d.])(?:\d{4}\.\d\d(?:\.\d\d)?|\d\d\.\d\d(?:\.\d\d){0,2}|\d{8}|\d{6}|\d{4})(?!\d|\.\d)"
)


def read_codes(v):
    v = norm(v)
    if not v:
        return []
    if c := canonical(v):
        return [c]
    return list(dict.fromkeys(canonical(m[0]) for m in CODE.finditer(v)))


def compiled_scope(kind, codes, expand=False, **extra):
    return dict(kind=kind, codes=codes, allow_descendants=expand, target_version=NOM, **extra)


def split_code(cells, index):
    vals = [norm(s) for s in cells[index : index + 3]]
    if not vals or not re.fullmatch("[0-9]{4}", vals[0]):
        return None
    return "".join([vals[0]] + [s for s in vals[1:] if re.fullmatch("[0-9]{2}", s)])
