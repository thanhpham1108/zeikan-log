"""End-to-end calls over FastAPI with real PostgreSQL, object storage and extraction."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import BytesIO
from uuid import uuid4

import openpyxl
import pytest
from sqlalchemy import func, select


def ok(response, status=200):
    assert response.status_code == status, response.text[:220]
    return response.json()


def create(client, direction="IMPORT", code=None, key=None):
    body = dict(
        code=code or uuid4().hex, business="Demo Sea", direction=direction, procedure="Test"
    )
    return ok(client.post("jobs", json=body, headers={"Idempotency-Key": key} if key else {}), 201)


def book(number="DEMO-25", second=False, packing=False, extra=False, mismatch=False):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["COMMERCIAL INVOICE"])
    ws.append(["Invoice No.: " + number, None, "Date:", "2025-04-03"])
    ws.append(["Exporter: Demo Sales"])
    ws.append(["Importer: Demo Buyer"])
    ws.append(["Item No.", "Description", "Quantity", "Unit", "Unit Price", "Amount", "HS Code"])
    ws.append(["S1", "Shirt", 3, "PCS", "USD 20.50", "USD 61.50", "61091010"])
    ws.append(["Total:", None, 3, None, None, "USD 61.50"])
    if second:
        rev = wb.copy_worksheet(ws)
        rev["F6"] = "USD 71.50"
        rev["F7"] = "USD 71.50"
        if mismatch:
            ws["F7"] = "USD 100"
            rev["F7"] = "USD 100"
            rev["F6"] = "USD 61.50"
            rev["B6"] = "Shoes"
    if packing:
        pl = wb.create_sheet("Box")
        pl.append(["PACKING LIST"])
        pl.append(["Invoice No.: " + number])
        pl.append(["Item No.", "Description", "Quantity", "Unit", "Net Weight", "Gross Weight"])
        pl.append(["S1", "Shirt", 3 if extra else 4, "PCS", 1, 2])
        if extra:
            pl.append(["S2", "Trousers", 900, "PCS", 1, 2])
        pl.append(["Total:", None, 4, None, 1, 2])
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def post_files(client, job, data, headers=None):
    return client.post(
        "jobs/" + job["id"] + "/files",
        files=[("files", (n, b)) for n, b in data],
        headers=headers or {},
    )


def process_all():
    from zeikan.worker import run_one

    n = 0
    while run_one():
        n += 1
        assert n < 200
    return n


def ready_job(client, direction="IMPORT", **opts):
    job = create(client, direction)
    receipt = ok(post_files(client, job, [("one.xlsx", book(**opts))]), 202)
    assert receipt["files"][0]["state"] == "QUEUED"
    assert process_all() >= 1
    task = ok(client.get("tasks/" + receipt["files"][0]["file_id"]))
    assert task["state"] == "READY"
    return job, "drafts/" + job["draft_id"]


def change(draft, **kwargs):
    return dict(expected_revision=draft["revision"], reason="Manually verified", **kwargs)


def select_invoice(client, path, **kwargs):
    mapping = ok(client.get(path + "/mapping"))
    return ok(
        client.post(
            path + "/invoice",
            json=change(mapping, document_id=mapping["invoices"][0]["document_id"], **kwargs),
        )
    )


def header(direction):
    head = dict(
        as_of="2025-04-07",
        container_required=False,
        permit_required=False,
        origin_proof_required=False,
        customs_office="TEST",
        exporter="Demo Sales",
        exporter_address="Sample 1",
        exporter_country="JP",
        importer="Demo Buyer",
        importer_address="Sample 2",
        importer_country="VN",
        invoice_kind="Commercial",
        incoterm="FOB",
        warehouse_code="Demo",
        port_of_loading="Sample",
        vessel="Demo ship",
        total_packages="1",
        package_unit="CTN",
        gross_weight="2",
        weight_unit="KG",
    )
    if direction == "IMPORT":
        head.update(
            importer_code="TEST",
            bl_number="BL-01",
            bill_kind="House",
            port_of_discharge="Port",
            eta="2025-04-06",
        )
    else:
        head.update(exporter_code="TEST", etd="2025-04-01", final_place="Port")
    return head


@pytest.mark.parametrize("direction", ("IMPORT", "EXPORT"))
def test_full_declaration(client, direction):
    job, path = ready_job(client, direction)
    result = select_invoice(client, path)
    draft = ok(client.get(path))
    assert (
        draft["invoice_id"] and len(draft["lines"]) == 1 and draft["revision"] == result["revision"]
    )
    assert draft["header"]["invoice_number"] == "DEMO-25"
    assert draft["provenance"]["invoice_number"]["locator"].startswith("sheet:")
    assert not draft["can_complete"]
    assert (
        client.post(path + "/complete", json={"expected_revision": result["revision"]}).status_code
        == 422
    )
    wrong = change(job, fields=header(direction))
    assert client.patch(path, json=wrong).status_code == 409
    change1 = ok(client.patch(path, json=change(draft, fields=header(direction))))
    line = draft["lines"][0]
    suffix = path + "/lines/" + line["id"]
    assert (
        client.patch(suffix, json=change(change1, fields={"hs_code": "61091020"})).status_code
        == 422
    )
    change2 = ok(client.patch(suffix, json=change(change1, fields={"country_of_origin": "JP"})))
    issues = ok(client.get(path + "/issues?blocking_only=true"))
    assert any(i["field"].endswith("hs_code") for i in issues)
    assert (
        client.post(suffix + "/hs-decisions", json=change(change2, code="99999999")).status_code
        == 422
    )
    result = ok(client.post(suffix + "/hs-decisions", json=change(change2, code="61091010")), 201)
    current = ok(client.get(path))
    assert current["can_complete"], [i["field"] for i in current["issues"] if i["blocking"]]
    assert current["lines"][0]["provenance"]["hs_code"]["origin"] == "manual"
    assert len(ok(client.get(suffix + "/hs-decisions"))) == 1
    done = ok(client.post(path + "/complete", json={"expected_revision": result["revision"]}))
    assert done["status"] == "COMPLETED"
    assert ok(client.get("dashboard"))["by_status"]["COMPLETED"] == 1
    assert ok(client.get("dashboard/alerts")) == []
    assert client.patch(path, json=change(done, fields={"currency": "JPY"})).status_code == 409
    assert post_files(client, job, [("other.xlsx", book())]).status_code == 409
    reopened = ok(client.post(path + "/reopen", json=change(done)))
    ok(client.patch(suffix, json=change(reopened, fields={"description": "Different material"})))
    assert not ok(client.get(path))["can_complete"]
    assert ok(client.get("dashboard/alerts"))[0]["blocking"]["REVIEW"] >= 1
    edits = ok(client.get(path + "/history"))
    assert edits[0]["detail"]["previous"] == {"description": "Shirt"}
    assert edits[1]["action"] == "draft.reopened"
    assert edits[2]["action"] == "draft.completed"
    assert (
        ok(
            client.get("jobs", params={"q": "Demo Sea", "status": "REVIEW", "direction": direction})
        )["total"]
        == 1
    )


def test_identical_uploads_and_idempotency(client):
    from zeikan.db import session
    from zeikan.models import Blob

    job = create(client, code="demo", key="job-1")
    assert create(client, code="DEMO", key="job-1") == job
    assert (
        client.post(
            "jobs",
            json=dict(code="other", business="demo", direction="EXPORT", procedure="x"),
            headers={"Idempotency-Key": "job-1"},
        ).status_code
        == 409
    )
    raw = book()
    data = [("a.xlsx", raw), ("b.xlsx", raw), ("fake.pdf", b"not PDF")]
    key = {"Idempotency-Key": "upload-1"}
    first = ok(post_files(client, job, data, key), 202)
    assert ok(post_files(client, job, data, key), 202) == first
    assert post_files(client, job, [("diff.xlsx", raw)], key).status_code == 409
    assert first["files"][1]["duplicate"]
    assert first["files"][2]["state"] == "REJECTED"
    file_id = first["files"][0]["file_id"]
    assert client.get("files/" + file_id + "/content").content == raw
    process_all()
    detail = ok(client.get("jobs/" + job["id"]))
    assert len(detail["files"]) == 1 and len(detail["files"][0]["occurrences"]) == 2
    assert detail["files"][0]["attempts"] == 1
    job2 = create(client)
    ok(post_files(client, job2, [("a.xlsx", raw)]), 202)
    process_all()
    org = ok(client.get("auth/me"))["organization_id"]
    with session() as db:
        assert db.scalar(select(func.count()).select_from(Blob).where(Blob.org_id == org)) == 1
    assert post_files(client, job, [("fake.xls", b"bad")]).status_code == 422


def test_revisions_and_multiple_invoices(client):
    _, path = ready_job(client, second=True, packing=True)
    m = ok(client.get(path + "/mapping"))
    a, b = m["invoices"]
    assert a["similar_to"] == [b["document_id"]]
    change1 = select_invoice(client, path)
    issues = ok(client.get(path + "/issues"))
    assert any(
        i["field"] == "documents/" + b["document_id"] and not i["resolvable"] for i in issues
    )
    selection = change(change1, document_id=b["document_id"], other_invoices="set_aside")
    assert client.post(path + "/invoice", json=selection).status_code == 409
    change2 = ok(client.post(path + "/invoice", json={**selection, "replace_lines": True}))
    draft = ok(client.get(path))
    assert len(draft["lines"]) == 1 and draft["invoice_id"] == b["document_id"]
    assert len(ok(client.get(path + "/mapping"))["invoices"]) == 1
    assert ok(client.get("documents/" + a["document_id"] + "/observations"))["ignored"]
    assert (
        client.patch(
            "documents/" + b["document_id"], json=change(change2, ignored=True)
        ).status_code
        == 409
    )
    conflict = next(
        i for i in draft["issues"] if i["field"].endswith("/quantity") and i["status"] == "MISMATCH"
    )
    assert conflict["sources"][0]["value"] == "4"
    change3 = ok(
        client.post(
            path + "/issues/responses", json=change(change2, fingerprint=conflict["fingerprint"])
        )
    )
    issues = ok(client.get(path + "/issues"))
    assert any(
        i["fingerprint"] == conflict["fingerprint"] and not i["blocking"] and i["resolution"]
        for i in issues
    )
    missing = next(i for i in issues if i["status"] == "MISSING")
    assert (
        client.post(
            path + "/issues/responses", json=change(change3, fingerprint=missing["fingerprint"])
        ).status_code
        == 409
    )
    ok(
        client.patch(
            path + "/lines/" + draft["lines"][0]["id"],
            json=change(change3, fields={"quantity": "7"}),
        )
    )
    assert any(
        i["field"] == conflict["field"] and i["blocking"] for i in ok(client.get(path + "/issues"))
    )


def test_chat_is_optional_and_only_selected_line_changes(client):
    answer = ok(client.post("hs/queries", json={"question": "Mã HS 0101.21.00?"}), 201)
    assert answer["candidates"][0]["code"] == "01012100"
    assert ok(client.get("hs/codes/01012100")) == answer["candidates"][0]
    assert len(ok(client.get("hs/conversations/" + answer["conversation_id"] + "/messages"))) == 2
    assert ok(client.get("dashboard"))["total"] == 0
    job = create(client)
    path = "drafts/" + job["draft_id"]
    first = ok(
        client.post(path + "/lines", json=change(job, fields={"description": "Purebred"})), 201
    )
    second = ok(
        client.post(path + "/lines", json=change(first, fields={"description": "Other"})), 201
    )
    hs = path + "/lines/" + first["line_id"] + "/hs-decisions"
    body = change(second, message_id=answer["message_id"], code="61091010")
    assert client.post(hs, json=body).status_code == 422
    ok(client.post(hs, json={**body, "code": "01012100"}), 201)
    draft = ok(client.get(path))
    assert [line["hs_code"] for line in draft["lines"]] == ["01012100", None]
    assert draft["lines"][0]["provenance"]["hs_code"]["origin"] == "conversation"
    assert client.post("auth/logout").status_code == 204
    assert client.get(path).status_code == 401


def test_access_boundary_and_redaction(client):
    from secrets import token_urlsafe

    from zeikan.db import session
    from zeikan.models import Organization, User
    from zeikan.routes.auth import hasher

    job, path = ready_job(client)
    info = ok(client.get("jobs/" + job["id"]))
    f = info["files"][0]
    thread = ok(client.post("hs/queries", json={"question": "laptop"}), 201)
    owner = ok(client.get("auth/me"))
    secret = token_urlsafe()
    with session() as db:
        other = Organization(slug="org-" + uuid4().hex, name="Demo")
        db.add(other)
        db.flush()
        db.add(
            User(
                org_id=owner["organization_id"],
                username="viewer",
                role="viewer",
                password_hash=hasher.hash(secret),
            )
        )
        db.add(User(org_id=other.id, username="editor", password_hash=hasher.hash(secret)))
        org = db.get(Organization, owner["organization_id"])
        db.commit()
    for workspace, name in ((org.slug, "viewer"), (other.slug, "editor")):
        r = ok(
            client.post(
                "auth/login", json=dict(workspace=workspace, username=name, password=secret)
            )
        )
        client.headers["Authorization"] = "Bearer " + r["access_token"]
        assert (
            client.get("hs/conversations/" + thread["conversation_id"] + "/messages").status_code
            == 404
        )
        if name == "viewer":
            assert client.get(path).status_code == 200
            assert (
                client.patch(path, json=change(info, fields={"currency": "JPY"})).status_code == 403
            )
            assert post_files(client, job, [("x.xlsx", book())]).status_code == 403
        else:
            for url in (
                path,
                "jobs/" + job["id"],
                "files/" + f["id"] + "/content",
                "tasks/" + f["id"],
                "documents/" + f["documents"][0]["id"] + "/observations",
                path + "/history",
                path + "/mapping",
            ):
                assert client.get(url).status_code == 404
            assert ok(client.get("dashboard"))["total"] == 0
    client.headers.pop("Authorization")
    response = client.post("auth/login", json={"password": secret * 8})
    assert response.status_code == 422 and secret not in response.text
    response = client.post(
        "auth/login", json={"workspace": "bad\x00org", "username": "test", "password": secret}
    )
    assert response.status_code == 422 and secret not in response.text
    assert post_files(client, job, [("x.xlsx", b"invalid")]).status_code == 401
    assert client.get("/api/v1/jobs").status_code in (401, 404)
    assert client.post("jobs", content=b" " * 525000).status_code == 413
    assert "no-store" in client.get("jobs").headers["cache-control"]


def test_worker_recovery_and_stale_leases(client):
    from zeikan.db import session
    from zeikan.models import Source, now
    from zeikan.worker import claim, failed, save_result

    job = create(client)
    ticket = ok(post_files(client, job, [("one.xlsx", book())]), 202)["files"][0]
    task, _ = claim()
    assert str(task.id) == ticket["file_id"]
    with session() as db:
        db.get(Source, task.id).available_at = now() - timedelta(seconds=1)
        db.commit()
    next_task, _ = claim()
    save_result(task, {"documents": [], "attachments": [], "warnings": []})
    assert ok(client.get("tasks/" + str(task.id)))["state"] == "PROCESSING"
    failed(next_task, "Simulated parse failure", transient=False)
    latest = ok(client.get("jobs/" + job["id"]))
    assert latest["files"][0]["state"] == "FAILED"
    ok(client.post("tasks/" + str(task.id) + "/retry", json=change(latest)), 202)
    assert process_all() == 1
    assert ok(client.get("tasks/" + str(task.id)))["state"] == "READY"


def test_concurrent_edits_do_not_overwrite(client):
    job = create(client)
    path = "drafts/" + job["draft_id"]

    def patch(value):
        return client.patch(path, json=change(job, fields={"currency": value})).status_code

    with ThreadPoolExecutor(2) as executor:
        results = list(executor.map(patch, ("USD", "VND")))
    assert sorted(results) == [200, 409]
    assert ok(client.get(path))["revision"] == 2


def test_extra_packing_rows_block_until_explained(client):
    _, path = ready_job(client, packing=True, extra=True)
    draft = select_invoice(client, path)
    draft = ok(client.patch(path, json=change(draft, fields=header("IMPORT"))))
    view = ok(client.get(path))
    line = path + "/lines/" + view["lines"][0]["id"]
    draft = ok(client.patch(line, json=change(draft, fields={"country_of_origin": "JP"})))
    draft = ok(client.post(line + "/hs-decisions", json=change(draft, code="61091010")), 201)
    issues = ok(client.get(path + "/issues?blocking_only=true"))
    assert len(issues) == 1
    issue = issues[0]
    assert (
        issue["field"].endswith("/packing/unmatched") and issue["sources"][0]["quantity"] == "900"
    )
    assert (
        client.post(path + "/complete", json={"expected_revision": draft["revision"]}).status_code
        == 422
    )
    draft = ok(
        client.post(
            path + "/issues/responses", json=change(draft, fingerprint=issue["fingerprint"])
        )
    )
    assert (
        ok(client.post(path + "/complete", json={"expected_revision": draft["revision"]}))["status"]
        == "COMPLETED"
    )


def test_total_resolution_does_not_carry_to_new_invoice(client):
    _, path = ready_job(client, second=True, mismatch=True)
    mapping = ok(client.get(path + "/mapping"))
    state = select_invoice(client, path)

    def discrepancy():
        return next(
            i
            for i in ok(client.get(path + "/issues"))
            if i["field"] == "header/total_amount" and i["status"] == "MISMATCH"
        )

    first = discrepancy()
    state = ok(
        client.post(
            path + "/issues/responses", json=change(state, fingerprint=first["fingerprint"])
        )
    )
    assert not discrepancy()["blocking"]
    ok(
        client.post(
            path + "/invoice",
            json=change(
                state, document_id=mapping["invoices"][1]["document_id"], replace_lines=True
            ),
        )
    )
    second = discrepancy()
    assert second["fingerprint"] != first["fingerprint"] and second["blocking"]


def test_wrong_office_extension_does_not_poison_deduplication(client):
    import xlwt

    legacy = xlwt.Workbook()
    sheet = legacy.add_sheet("Sample")
    sheet.write(0, 0, "Commercial Invoice")
    data = BytesIO()
    legacy.save(data)
    job = create(client)
    for bad, good, payload in (("x.msg", "x.xls", data.getvalue()), ("y.xlsm", "y.xlsx", book())):
        assert post_files(client, job, [(bad, payload)]).status_code == 422
        result = ok(post_files(client, job, [(good, payload)]), 202)
        assert not result["files"][0]["duplicate"]
        assert process_all() == 1
        assert ok(client.get("tasks/" + result["files"][0]["file_id"]))["state"] == "READY"
    assert len(ok(client.get("jobs/" + job["id"]))["files"]) == 2
