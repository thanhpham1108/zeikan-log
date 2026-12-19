"""Run both original INPUTS locally. Never log raw samples or compare to OUTPUTS."""

import os
from collections import Counter
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(os.getenv("ZEIKAN_SAMPLES") != "1", reason="Local samples only.")


@pytest.mark.parametrize("direction,prefix,count", [("IMPORT", "Y-IM", 10), ("EXPORT", "EX-", 14)])
def test_original_inputs(client, direction, prefix, count):
    from zeikan.storage import MIMES
    from zeikan.worker import run_one

    root = (
        Path(__file__).resolve().parents[2]
        / "docs/research/DE_TAI_01_ZEIKAN_CUSTOMS_DOCUMENT_PROCESSING_SYSTEM"
    )
    folders = list(root.glob(prefix + "*/INPUTS"))
    assert len(folders) == 1
    files = sorted(p for p in folders[0].rglob("*") if p.is_file() and not p.name.startswith("."))
    assert len(files) == count
    bodies = [("files", (p.name, p.read_bytes(), MIMES[p.suffix.lower()[1:]])) for p in files]
    response = client.post(
        "jobs",
        json=dict(
            direction=direction,
            code="DEMO-" + direction,
            business="Local assignment",
            procedure="Sea",
        ),
    )
    assert response.status_code == 201
    initial = response.json()
    job_path = "jobs/" + initial["id"]
    draft_path = "drafts/" + initial["draft_id"]
    response = client.post(job_path + "/files", files=bodies)
    assert response.status_code == 202
    assert all("receipt_id" in item for item in response.json()["files"])
    processed = 0
    while run_one():
        processed += 1
        assert processed <= 150
    response = client.get(job_path)
    assert response.status_code == 200
    detail = response.json()
    states = Counter(f["state"] for f in detail["files"])
    docs = [doc for f in detail["files"] for doc in f["documents"]]
    attachments = sum(1 for f in detail["files"] for u in f["occurrences"] if u["parent_file_id"])
    print(
        direction,
        "uploads",
        count,
        "tasks",
        dict(states),
        "attachments",
        attachments,
        "documents",
        dict(Counter(d["kind"] for d in docs)),
        "OCR",
        sum("ocr" in d["method"] for d in docs),
    )
    assert set(states) == {"READY"}
    assert detail["status"] == "REVIEW"
    assert len(docs) > 0
    assert any(d["kind"] == "PACKING_LIST" for d in docs)
    assert attachments > 0
    assert any("ocr" in doc["method"] for doc in docs)
    if direction == "EXPORT":
        assert any(d["kind"] == "BOM" for d in docs)
    else:
        assert any(d["kind"] == "ARRIVAL_NOTICE" for d in docs)
    for doc in docs:
        observation = client.get(f"documents/{doc['id']}/observations")
        assert observation.status_code == 200
        assert observation.json()["evidence"]["classification"]["reason"]
    candidates = client.get(draft_path + "/mapping").json()
    invoices = candidates["invoices"]
    assert invoices
    assert all(not item["selected"] for item in invoices)
    selected = max(invoices, key=lambda i: i["line_count"])
    assert selected["line_count"] > 0
    response = client.post(
        draft_path + "/invoice",
        json=dict(
            expected_revision=detail["revision"],
            reason="Local mapping exercise only",
            document_id=selected["document_id"],
        ),
    )
    assert response.status_code == 200
    response = client.get(draft_path)
    assert response.status_code == 200
    draft = response.json()
    print(
        direction,
        "candidates",
        len(invoices),
        "selected lines",
        len(draft["lines"]),
        "checks",
        dict(Counter(x["status"] for x in draft["issues"])),
    )
    assert len(draft["lines"]) == selected["line_count"]
    assert draft["invoice_id"] == selected["document_id"]
    assert any(i["blocking"] for i in draft["issues"])
    assert not draft["can_complete"]
    alerts = client.get("dashboard/alerts")
    assert alerts.status_code == 200
    assert alerts.json()[0]["revision"] == draft["revision"]
    assert alerts.json()[0]["blocking"] == dict(
        Counter(i["status"] for i in draft["issues"] if i["blocking"])
    )
    assert all(
        any(f["origin"] == "document" for f in line["provenance"].values())
        for line in draft["lines"]
    )
