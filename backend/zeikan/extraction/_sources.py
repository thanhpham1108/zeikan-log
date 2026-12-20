"""Bounded file readers. Each row retains the coordinates of its original values."""

from __future__ import annotations

import math
import os
import re
import subprocess
import time
import warnings
from dataclasses import dataclass
from email import policy
from email.parser import BytesParser
from io import BytesIO
from pathlib import Path, PurePath
from zipfile import ZipFile

MAX_FILE = 30 * 1024 * 1024
MAX_SHEETS = 32
MAX_ROWS = 2000
MAX_COLUMNS = 80
MAX_CELLS = 100_000
MAX_PAGES = 30
MAX_OCR_PAGES = 10
MAX_ATTACHMENTS = 25
MAX_TEXT = 35_000
MAX_CELL_TEXT = 1000
MAX_PAGE_WORDS = 15000
MAX_OCR_WORDS = 12000
MAX_OCR_PIXELS = 6_000_000
LIMIT_WARNING = "Một phần nội dung vượt giới hạn trích xuất."
OCR_WARNING = "Không nhận dạng được chữ bằng OCR trên một hoặc nhiều trang."
EMPTY_WARNING = "Không tìm thấy nội dung văn bản để trích xuất."


class ExtractionError(ValueError):
    """A reader error with a safe localized message."""


@dataclass(frozen=True)
class Cell:
    text: str
    locator: str
    x: float
    right: float
    confidence: float | None = None


@dataclass
class Source:
    locator: str
    hint: str
    method: str
    rows: list[list[Cell]]


def note_limit(notices: list[str]) -> None:
    if LIMIT_WARNING not in notices:
        notices.append(LIMIT_WARNING)


def bounded_text(value: object, notices: list[str]) -> str:
    text = str(value).replace("\x00", "").strip()
    if len(text) > MAX_CELL_TEXT:
        note_limit(notices)
    return text[:MAX_CELL_TEXT]


