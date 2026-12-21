"""Offline lexical baseline. No network, embeddings or inferred class labels."""

import math
import re
import unicodedata
from bisect import bisect_left
from collections import Counter, defaultdict
from functools import lru_cache


def tokens(s):
    s = unicodedata.normalize("NFD", s.lower().replace("đ", "d"))
    return re.findall("[a-z0-9]+", "".join(x for x in s if not unicodedata.combining(x)))


def features(s):
    words = tokens(s)
    return words + [" ".join(words[i : i + n]) for n in (2, 3) for i in range(len(words) - n + 1)]


class FlatBM25:
    """Original whole-path benchmark, retained for direct comparison."""

    def __init__(self, lines):
        self.rows = {r["hs_code"]: r for r in lines}
        self.post = defaultdict(list)
        self.size = {}
        for k, r in self.rows.items():
            words = features(r["full_description_vi"]) + features(r["full_description_en"])
            self.size[k] = len(words)
            for w, count in Counter(words).items():
                self.post[w].append((k, count))
        self.avg = sum(self.size.values()) / len(self.size)

    def search(self, q, limit=10):
        digits = re.sub(r"[.\s]", "", q)
        if re.fullmatch("[0-9]{1,8}", digits):
            if len(digits) == 8:
                return [digits] if digits in self.rows else []
            return [k for k in self.rows if k.startswith(digits)][:limit]
        scores = Counter()
        for w in dict.fromkeys(features(q)):
            hits = self.post.get(w, [])
            idf = math.log1p((len(self.rows) - len(hits) + 0.5) / (len(hits) + 0.5))
            for k, f in hits:
                scores[k] += (
                    (1 + w.count(" "))
                    * idf
                    * f
                    * 2.2
                    / (f + 1.2 * (0.25 + 0.75 * self.size[k] / self.avg))
                )
        return sorted(scores, key=lambda k: (-scores[k], k))[:limit]


# Orthographic normalization is confined to the searchable copy of the text.
def words(text):
    folded = " ".join(tokens(text))
    folded = re.sub(r"\bac quy\b", "ac qui", folded)
    folded = re.sub(r"\b([0-9]+)(mm|cm|v|w|kv|kw|ah|mah|kg|mg|ml)\b", r"\1 \2", folded)
    return folded.split()


def terms(parts):
    for i, word in enumerate(parts):
        yield word
        for n in (2, 3):
            if i + n <= len(parts):
                yield " ".join(parts[i : i + n])


def _digits(text):
    """Accept a structural prefix or a dotted display version, never guess missing digits."""
    compact = re.sub(r"\s+", "", text)
    if re.fullmatch(r"[0-9]{1,8}|[0-9]{2}\.[0-9]{2}|[0-9]{4}\.[0-9]{2}(?:\.[0-9]{2})?", compact):
        return compact.replace(".", "")
    return None


def _node(text):
    """BM25-style local frequency normalized per printed label. N-grams never cross labels."""
    parts = words(text)
    counts = Counter(terms(parts))
    starts = {" ".join(parts[:n]) for n in (1, 2, 3)}
    weighted = {}
    for w, f in counts.items():
        norm = 1.4 * f / (f + 0.4 * (0.8 + 0.2 * len(parts) / 10))
        weighted[w] = norm * (1.25 if w in starts else 1)
    return parts, weighted


