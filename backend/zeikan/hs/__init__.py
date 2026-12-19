"""Offline lookup and conversational retrieval for Vietnam's HS nomenclature."""

from __future__ import annotations

import re
import unicodedata
from bisect import bisect_left
from collections import Counter
from csv import DictReader
from dataclasses import dataclass
from functools import lru_cache
from math import log
from pathlib import Path
from typing import TypedDict

__all__ = ["lookup", "respond"]

_RELEASE = "AHTN 2022 · Thông tư 31/2022/TT-BTC · áp dụng từ 30/12/2022"
_DIRECTORY = Path(__file__).parent
_LIMIT = 6
_CODE_TEXT = r"(?:[0-9]{4}[. -][0-9]{2}(?:[. -][0-9]{2})?|[0-9]{2}[. -][0-9]{2}|[0-9]{2,8})"
_CODE_LABEL = (
    r"\b(?:ma(?: so)? hs(?: code)?|hs(?: code)?|ma(?: so)?|tien to|nhom|chuong)"
    r"\s*[:#]?\s*[(\[«“\"']?\s*"
)
_CODE_SUFFIX = r"(?:[-./]*\w)"
_CODE_CONTINUATION = rf"(?:{_CODE_SUFFIX}|[ ]\d)"
_CODE_AFTER_LABEL = re.compile(rf"{_CODE_LABEL}({_CODE_TEXT})(?!{_CODE_CONTINUATION})")
_CODE_WITH_SUFFIX = re.compile(
    rf"(?:^\s*(?:[0-9]{{8}}|[0-9]{{4}}(?:[. -][0-9]{{2}}){{2}})"
    rf"|{_CODE_LABEL}{_CODE_TEXT})(?={_CODE_SUFFIX})"
)
_MATERIAL = r"(?:bong|cotton|polyeste(?:r)?|nylon|len|lanh|lua|spandex)"
_EXCLUDED_PROPERTY = re.compile(
    # Match negative material predicates. Preserve established descriptions such
    # as "không dệt" and "chưa khử caffeine" when no material is being excluded.
    rf"\b(?:khong\s+(?:phai|co|chua|pha|gom|su dung|dung|bang|{_MATERIAL})\b|"
    r"khong\s+(?:duoc\s+)?(?:lam|may|det|san\s+xuat|che\s+tao)\s+(?:tu|bang)\b|"
    r"(?:loai\s+tru|ngoai\s+tru)\b|"
    r"(?:not|never|doesn['’]t|don['’]t)\s+(?:been\s+)?"
    r"(?:contain(?:ing|s)?\b|(?:made|woven|knit(?:ted)?|manufactured)\s+(?:of|from|with)\b)|"
    rf"(?:no|not|without|excluding|free\s+(?:of|from))[-\s]+{_MATERIAL}\b|"
    rf"{_MATERIAL}\s*[-:]\s*(?:free|khong)\b)"
    rf"|(?<![\d.,])0(?:[.,]0+)?\s*%\s*{_MATERIAL}\b"
)
_STOP = frozenset(
    "a ai anh ban biet bao ben bao bon can cai cac ca cho chieu chi chung cua co con"
    " day dang den de duoc gi giup hang hay hoi hs ke la lam loai ly ma minh mot muon"
    " nao nay nhe nhu nhung nhap nhom phai phan ro so su tai thac tham thi theo the"
    " tin toi tra trong tu van va ve voi xuat xem xin sen thuoc dung code"
    " hang hoa giac the nao khong co the la tim kiem that vay tuong ung check please"
    " the a an of for in with to which what other and or nl".split()
)
_ALIASES = (
    (r"\bao (?:thun|phong|t\s*shirt)\b|\bt\s*shirts?\b", "ao t shirt"),
    (r"\b(?:cotton|vai soi bong)\b", "bong"),
    (r"\b(?:det thoi|woven)\b", "det thoi"),
    (r"\b(?:knit(?:ted)?|crochet(?:ed)?)\b", "det kim"),
    (r"\bvai khong det\b", "san pham khong det"),
    (r"\bphu kien (?:cua )?(?:khoa (?:keo|zip)|zipper)\b", "bo phan khoa keo"),
    (r"\bkhoa zip\b|\bzippers?\b", "khoa keo"),
    (r"\b(?:smartphone|dien thoai thong minh)\b", "dien thoai thong minh"),
    (r"\b(?:laptop|notebook computer)\b", "may tinh xach tay"),
    (r"\b(?:polyester|polyeste)\b", "polyester"),
    (r"\bca phe rang\b", "ca phe da rang"),
    (r"\bkhu chat caffeine\b", "khu caffeine"),
)
_FOLLOW_UP = re.compile(
    r"^(?:con neu|neu|no|chung|hang do|loai do|san pham do|mat hang do|ca hai|"
    r"them thong tin|bo sung)\b|\b(?:thi sao|thi the nao|ma nao phu hop hon)\b"
)
_ATTRIBUTE = re.compile(
    r"^(?:gom\s+|bang\s+|la\s+|thanh phan\s+|dung de\s+|loai\s+|"
    r"det (?:kim|thoi|moc)\b|\d+\s*%|\d+\s*g\s*/|"
    r"(?:chua|da)\s+(?:tay|nhuom|in|phu)\b|(?:danh cho\s+)?(?:nam|nu|tre em)\b|"
    r"(?:bong|cotton|polyeste(?:r)?|nylon|len|lanh|lua|spandex)(?:\s|[.!?])*$)"
)
_NEW_ITEM = re.compile(r"^(?:con|the con|doi sang|tra tiep|nhom khac)\s+")
_TEXTILE = re.compile(r"\b(?:vai|soi|chi may|det thoi|det kim|det moc|bong|polyester|nylon)\b")
_APPAREL = re.compile(r"\b(?:ao|quan dai|quan ngan|quan jean|vay|do bo|quan ao)\b")
_FOOTWEAR = re.compile(r"\b(?:giay da|dep da|boots|shoes|sneakers)\b")
_SPECIFICATION = re.compile(r"\b(?:doi|trong luong|khoi luong|kich thuoc|cong suat)\b")