def column_name(idx: int) -> str:
    return chr(65 + idx) if idx < 26 else column_name(idx // 26 - 1) + chr(65 + idx % 26)


def _workbook(data: bytes, suffix: str, notices: list[str]) -> list[Source]:
    if suffix == ".xls":
        import xlrd

        book = xlrd.open_workbook(file_contents=data, on_demand=True)
        sheets = (
            (index, book.sheet_by_index(index)) for index in range(min(book.nsheets, MAX_SHEETS))
        )
        if book.nsheets > MAX_SHEETS:
            note_limit(notices)
    else:
        from openpyxl import load_workbook

        # Inspect member metadata before openpyxl parses shared strings and workbook XML.
        with ZipFile(BytesIO(data)) as archive:
            members = archive.infolist()
            if len(members) > 2500 or sum(m.file_size for m in members) > 100 * 1024 * 1024:
                raise ExtractionError("Bảng tính vượt giới hạn giải nén.")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            book = load_workbook(BytesIO(data), read_only=True, data_only=True, keep_links=False)
        sheets = enumerate(book.worksheets)
    sources = []
    count = 0
    try:
        for index, sheet in sheets:
            if index >= MAX_SHEETS or count >= MAX_CELLS:
                note_limit(notices)
                break
            legacy = suffix == ".xls"
            title = sheet.name if legacy else sheet.title
            locator = f"sheet:{title}"
            max_rows = sheet.nrows if legacy else sheet.max_row
            max_columns = sheet.ncols if legacy else sheet.max_column
            if (max_rows or 0) > MAX_ROWS or (max_columns or 0) > MAX_COLUMNS:
                note_limit(notices)
            # Ignore inaccurate OOXML dimension metadata while retaining our own bounds.
            if legacy:
                records = (
                    sheet.row_values(row, 0, MAX_COLUMNS) for row in range(min(max_rows, MAX_ROWS))
                )
            else:
                sheet.reset_dimensions()
                records = sheet.iter_rows(
                    max_row=MAX_ROWS + 1, max_col=MAX_COLUMNS + 1, values_only=True
                )
            rows = []
            for row_num, record in enumerate(records, 1):
                if row_num > MAX_ROWS:
                    if any(value is not None for value in record):
                        note_limit(notices)
                    break
                if len(record) > MAX_COLUMNS and record[MAX_COLUMNS] is not None:
                    note_limit(notices)
                row = []
                for col, value in enumerate(record[:MAX_COLUMNS]):
                    if value is None or value == "":
                        continue
                    if legacy and sheet.cell_type(row_num - 1, col) == xlrd.XL_CELL_DATE:
                        value = xlrd.xldate_as_datetime(value, book.datemode).isoformat(sep=" ")
                    text = bounded_text(value, notices)
                    if text:
                        row.append(
                            Cell(text, f"{locator}!{column_name(col)}{row_num}", col, col + 1)
                        )
                if row:
                    count += len(row)
                    rows.append(row)
                if count >= MAX_CELLS:
                    note_limit(notices)
                    break
            if rows:
                sources.append(Source(locator, title, "spreadsheet", rows))
    finally:
        book.release_resources() if suffix == ".xls" else book.close()
    return sources


def layout_rows(
    words: list[tuple], locator: str, tolerance: float, gap: float, notices: list[str]
) -> list[list[Cell]]:
    groups: list[tuple[float, list[tuple]]] = []
    if len(words) > MAX_PAGE_WORDS:
        note_limit(notices)
    for word in sorted(words[:MAX_PAGE_WORDS], key=lambda value: (value[1], value[0])):
        if groups and abs(groups[-1][0] - word[1]) <= tolerance:
            groups[-1][1].append(word)
        else:
            groups.append((word[1], [word]))
    if len(groups) > MAX_ROWS:
        note_limit(notices)
    rows = []
    for number, (_, group) in enumerate(groups[:MAX_ROWS], 1):
        chunks: list[list[tuple]] = []
        for word in sorted(group, key=lambda value: value[0]):
            if chunks and word[0] - chunks[-1][-1][2] <= gap:
                chunks[-1].append(word)
            else:
                chunks.append([word])
        if len(chunks) > MAX_COLUMNS:
            note_limit(notices)
        row = []
        for chunk in chunks[:MAX_COLUMNS]:
            scores = [t[5] for t in chunk if t[5] is not None]
            row.append(
                Cell(
                    bounded_text(" ".join(t[4] for t in chunk), notices),
                    f"{locator}:row:{number}",
                    chunk[0][0],
                    chunk[-1][2],
                    min(scores) if scores else None,
                )
            )
        rows.append(row)
    return rows


PADDLE = "paddleocr-vl-1.8"
PADDLE_MLX = "paddleocr-vl-1.8-mlx-6bit"
PADDLE_ENGINES = {
    "paddle-1.8": (PADDLE, "paddle-env", "paddle_infer.py"),
    "paddle-mlx-6bit": (PADDLE_MLX, "paddle-mlx-env", "paddle_mlx.py"),
}
PADDLE_WARNING = "PaddleOCR-VL-1.8 không đọc đủ trang. Đã thử Tesseract dự phòng, cần kiểm tra lại."
LOCATIONS = re.compile(r"(?:<\|LOC_\d{1,4}\|>){8}$")


def _spotting(text, width, height):
    words = []
    for line in text.strip().splitlines():
        if not line.strip():
            continue
        match = LOCATIONS.search(line)
        if not match or match.start() == 0 or "<|LOC_" in line[: match.start()]:
            return []
        coords = [int(n) for n in re.findall(r"\d+", match[0])]
        if max(coords) > 1000:
            return []
        xs = [x * width / 1000 for x in coords[::2]]
        ys = [y * height / 1000 for y in coords[1::2]]
        label = line[: match.start()].strip()
        if not label or min(xs) >= max(xs) or min(ys) >= max(ys):
            return []
        words.append((min(xs), min(ys), max(xs), max(ys), label, None))
    return words


def _paddle(image, locator, notices, timeout, runtime, script):
    root = Path(__file__).resolve().parents[3]
    # Keep a margin around ink on scans with large white borders.
    box = image.convert("L").point(lambda p: 255 if p < 225 else 0).getbbox()
    if not box:
        return []
    x, y, right, bottom = box
    image = image.crop(
        (
            max(0, x - 32),
            max(0, y - 32),
            min(image.width, right + 32),
            min(image.height, bottom + 32),
        )
    )
    if max(image.size) > 12 * min(image.size):
        return []
    buf = BytesIO()
    image.convert("RGB").save(buf, format="PNG")
    env = {k: os.environ[k] for k in ("PATH", "TMPDIR", "LANG", "LC_ALL") if k in os.environ}
    env.update(
        HF_HUB_OFFLINE="1",
        HF_HUB_DISABLE_TELEMETRY="1",
        PYTORCH_ENABLE_MPS_FALLBACK="1",
        TOKENIZERS_PARALLELISM="false",
        OMP_NUM_THREADS="2",
    )
    result = subprocess.run(
        [root / ".local" / runtime / "bin/python", "-I", root / "backend/zeikan" / script],
        input=buf.getvalue(),
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env=env,
        timeout=timeout,
        check=True,
    )
    words = _spotting(result.stdout.decode("utf-8"), *image.size)
    if not words:
        return []
    h = sorted(w[3] - w[1] for w in words)[len(words) // 2]
    return layout_rows(words, locator, max(2, h * 0.45), max(3, h * 0.55), notices)


def _ocr(image, locator, notices, deadline):
    selected = PADDLE_ENGINES.get(os.environ.get("ZEIKAN_OCR", ""))
    if selected:
        method, runtime, script = selected
        left = deadline - time.monotonic()
        if left > 16:
            try:
                rows = _paddle(image, locator, notices, min(92, left - 14), runtime, script)
                if rows:
                    return rows, method
            except (OSError, subprocess.SubprocessError, UnicodeError):
                pass
        if deadline - time.monotonic() < 13:
            note_limit(notices)
            return [], "ocr"
        notices.append(PADDLE_WARNING)
    return _tesseract(image, locator, notices), "ocr"


def _tesseract(image, locator: str, notices: list[str]) -> list[list[Cell]]:
    import pytesseract
    from PIL import ImageOps

    image.thumbnail((2600, 2600))
    image = ImageOps.autocontrast(ImageOps.grayscale(image))
    try:
        languages = set(pytesseract.get_languages(config=""))
        selected = "+".join(lang for lang in ("eng", "vie") if lang in languages)
        if not selected:
            return []
        output = pytesseract.image_to_data(
            image,
            lang=selected,
            config="--psm 11",
            output_type=pytesseract.Output.DICT,
            timeout=12,
        )
    except (OSError, RuntimeError, pytesseract.TesseractError):
        return []
    words = []
    if len(output["text"]) > MAX_OCR_WORDS:
        note_limit(notices)
    for index, raw in enumerate(output["text"][:MAX_OCR_WORDS]):
        text = bounded_text(raw, notices)
        confidence = float(output["conf"][index])
        if text and confidence >= 0:
            x, y = output["left"][index], output["top"][index]
            words.append(
                (
                    x,
                    y,
                    x + output["width"][index],
                    y + output["height"][index],
                    text,
                    confidence / 100,
                )
            )
    heights = sorted(w[3] - w[1] for w in words)
    height = heights[len(heights) // 2] if heights else 20
    return layout_rows(words, locator, max(3, height * 0.40), max(8, height * 0.85), notices)


def _pdf(data: bytes, notices: list[str]) -> list[Source]:
    import pymupdf
    from PIL import Image

    sources = []
    deadline = time.monotonic() + 140
    ocr_pages = 0
    with pymupdf.open(stream=data, filetype="pdf") as pdf:
        if pdf.needs_pass:
            raise ExtractionError("Tài liệu PDF được bảo vệ bằng mật khẩu.")
        if len(pdf) > MAX_PAGES:
            note_limit(notices)
        for index in range(min(len(pdf), MAX_PAGES)):
            page = pdf[index]
            locator = f"page:{index + 1}"
            words = page.get_text("words")
            if len(words) > MAX_PAGE_WORDS:
                note_limit(notices)
            native = [(*w[:5], None) for w in words[:MAX_PAGE_WORDS]]
            native_text = " ".join(w[4] for w in native)
            letter_count = sum(ch.isalpha() for ch in native_text)
            garbled = native_text.count("\ufffd") > max(6, len(native_text) // 8)
            rows = layout_rows(native, locator, 3, 10, notices)
            method = "pdf_text"
            if letter_count < 90 or garbled:
                if ocr_pages >= MAX_OCR_PAGES:
                    note_limit(notices)
                elif page.rect.width > 0 and page.rect.height > 0:
                    ocr_pages += 1
                    scale = min(
                        3.5,
                        math.sqrt(MAX_OCR_PIXELS / (page.rect.width * page.rect.height)),
                        2600 / max(page.rect.width, page.rect.height),
                    )
                    pixmap = page.get_pixmap(
                        matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csRGB, alpha=False
                    )
                    image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
                    recognized, engine = _ocr(image, locator, notices, deadline)
                    if recognized:
                        rows, method = recognized, engine
                    else:
                        notices.append(OCR_WARNING)
            sources.append(Source(locator, "", method, rows))
    return sources


def _image(data: bytes, notices: list[str]) -> list[Source]:
    from PIL import Image, ImageOps

    with Image.open(BytesIO(data)) as image:
        if image.width * image.height > 25_000_000:
            raise ExtractionError("Ảnh vượt giới hạn kích thước để nhận dạng.")
        if getattr(image, "n_frames", 1) > 1:
            note_limit(notices)
        rows, engine = _ocr(
            ImageOps.exif_transpose(image), "image:1", notices, time.monotonic() + 140
        )
    if not rows:
        notices.append(OCR_WARNING)
    return [Source("image:1", "", engine, rows)]


def _text_rows(body: str, locator: str, notices: list[str]) -> list[list[Cell]]:
    rows = []
    lines = body[:MAX_TEXT].splitlines()
    if len(body) > MAX_TEXT or len(lines) > MAX_ROWS:
        note_limit(notices)
    for number, line in enumerate(lines[:MAX_ROWS], 1):
        cells = []
        for match in re.finditer(r"\S.*?(?=\t| {2,}|$)", line):
            if match[0].strip():
                if len(cells) >= MAX_COLUMNS:
                    note_limit(notices)
                    break
                cells.append(
                    Cell(
                        bounded_text(match[0], notices),
                        f"{locator}:row:{number}",
                        match.start(),
                        match.end(),
                    )
                )
        if cells:
            rows.append(cells)
    return rows


def _mail(data: bytes, suffix: str, notices: list[str]) -> tuple[list[Source], list[dict]]:
    attachments: list[dict] = []
    total_bytes = 0

    def add_attachment(name: str | None, payload: bytes | None) -> None:
        nonlocal total_bytes
        if not isinstance(payload, bytes) or not payload:
            return
        if len(attachments) >= MAX_ATTACHMENTS or total_bytes + len(payload) > MAX_FILE:
            note_limit(notices)
            return
        safe_name = PurePath(str(name or "attachment").replace("\\", "/")).name
        safe_name = (
            "".join(ch for ch in safe_name if ch.isprintable()).strip()[:240] or "attachment"
        )
        attachments.append({"name": safe_name, "data": payload})
        total_bytes += len(payload)

    if suffix == ".msg":
        import extract_msg

        with extract_msg.openMsg(data, delayAttachments=True) as message:
            subject = message.subject or ""
            body = message.body or ""
            visible = [
                attachment
                for attachment in message.attachments
                if not getattr(attachment, "hidden", False)
            ]
            for attachment in visible[:MAX_ATTACHMENTS]:
                if not isinstance(attachment, extract_msg.attachments.Attachment):
                    notices.append("Một tệp đính kèm nhúng cần được mở riêng.")
                    continue
                add_attachment(attachment.longFilename or attachment.shortFilename, attachment.data)
            if len(visible) > MAX_ATTACHMENTS:
                note_limit(notices)
    else:
        message = BytesParser(policy=policy.default).parsebytes(data)
        subject = str(message.get("subject", ""))
        plain = message.get_body(preferencelist=("plain",))
        body = plain.get_content() if plain else ""
        for index, part in enumerate(message.iter_attachments()):
            if index >= MAX_ATTACHMENTS:
                note_limit(notices)
                break
            if part.get_content_disposition() == "inline" and part.get("content-id"):
                continue
            payload = part.get_payload(decode=True)
            if part.get_content_type() == "message/rfc822" and part.is_multipart():
                payload = part.get_payload(0).as_bytes(policy=policy.default)
            add_attachment(part.get_filename(), payload)
    return [
        Source(
            "email:body",
            subject[:MAX_CELL_TEXT],
            "email",
            _text_rows(subject + "\n" + body, "email:body", notices),
        )
    ], attachments


def read(filename: str, data: bytes, notices: list[str]) -> tuple[list[Source], list[dict]]:
    suffix = PurePath(filename).suffix.lower()
    if len(data) > MAX_FILE or not data:
        raise ExtractionError("Tệp trống hoặc vượt giới hạn kích thước trích xuất.")
    if suffix in {".xlsx", ".xlsm", ".xls"}:
        return _workbook(data, suffix, notices), []
    if suffix == ".pdf":
        return _pdf(data, notices), []
    if suffix in {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp", ".bmp"}:
        return _image(data, notices), []
    if suffix in {".msg", ".eml"}:
        return _mail(data, suffix, notices)
    if suffix in {".txt", ".csv", ".tsv"}:
        for encoding in ("utf-8-sig", "cp1258", "cp1252"):
            try:
                body = data[: 4 * MAX_TEXT].decode(encoding)
                break
            except UnicodeDecodeError:
                continue
        else:
            raise ExtractionError("Không đọc được mã hóa văn bản.")
        return [Source("text", "", "text", _text_rows(body, "text", notices))], []
    raise ExtractionError("Định dạng tệp chưa được hỗ trợ để trích xuất.")
