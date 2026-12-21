"""FastAPI application entry point."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import router
from app.core.config import settings
from app.core.errors import AppError
from app.demo.visitor import VISITOR_COOKIE

app = FastAPI(title="Pixel Forge AI", version="0.4.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    # Credentials only when the origin list is explicit (never with "*");
    # DELETE serves the pattern library endpoints (FASE 2).
    allow_credentials=settings.cors_allow_credentials and "*" not in settings.cors_origins,
    allow_methods=["POST", "GET", "DELETE"],
    allow_headers=["Content-Type"],
)

app.include_router(router)


@app.middleware("http")
async def demo_cookie_on_error_responses(request: Request, call_next):
    """Keep the anonymous visitor id even if the first request fails."""
    response = await call_next(request)
    signed = getattr(request.state, "visitor_cookie", None)
    if settings.demo_mode and signed and VISITOR_COOKIE not in request.cookies:
        response.set_cookie(
            VISITOR_COOKIE,
            signed,
            httponly=True,
            samesite=getattr(settings, "demo_cookie_samesite", "lax"),
            secure=settings.demo_cookie_secure,
            max_age=60 * 60 * 24 * 30,
            path="/",
        )
    return response


@app.exception_handler(AppError)
async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": exc.code, "message": exc.message}},
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_request: Request, _exc: RequestValidationError) -> JSONResponse:
    # Never include Pydantic's `input` values: they could contain the API key.
    return JSONResponse(
        status_code=400,
        content={
            "error": {
                "code": "invalid_request",
                "message": "La solicitud no es válida. Comprueba la API key y la descripción.",
            }
        },
    )