class Candidate(TypedDict):
    code: str
    description: str
    source: str
    release: str


class Reply(TypedDict):
    answer: str
    candidates: list[Candidate]
    questions: list[str]


@dataclass(frozen=True)
class Entry:
    code: str
    vietnamese: str
    english: str
    source: str

    def candidate(self) -> Candidate:
        return {
            "code": self.code,
            "description": self.vietnamese,
            "source": self.source,
            "release": _RELEASE,
        }


@lru_cache(maxsize=1)
def _catalog() -> tuple[dict[str, Entry], tuple[str, ...]]:
    urls = (_DIRECTORY / "sources.txt").read_text(encoding="utf-8").splitlines()
    with (_DIRECTORY / "ahtn2022.tsv").open(encoding="utf-8", newline="") as stream:
        entries = {
            row["code"]: Entry(
                row["code"],
                row["vietnamese"],
                row["english"],
                f"{urls[int(row['issue'])]}#page={row['page']}",
            )
            for row in DictReader(stream, delimiter="\t")
        }
    return entries, tuple(sorted(entries))


def _code(text: str) -> str | None:
    text = text.strip()
    if not re.fullmatch(_CODE_TEXT, text):
        return None
    return re.sub(r"[^0-9]", "", text)


def lookup(code: str) -> Candidate | None:
    """Return the referenced eight-digit entry, preserving any leading zero."""
    normalized = _code(code)
    if normalized is None or len(normalized) != 8:
        return None
    entry = _catalog()[0].get(normalized)
    return entry.candidate() if entry else None


def _fold(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower().replace("đ", "d"))
    return "".join(char for char in text if not unicodedata.combining(char))


def _search_text(text: str) -> str:
    folded = " ".join(re.findall(r"[a-z]+|[0-9]+", _fold(text)))
    for pattern, replacement in _ALIASES:
        folded = re.sub(pattern, replacement, folded)
    return folded


def _tokens(text: str) -> tuple[str, ...]:
    return tuple(term for term in text.split() if term not in _STOP and not term.isdigit())


@dataclass(frozen=True)
class SearchEntry:
    entry: Entry
    terms: frozenset[str]
    heading_terms: frozenset[str]
    heading_phrases: frozenset[tuple[str, str]]
    detail_terms: frozenset[str]
    phrases: frozenset[tuple[str, str]]
    detail_phrases: frozenset[tuple[str, str]]


@lru_cache(maxsize=1)
def _index() -> tuple[list[SearchEntry], dict[str, float]]:
    items = []
    frequency: Counter[str] = Counter()
    for entry in _catalog()[0].values():
        segments = [_tokens(_search_text(segment)) for segment in entry.vietnamese.split(" › ")]
        english = _tokens(_search_text(entry.english))
        terms = frozenset(term for segment in [*segments, english] for term in segment)
        heading_terms = frozenset(segments[0][:7])
        heading_phrases = frozenset(zip(segments[0], segments[0][1:]))
        detail_terms = frozenset(term for segment in segments[1:] for term in segment)
        phrases = frozenset(
            pair for segment in [*segments, english] for pair in zip(segment, segment[1:])
        )
        detail_phrases = frozenset(
            pair for segment in segments[1:] for pair in zip(segment, segment[1:])
        )
        frequency.update(terms)
        items.append(
            SearchEntry(
                entry, terms, heading_terms, heading_phrases, detail_terms, phrases, detail_phrases
            )
        )
    return items, {term: log(1 + len(items) / count) for term, count in frequency.items()}


