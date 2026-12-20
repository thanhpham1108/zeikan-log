import os
import subprocess
import time

import pytest
from PIL import Image
from zeikan.extraction import _sources as sources


@pytest.fixture(params=["paddle-1.8", "paddle-mlx-6bit"])
def variant(request, monkeypatch):
    monkeypatch.setenv("ZEIKAN_OCR", request.param)
    if request.param == "paddle-mlx-6bit":
        return ("paddle-mlx-env", "paddle_mlx.py", "paddleocr-vl-1.8-mlx-6bit")
    return ("paddle-env", "paddle_infer.py", "paddleocr-vl-1.8")


def test_spotting_preserves_text_and_location():
    points = "".join(f"<|LOC_{v}|>" for v in (10, 20, 500, 20, 500, 60, 10, 60))
    text = "Invoice No.: 001.100" + points
    assert sources._spotting(text, 2000, 1000) == [(20, 20, 1000, 60, "Invoice No.: 001.100", None)]
    assert not sources._spotting(text + "\npartial", 2000, 1000)
    assert not sources._spotting(text.replace("500", "1001"), 2000, 1000)


@pytest.mark.parametrize("failure", ["timeout", "invalid", "truncated"])
def test_paddle_fallback(monkeypatch, failure, variant):
    monkeypatch.setenv("DATABASE_URL", "not-for-reader")

    def run(*args, **kwargs):
        assert args[0][2].name == variant[1]
        assert "DATABASE_URL" not in kwargs["env"]
        assert kwargs["env"]["HF_HUB_OFFLINE"] == "1"
        if failure == "timeout":
            raise subprocess.TimeoutExpired("inference", 1)
        if failure == "truncated":
            raise subprocess.CalledProcessError(2, "inference")
        return subprocess.CompletedProcess([], 0, stdout=b"partial")

    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(sources, "_tesseract", lambda *a: [["legacy"]])
    warnings = []
    rows, engine = sources._ocr(
        Image.new("RGB", (40, 40)), "image:1", warnings, time.monotonic() + 100
    )
    assert engine == "ocr" and rows == [["legacy"]]
    assert sources.PADDLE_WARNING in warnings


def test_paddle_path(monkeypatch, variant):
    points = "".join(f"<|LOC_{v}|>" for v in (10, 20, 500, 20, 500, 60, 10, 60))

    def infer(cmd, **kwargs):
        assert cmd[0].parts[-3:] == (variant[0], "bin", "python")
        assert cmd[1] == "-I" and cmd[2].name == variant[1]
        assert kwargs["env"]["HF_HUB_OFFLINE"] == "1"
        return subprocess.CompletedProcess([], 0, stdout=("DEMO" + points).encode())

    monkeypatch.setattr(subprocess, "run", infer)
    notices = []
    rows, engine = sources._ocr(
        Image.new("RGB", (400, 400)), "page:2", notices, time.monotonic() + 100
    )
    assert engine == variant[2] and not notices
    cell = rows[0][0]
    assert (cell.text, cell.locator, cell.confidence) == ("DEMO", "page:2:row:1", None)


@pytest.mark.skipif(os.environ.get("ZEIKAN_TEST_MLX") != "1", reason="Requires local MLX weights")
def test_worker_mlx_invoice(monkeypatch):
    import pymupdf
    from test_extraction import _invoice_pdf
    from zeikan.config import settings
    from zeikan.worker import extract_limited

    with _invoice_pdf() as pdf:
        image = pdf[0].get_pixmap(matrix=pymupdf.Matrix(2, 2)).tobytes("png")
    with pymupdf.open() as scan:
        page = scan.new_page()
        page.insert_image(page.rect, stream=image)
        data = scan.tobytes()
    monkeypatch.setenv("ZEIKAN_OCR", "paddle-mlx-6bit")
    settings.cache_clear()
    try:
        result = extract_limited("scan.pdf", data)
    finally:
        settings.cache_clear()
    document = result["documents"][0]
    assert document["method"] == sources.PADDLE_MLX
    assert document["fields"]["invoice_number"]["value"] == "DEMO-6"
    assert document["fields"]["total_amount"]["value"] == "75"
    assert document["lines"][0]["quantity"]["value"] == "30"
    assert document["lines"][0]["amount"]["locator"].startswith("page:1:row:")
