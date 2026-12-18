"""Qwen Book Studio — Tomey General Company, LLC Standalone Local FastAPI App."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, status
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse

from .qwen_controller import ControllerPolicyError, QwenBackendError, qwen_controller
from .routers import books, controller, studio_ui, style

BRAND_DIR = Path(__file__).resolve().parent / "brand"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Crash/reboot recovery: automatically resume any book with autopilot_enabled=1
    qwen_controller.resume_enabled_autopilots()
    yield
    for pid in list(qwen_controller._autopilot_tasks.keys()):
        qwen_controller._autopilot_stop_flags[pid] = True


app = FastAPI(
    title="Tomey General Company — Qwen Book Studio",
    description=(
        "100% local Qwen book writing studio built on Tomey General Company's WALT/MAVIS/LOTUS "
        "controller-owned context architecture with SQLite WAL checkpoints, SHA-256 receipts, "
        "chunked READ stage, sequential stage gates, sentence-by-sentence review, and overnight autopilot."
    ),
    version="1.1.0",
    lifespan=lifespan,
)


@app.exception_handler(ControllerPolicyError)
async def handle_controller_policy_error(_request: Request, exc: ControllerPolicyError) -> JSONResponse:
    code_to_status = {
        "CONTROLLER_PAUSED": status.HTTP_503_SERVICE_UNAVAILABLE,
        "RATE_LIMITED": status.HTTP_429_TOO_MANY_REQUESTS,
        "STAGE_GATE_LOCKED": status.HTTP_409_CONFLICT,
        "STAGE_APPROVAL_REQUIRED": status.HTTP_409_CONFLICT,
        "SOURCE_DOSSIER_REQUIRED": status.HTTP_409_CONFLICT,
        "PROJECT_NOT_FOUND": status.HTTP_404_NOT_FOUND,
        "BEAT_NOT_FOUND": status.HTTP_404_NOT_FOUND,
        "EDITORIAL_POLICY_BLOCKED": status.HTTP_422_UNPROCESSABLE_ENTITY,
        "SOURCE_DIGEST_DRIFT": status.HTTP_409_CONFLICT,
        "BEAT_EMPTY": status.HTTP_409_CONFLICT,
        "MODEL_NOT_ALLOWED": status.HTTP_400_BAD_REQUEST,
        "REMOTE_HOST_BLOCKED": status.HTTP_403_FORBIDDEN,
    }
    http_status = code_to_status.get(exc.code, status.HTTP_400_BAD_REQUEST)
    return JSONResponse(
        status_code=http_status,
        content={"ok": False, "code": exc.code, "detail": str(exc)},
    )


@app.exception_handler(QwenBackendError)
async def handle_qwen_backend_error(_request: Request, exc: QwenBackendError) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_502_BAD_GATEWAY,
        content={"ok": False, "code": "OLLAMA_UNAVAILABLE", "detail": str(exc)},
    )


@app.get("/brand/{asset_name}", include_in_schema=False)
async def serve_brand_asset(asset_name: str):
    allowed = {"logo.png", "seal.png"}
    if asset_name not in allowed:
        return JSONResponse(status_code=404, content={"detail": "Not found"})
    path = BRAND_DIR / asset_name
    if not path.exists():
        return JSONResponse(status_code=404, content={"detail": "Brand asset missing"})
    return FileResponse(path, media_type="image/png")


@app.get("/healthz", tags=["health"])
async def health_check():
    return {"status": "healthy", "provider": "local_qwen_ollama", "brand": "Tomey General Company, LLC"}


@app.get("/", include_in_schema=False)
async def root_redirect():
    return RedirectResponse(url="/studio")


app.include_router(controller.router, prefix="/api/v1", tags=["controller"])
app.include_router(books.router, prefix="/api/v1", tags=["books"])
app.include_router(style.router, prefix="/api/v1", tags=["style"])
app.include_router(studio_ui.router, tags=["studio"])