def _context(question: str, history: list[dict]) -> str:
    current = _fold(question).strip()
    if not (_FOLLOW_UP.search(current) or _ATTRIBUTE.search(_NEW_ITEM.sub("", current))):
        return question
    if _NEW_ITEM.search(current):
        remainder = _NEW_ITEM.sub("", current)
        if not (_ATTRIBUTE.search(remainder) or remainder.startswith("neu ")):
            return question

    previous_questions = []
    for message in reversed(history[-12:]):
        if message.get("role") != "user" or not isinstance(message.get("content"), str):
            continue
        previous = message["content"].strip()
        if not previous or previous == question:
            continue
        if _query_code(previous):
            break
        previous_questions.append(previous)
        folded = _fold(previous)
        if not (_FOLLOW_UP.search(folded) or _ATTRIBUTE.search(folded)):
            return " ".join([*reversed(previous_questions), question])
    return question


def _query_code(question: str) -> str | None:
    raw = question.strip().strip("!?.,;()[]«»“”\"'")
    direct = _code(raw)
    if direct and len(direct) in {2, 4, 6, 8}:
        return direct
    match = _CODE_AFTER_LABEL.search(_fold(raw))
    if not match:
        return None
    code = _code(match[1])
    if code and (len(code) in {2, 4, 6, 8} or "tien to" in _fold(raw)):
        return code
    return None


def _search(text: str) -> list[Candidate]:
    original = unicodedata.normalize("NFC", text.lower())
    text = _search_text(text)
    terms = _tokens(text)
    if not terms:
        return []
    items, weights = _index()
    query = frozenset(terms)
    query_phrases = frozenset(zip(terms, terms[1:]))
    candidates = []
    apparel = _APPAREL.search(text)
    woven = "det thoi" in text
    knitted = "det kim" in text or "det moc" in text
    opposite_apparel = "61" if woven and not knitted else "62" if knitted and not woven else ""
    paper = "giấy" in original
    footwear = ("giày" in original or _FOOTWEAR.search(text)) and not paper
    # A single generic fragment from a longer question cannot supply evidence for a match.
    minimum_matches = 1 if len(query) == 1 else 2
    for item in items:
        chapter = item.entry.code[:2]
        if apparel and chapter == opposite_apparel:
            continue
        matched = item.terms & query
        if len(matched) < minimum_matches:
            continue
        weight = sum(weights[term] for term in sorted(matched))
        heading_weight = sum(weights[term] for term in sorted(item.heading_terms & matched))
        heading_phrase_weight = sum(
            weights[a] + weights[b] for a, b in sorted(item.heading_phrases & query_phrases)
        )
        detail_weight = sum(weights[term] for term in sorted(item.detail_terms & matched))
        phrase_weight = sum(
            weights[a] + weights[b] for a, b in sorted(item.phrases & query_phrases)
        )
        detail_phrase_weight = sum(
            weights[a] + weights[b] for a, b in sorted(item.detail_phrases & query_phrases)
        )
        score = (
            weight
            + 0.65 * heading_weight
            + 0.65 * heading_phrase_weight
            + 0.4 * detail_weight
            + 0.9 * phrase_weight
            + 0.6 * detail_phrase_weight
        )
        if (footwear and chapter == "64") or (paper and chapter == "48"):
            score *= 1.4
        candidates.append((score, item.entry.code, item.entry))
    candidates.sort(key=lambda item: (-item[0], item[1]))
    if not candidates:
        return []
    cutoff = candidates[0][0] * 0.64
    selected = []
    selected_groups: Counter[str] = Counter()
    for score, _, entry in candidates:
        if score < cutoff:
            break
        if selected_groups[entry.code[:4]] == 3:
            continue
        selected_groups[entry.code[:4]] += 1
        selected.append(entry.candidate())
        if len(selected) == _LIMIT:
            break
    return selected