class Index:
    """Rank matched labels in the two languages along each path. No classification rules."""

    generic = {"loai khac", "khac", "other", "others", "bo phan", "parts"}

    def __init__(self, lines):
        self.rows = {r["hs_code"]: r for r in lines}
        self.codes = sorted(self.rows)

    def _prepare(self):
        # Numeric lookups use the sorted codes without materializing the text index.
        if hasattr(self, "idf"):
            return
        self.post = defaultdict(list)
        self.starts = defaultdict(list)
        node = lru_cache(None)(_node)
        for code in self.codes:
            row = self.rows[code]
            best = {}
            short = set()
            for language in ("vi", "en"):
                for depth, text in enumerate(row["hierarchy_path_" + language]):
                    parts, weights = node(text)
                    if depth >= 2 and 0 < len(parts) <= 5:
                        for n in range(1, len(parts) + 1):
                            short.add((" ".join(parts[:n]), len(parts)))
                    for w, score in weights.items():
                        # Each term contributes at its strongest location. Limit influence of
                        # chapter / section titles and copy-pasted parent context.
                        best[w] = max(best.get(w, 0), score * (0.17 if depth < 2 else 1))
            for w, weight in best.items():
                self.post[w].append((code, weight))
            for start, length in sorted(short):
                self.starts[start].append((code, length))
        node.cache_clear()
        self.idf = {
            w: math.log1p((len(self.codes) - len(hits) + 0.5) / (len(hits) + 0.5))
            for w, hits in self.post.items()
        }

    def expand(self, query):
        """Surface search vocabulary only. Keep the caller's original query and official text."""
        self._prepare()
        text = " ".join(words(query))
        text = re.sub(r"^binh ac qui\b", "ac qui", text)
        if "ac qui" in text and not re.search(
            r"\bđể\b", unicodedata.normalize("NFC", query).casefold()
        ):
            text = re.sub(r"\bde xe\b", "khoi dong xe", text)
        text = re.sub(r"\bao thun\b", "ao phong", text)
        text = re.sub(r"\bpvc\b", "poly vinyl chloride", text)
        # A narrow plural fallback when the literal form never occurs (e.g. charger).
        return [
            w + "s"
            if w.isalpha() and len(w) > 3 and w not in self.post and w + "s" in self.post
            else w
            for w in text.split()
        ]

    def search(self, q, limit=10, *, prefix=""):
        if not isinstance(limit, int) or limit < 1:
            raise ValueError("limit must be a positive integer")
        scope = _digits(prefix) if prefix else ""
        if scope is None:
            raise ValueError("invalid HS prefix")
        numeric = _digits(q)
        if numeric is not None:
            if not (numeric.startswith(scope) or scope.startswith(numeric)):
                return []
            key = max((numeric, scope), key=len)
            start = bisect_left(self.codes, key)
            end = bisect_left(self.codes, key + ":")
            return self.codes[start : min(end, start + limit)]
        if not q.strip() or re.fullmatch(r"[\W\d_]+", q):
            return []
        parts = self.expand(q)
        normalized = " ".join(parts)
        if normalized in self.generic:
            if not scope:
                return []
            # Under a known parent, require the whole generic label instead
            # of also matching e.g. "Loại thuần chủng" by the single word "loại".
            return sorted(
                {
                    code
                    for code, n in self.starts.get(normalized, ())
                    if n == len(parts) and code.startswith(scope)
                }
            )[:limit]
        scores = Counter()
        # Track distinct content words across levels so the order in which two
        # attributes were supplied cannot dominate a more complete match.
        lexical_hits = Counter()
        requested = {w for w in parts if len(w) > 1 and not w.isdigit()}
        starts = {" ".join(parts[:n]) for n in (1, 2, 3)}
        for w in dict.fromkeys(terms(parts)):
            if w not in self.post or len(w) == 1:
                continue
            coefficient = self.idf[w] * (0.5 ** w.count(" "))
            if w in starts:
                coefficient *= 1.5
            if w.isdigit():
                coefficient *= 0.3
            for code, weight in self.post[w]:
                if scope and not code.startswith(scope):
                    continue
                if " " not in w and not w.isdigit():
                    lexical_hits[code] += int(weight > 0.4)
                # A modest extra vote for terms strongly present in a product label.
                scores[code] += coefficient * (weight + (0.8 if weight > 0.4 else 0))
        # Distinctive short node names, including a single noun such as Ngựa, may
        # appear at the beginning of longer requests with generic purpose phrases.
        for n in range(1, min(5, len(parts)) + 1):
            whole = " ".join(parts[:n])
            if whole in self.generic or len(whole) == 1:
                continue
            for code, length in self.starts.get(whole, ()):
                if scope and not code.startswith(scope):
                    continue
                if n == length:
                    scores[code] += 4 * sum(self.idf[w] for w in parts[:n])
                elif n >= 2:
                    scores[code] += self.idf[parts[n - 1]] * 3 * n / length
        # A numeric specification and only one weak text cue can otherwise rank
        # an unrelated product by the appearance of a numeral alone.
        minimum = 2 if len(requested) >= 2 and any(w.isdigit() for w in parts) else 0
        kept = []
        for code, count in lexical_hits.items():
            if count < minimum:
                continue
            if count == len(requested) and count > 1:
                scores[code] *= 1.5
            kept.append(code)
        return sorted(kept, key=lambda k: (-scores[k], k))[:limit]
