"""HTTP entrypoint for the phase-one API. Only the API and its reference are served."""

import logging
import time
from uuid import uuid4

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from starlette.datastructures import Headers, MutableHeaders

from zeikan.config import ROOT, STATE, settings
from zeikan.hs import lookup
from zeikan.responses import Error
from zeikan.routes import auth, drafts, hscode, jobs
from zeikan.storage import MAX_REQUEST, store

log = logging.getLogger("zeikan.api")
API = "/api/v1"
DOC_ROOT = ROOT / "node_modules/swagger-ui-dist"


class RequestLimits:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        request_id = str(uuid4())

        async def reply(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["X-Request-Id"] = request_id
                headers["Cache-Control"] = "private, no-store"
                headers["X-Content-Type-Options"] = "nosniff"
                headers["X-Frame-Options"] = "DENY"
                headers["Referrer-Policy"] = "no-referrer"
                headers["Content-Security-Policy"] = (
                    "default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'"
                )
            await send(message)

        async def reject(status, msg):
            await JSONResponse({"detail": msg}, status_code=status)(scope, receive, reply)

        if scope["method"] in ("POST", "PUT", "PATCH", "DELETE"):
            meta = Headers(scope=scope)
            raw = meta.get("content-length")
            if not raw or "transfer-encoding" in meta:
                return await reject(411, "Cần gửi Content-Length.")
            if not raw.isascii() or not raw.isdecimal() or len(raw) > 14:
                return await reject(400, "Kích thước yêu cầu không hợp lệ.")
            limit = MAX_REQUEST if scope["path"].endswith("/files") else 512 * 1024
            if int(raw) > limit:
                return await reject(413, "Nội dung vượt giới hạn.")
        try:
            await self.app(scope, receive, reply)
        except Exception as exc:
            log.error("Request failed: %s [%s]", type(exc).__name__, request_id)
            await reject(500, "Yêu cầu chưa hoàn tất. Xem mã X-Request-Id để tra cứu.")


app = FastAPI(
    title="ZEIKAN · API chứng từ và HS",
    version="1.0.0",
    description="""Xử lý hồ sơ đường biển nhập và xuất khẩu, đối chiếu chứng từ, hoàn thiện bản nháp và tra cứu HS.

Đăng nhập qua POST /api/v1/auth/login. Dùng access_token ở Authorize. Mỗi lần cập nhật cần expected_revision mới nhất. Phản hồi 409 yêu cầu tải lại dữ liệu. Hai thao tác tạo hồ sơ và tải tệp hỗ trợ Idempotency-Key.

Hệ thống chỉ lưu bản nháp nội bộ. Không truyền dữ liệu tới cơ quan hải quan.""",
    docs_url=None,
    redoc_url=None,
    swagger_ui_oauth2_redirect_url=None,
    redirect_slashes=False,
)
origins = [s.strip() for s in settings().get("ZEIKAN_ALLOWED_ORIGINS", "").split(",") if s.strip()]
if origins:
    if "*" in origins:
        raise RuntimeError("Cần chỉ định từng origin được phép.")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH"],
        allow_headers=["Authorization", "Idempotency-Key", "Content-Type"],
        expose_headers=["X-Request-Id", "ETag"],
    )
app.add_middleware(RequestLimits)
errors = {
    code: {"model": Error, "description": msg}
    for code, msg in (
        (401, "Phiên làm việc không hợp lệ"),
        (403, "Không đủ quyền"),
        (404, "Không tìm thấy"),
        (409, "Bản nháp đã thay đổi hoặc thao tác xung đột"),
        (411, "Thiếu Content-Length"),
        (413, "Vượt dung lượng"),
        (422, "Dữ liệu cần điều chỉnh"),
        (429, "Vượt tần suất"),
        (503, "Dịch vụ tạm gián đoạn"),
    )
}
for module in (auth, jobs, drafts, hscode):
    app.include_router(module.router, prefix=API, responses=errors)


@app.exception_handler(RequestValidationError)
async def bad_request(request: Request, exc: RequestValidationError):
    # Do not echo form bodies, passwords or other rejected input.
    return JSONResponse(
        {"detail": [{"loc": list(e["loc"]), "type": e["type"]} for e in exc.errors()]},
        status_code=422,
    )


@app.exception_handler(SQLAlchemyError)
@app.exception_handler(httpx.HTTPError)
async def unavailable(request: Request, exc: Exception):
    log.warning("Temporary dependency failure: %s", type(exc).__name__)
    return JSONResponse({"detail": "Tạm thời không kết nối được dịch vụ lưu trữ."}, status_code=503)


@app.get("/health", tags=["Vận hành"])
def health() -> dict[str, str]:
    """Trạng thái tiến trình HTTP. Không đánh thức máy chủ PostgreSQL."""
    return {"status": "ok", "service": "zeikan-api", "version": app.version}


@app.get(API + "/ready", tags=["Vận hành"], responses=errors)
def ready(actor: auth.Actor, db: auth.DB) -> dict[str, bool]:
    """Kiểm tra PostgreSQL, kho tệp, worker và danh mục tham chiếu sau đăng nhập."""
    db.execute(text("select 1"))
    db.commit()
    store().ready()
    pulse = STATE / "worker.pulse"
    state = {
        "postgres": True,
        "storage": True,
        "worker": pulse.exists() and time.time() - pulse.stat().st_mtime < 240,
        "hs": lookup("01012100") is not None,
    }
    if not all(state.values()):
        raise HTTPException(503, state)
    return state


@app.get("/docs", include_in_schema=False)
def docs():
    return get_swagger_ui_html(
        openapi_url="/openapi.json",
        title=app.title,
        swagger_js_url="/docs/swagger-ui-bundle.js",
        swagger_css_url="/docs/swagger-ui.css",
        swagger_favicon_url="data:,",
        swagger_ui_parameters={
            "validatorUrl": None,
            "persistAuthorization": False,
            "defaultModelsExpandDepth": -1,
            "displayRequestDuration": True,
        },
    )


@app.get("/docs/{asset}", include_in_schema=False)
def swagger_asset(asset: str):
    if asset not in ("swagger-ui-bundle.js", "swagger-ui.css"):
        raise HTTPException(404)
    return FileResponse(DOC_ROOT / asset)