def _questions(query: str, candidates: list[Candidate]) -> list[str]:
    folded = _fold(query)
    chapters = {item["code"][:2] for item in candidates}
    textile = _TEXTILE.search(folded) or bool(
        chapters & {str(chapter) for chapter in range(50, 61)}
    )
    apparel = _APPAREL.search(folded) or bool(chapters & {"61", "62"})
    questions = []
    if apparel or textile:
        if not re.search(r"\bdet (?:kim|thoi|moc)\b|\bkhong det\b", folded):
            questions.append("Hàng dệt kim, dệt móc, dệt thoi hay không dệt?")
        if not re.search(r"\d+\s*%", folded):
            questions.append(
                "Thành phần xơ là gì và tỷ lệ phần trăm theo khối lượng của từng loại là bao nhiêu?"
            )
        if apparel and not re.search(r"\b(?:nam|nu|tre em)\b", folded):
            questions.append("Đây là loại trang phục gì, dành cho nam, nữ hay trẻ em?")
        if textile and not apparel and not _SPECIFICATION.search(folded):
            questions.append(
                "Hàng là xơ, sợi hay vải? Nếu là vải, định lượng g/m² và tình trạng nhuộm, in hoặc phủ là gì?"
            )
    elif chapters & {"84", "85", "90"}:
        questions.append("Thiết bị có chức năng chính, model và thông số kỹ thuật nào?")
        questions.append("Hàng là thiết bị hoàn chỉnh hay bộ phận rời?")
    elif "64" in chapters:
        questions.append("Vật liệu mặt ngoài của mũ giày và đế ngoài là gì?")
        questions.append("Giày có che mắt cá chân hay dùng chuyên cho thể thao không?")
    else:
        questions.append("Tên hàng cụ thể, thành phần hoặc chất liệu và công dụng chính là gì?")
    return questions[:3]


def respond(question: str, history: list[dict]) -> Reply:
    """Retrieve applicable catalog text and request details for a Vietnamese query."""
    if re.fullmatch(
        r"(?:xin\s+)?(?:cam on|chao|hello|hi|thanks|thank you)(?:\s+(?:ban|nhe))*[.!]*",
        _fold(question.strip()),
    ):
        return {
            "answer": "Bạn có thể nhập tên hàng, mô tả hàng hoặc mã HS cần tra cứu.",
            "candidates": [],
            "questions": [],
        }
    code = _query_code(question)
    if code:
        if len(code) == 8:
            entry = lookup(code)
            if entry:
                return {
                    "answer": f"Mã {code} có trong Danh mục AHTN 2022 của Việt Nam. "
                    "Đối chiếu mô tả và chú giải trong nguồn với hàng thực tế trước khi khai báo.",
                    "candidates": [entry],
                    "questions": [],
                }
            return {
                "answer": f"Không tìm thấy mã {code} trong Danh mục AHTN 2022 đã lưu.",
                "candidates": [],
                "questions": [
                    "Bạn có thể kiểm tra lại đủ 8 chữ số hoặc gửi mô tả hàng để tra cứu không?"
                ],
            }
        entries, codes = _catalog()
        first = bisect_left(codes, code)
        last = bisect_left(codes, code + ":")
        found = [entries[key].candidate() for key in codes[first : min(last, first + _LIMIT)]]
        if found:
            return {
                "answer": f"Tiền tố {code} có {last - first} mã 8 số trong Danh mục AHTN 2022. "
                f"Hiển thị {len(found)} mã đầu theo thứ tự danh mục.",
                "candidates": found,
                "questions": _questions(question, found),
            }
        return {
            "answer": f"Không tìm thấy tiền tố {code} trong Danh mục AHTN 2022 đã lưu.",
            "candidates": [],
            "questions": ["Bạn có thể gửi mã khác hoặc mô tả hàng để tra cứu không?"],
        }

    if _CODE_WITH_SUFFIX.search(_fold(question)):
        return {
            "answer": "Mã HS trong câu hỏi có ký tự dính liền với phần số.",
            "candidates": [],
            "questions": ["Bạn có thể gửi lại mã HS hoặc mô tả hàng cần tra cứu không?"],
        }

    query = _context(question, history)
    if _EXCLUDED_PROPERTY.search(_fold(query)):
        return {
            "answer": "Mô tả có điều kiện loại trừ. Cần xác định các đặc tính thực tế để đối chiếu mã.",
            "candidates": [],
            "questions": ["Hàng thực tế có thành phần, vật liệu và đặc tính kỹ thuật nào?"],
        }
    candidates = _search(query)
    answer = (
        f"Tìm thấy {len(candidates)} mã để đối chiếu theo mô tả trong Danh mục AHTN 2022 của Việt Nam. "
        "Cần đối chiếu chú giải và đặc tính hàng thực tế trước khi khai báo."
        if candidates
        else "Chưa tìm thấy mã phù hợp từ mô tả hiện tại trong Danh mục AHTN 2022 của Việt Nam."
    )
    return {"answer": answer, "candidates": candidates, "questions": _questions(query, candidates)}
