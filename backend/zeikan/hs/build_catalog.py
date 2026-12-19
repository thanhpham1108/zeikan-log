"""Build the bundled AHTN 2022 snapshot from locally downloaded Công báo PDFs.

Run this maintenance script with PyMuPDF installed and a directory containing
00.pdf through 17.pdf, in the same order as sources.txt.
"""

from __future__ import annotations

import argparse
import re
from bisect import bisect_right
from collections import Counter
from csv import writer
from dataclasses import dataclass
from pathlib import Path

import pymupdf

OUTPUT = Path(__file__).with_name("ahtn2022.tsv")
CODE = re.compile(r"[0-9]{2}\.[0-9]{2}|[0-9]{4}\.[0-9]{2}(?:\.[0-9]{2})?")
NOTE = re.compile(r"^(?:\((?:SEN|[0-9]+|\*)\)\s*)+")
INDENT = re.compile(r"^(?:[-–—]\s*)+")
PDF_COUNT = 18
VN8_COUNT = 11_414


def _text(words: list[tuple[float, float, str]]) -> str:
    lines: list[tuple[float, list[tuple[float, str]]]] = []
    for baseline, offset, word in sorted(words):
        if not lines or baseline - lines[-1][0] > 4:
            lines.append((baseline, []))
        lines[-1][1].append((offset, word))
    return " ".join(word for _, line in lines for _, word in sorted(line))


def _table_rows(page: pymupdf.Page) -> list[list[str]]:
    # The source lays the two language tables side by side with 90° rotated text.
    flags = pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES
    headers = sorted(
        span["origin"][0]
        for block in page.get_text("dict", flags=flags)["blocks"]
        for line in block.get("lines", [])
        if line["dir"][1] < -0.99
        for span in line["spans"]
        if span["text"].strip() == "Mã hàng"
    )
    if not headers:
        return []

    rectangles = [drawing["rect"] for drawing in page.get_drawings()]
    spans_by_baseline: Counter[float] = Counter()
    for rect in rectangles:
        if rect.width < 1.5:
            spans_by_baseline[round((rect.x0 + rect.x1) / 2, 2)] += rect.height
    # Some borders consist of adjacent rectangles across the six columns.
    row_edges = sorted(baseline for baseline, length in spans_by_baseline.items() if length > 530)
    words = [(x1, -(y0 + y1) / 2, word) for _, y0, x1, y1, word, *_ in page.get_text("words")]
    results = []
    for index, header in enumerate(headers):
        after_header = bisect_right(row_edges, header)
        if not 0 < after_header < len(row_edges):
            raise ValueError(f"Missing table borders on PDF page {page.number + 1}")
        header_start, header_end = row_edges[after_header - 1 : after_header + 1]
        column_edges = sorted(
            {
                round(-(rect.y0 + rect.y1) / 2, 2)
                for rect in rectangles
                if rect.height < 1.5
                and rect.width > 10
                and rect.x0 >= header_start - 1
                and rect.x1 <= header_end + 1
            }
        )
        if len(column_edges) != 7:
            raise ValueError(f"Unexpected table columns on PDF page {page.number + 1}")
        stop = headers[index + 1] if index + 1 < len(headers) else float("inf")
        end = bisect_right(row_edges, stop)
        rows = [[[] for _ in range(6)] for _ in row_edges[after_header : end - 1]]
        for baseline, offset, word in words:
            row = bisect_right(row_edges, baseline) - 1 - after_header
            column = bisect_right(column_edges, offset) - 1
            if 0 <= row < len(rows) and 0 <= column < 6:
                rows[row][column].append((baseline, offset, word))
        results.extend([_text(cell) for cell in row] for row in rows)
    return results


@dataclass
class Row:
    code: str
    vi: str
    en: str
    issue: int
    page: int


def _rows(pdf_directory: Path) -> list[Row]:
    result: list[Row] = []
    observed_codes: set[str] = set()
    for issue in range(PDF_COUNT):
        with pymupdf.open(pdf_directory / f"{issue:02}.pdf") as pdf:
            for page in pdf:
                for word in page.get_text("words"):
                    if CODE.fullmatch(word[4]) and len(word[4]) == 10:
                        observed_codes.add(word[4].replace(".", ""))
                for cells in _table_rows(page):
                    vi_code, vi, _, en_code, en, _ = cells
                    if not vi or not en:
                        continue
                    if CODE.fullmatch(vi_code):
                        # In the 7013 glassware table the PDF joins the Vietnamese unit to
                        # the English code. The suffix must still equal the Vietnamese code.
                        if not en_code.endswith(vi_code):
                            raise ValueError(f"Unpaired bilingual HS code {cells!r}")
                        code = vi_code.replace(".", "")
                    elif not vi_code and not en_code:
                        code = ""
                    else:
                        continue  # Merged subchapter title cell
                    if not code and not INDENT.match(NOTE.sub("", en)):
                        # If a row continues on a new page its cells have no code or indent.
                        if not result:
                            raise ValueError("Continuation before the first catalog row")
                        result[-1].vi += f" {vi}"
                        result[-1].en += f" {en}"
                    else:
                        result.append(Row(code, vi, en, issue, page.number + 1))

    extracted_codes = {row.code for row in result if len(row.code) == 8}
    if extracted_codes != observed_codes:
        raise ValueError(
            f"PDF code coverage mismatch. Missing {sorted(observed_codes - extracted_codes)}, "
            f"extra {sorted(extracted_codes - observed_codes)}."
        )
    return result


def _description(text: str) -> str:
    # Superscript reference markers can be extracted before the indented label.
    lead_note = NOTE.match(text)
    notes = lead_note[0].strip().split() if lead_note else []
    description = INDENT.sub("", NOTE.sub("", text)).strip()
    if notes:
        description += " " + " ".join(dict.fromkeys(notes))
    return description.rstrip(":")


def _catalog_rows(rows: list[Row]) -> list[tuple[str, str, str, int, int]]:
    parents: list[tuple[int, Row]] = []
    output = []
    for row in rows:
        indentation = INDENT.match(NOTE.sub("", row.en))
        depth = sum(char in "-–—" for char in indentation[0]) if indentation else 0
        while parents and parents[-1][0] >= depth:
            parents.pop()
        if len(row.code) != 8:
            parents.append((depth, row))
            continue
        context = [parent for _, parent in parents] + [row]
        for parent in context[:-1]:
            if parent.code and not row.code.startswith(parent.code):
                raise ValueError(f"Unexpected parent {parent.code} of {row.code}")
        output.append(
            (
                row.code,
                " › ".join(_description(part.vi) for part in context),
                " › ".join(_description(part.en) for part in context),
                row.issue,
                row.page,
            )
        )
    if len(output) != VN8_COUNT or len({row[0] for row in output}) != VN8_COUNT:
        raise ValueError(f"Expected {VN8_COUNT} unique Vietnamese eight-digit entries")
    return sorted(output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf_directory", type=Path)
    args = parser.parse_args()
    catalog = _catalog_rows(_rows(args.pdf_directory))
    with OUTPUT.open("w", encoding="utf-8", newline="") as stream:
        rows = writer(stream, delimiter="\t", lineterminator="\n")
        rows.writerow(("code", "vietnamese", "english", "issue", "page"))
        rows.writerows(catalog)


if __name__ == "__main__":
    main()
