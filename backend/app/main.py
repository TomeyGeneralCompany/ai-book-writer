"""Qwen Book Studio — Standalone Pure-Local FastAPI Application (Zero Cloud/SaaS Bloat)."""

from __future__ import annotations

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse, RedirectResponse

from .qwen_controller import ControllerPolicyError, QwenBackendError
from .routers import books, controller, studio_ui

app = FastAPI(
    title="Qwen Book Studio",
    description=(
        "100% local Qwen book writing studio built on a WALT/MAVIS/LOTUS-style controller: "
        "SQLite WAL state & receipts, chunked READ stage, sequential stage gates, 150-250 beat chunking "
        "with word floors, Rolling State Ledger + ~1,500-word verbatim Prose Anchor, "
        "Deterministic Anti-LLM Style Gate, and unattended crash-safe autopilot."
    ),
    version="1.0.0",
)


@app.exception_handler(ControllerPolicyError)
async def handle_controller_policy_error(_request: Request, exc: ControllerPolicyError) -> JSONResponse:
    code_to_status = {
        "CONTROLLER_PAUSED": status.HTTP_503_SERVICE_UNAVAILABLE,
        "RATE_LIMITED": status.HTTP_429_TOO_MANY_REQUESTS,
        "STAGE_GATE_LOCKED": status.HTTP_409_CONFLICT,
        "STAGE_APPROVAL_REQUIRED": status.HTTP_409_CONFLICT,
        "PROJECT_NOT_FOUND": status.HTTP_404_NOT_FOUND,
        "BEAT_NOT_FOUND": status.HTTP_404_NOT_FOUND,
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


@app.get("/healthz", tags=["health"])
async def health_check():
    return {"status": "healthy", "provider": "local_qwen_ollama"}


@app.get("/", include_in_schema=False)
async def root_redirect():
    return RedirectResponse(url="/studio")


app.include_router(controller.router, prefix="/api/v1", tags=["controller"])
app.include_router(books.router, prefix="/api/v1", tags=["books"])
app.include_router(studio_ui.router, tags=["studio"])
