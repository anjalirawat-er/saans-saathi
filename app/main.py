"""Main FastAPI application factory and entry point for Saans Saathi."""
import os
from fastapi import FastAPI, Request, Response
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import settings
from app.routes.api import router, limiter

STATIC_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static")


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Adds essential HTTP security headers to protect against XSS and clickjacking."""

    async def dispatch(self, request: Request, call_next):
        response: Response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        # Content Security Policy allowing local assets, Open-Meteo APIs, and Google fonts
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; "
            "connect-src 'self' https://geocoding-api.open-meteo.com https://air-quality-api.open-meteo.com; "
            "img-src 'self' data:; "
            "script-src 'self';"
        )
        return response


def create_app() -> FastAPI:
    """Build and configure the FastAPI application instance."""
    app = FastAPI(
        title="Saans Saathi (साँस साथी)",
        description="Urban Air Quality Assistant API with Gemini AI and Deterministic Fallback",
        version="1.0.0",
        docs_url="/docs" if settings.DEBUG else "/docs",
        redoc_url=None,
    )

    # Attach slowapi rate limiter to app state
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    # Attach security middleware
    app.add_middleware(SecurityHeadersMiddleware)

    # Include API routes
    app.include_router(router)

    # Serve static frontend files
    if os.path.exists(STATIC_DIR):
        app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

        @app.get("/", tags=["Frontend"])
        async def serve_index():
            """Serve the single page application."""
            return FileResponse(os.path.join(STATIC_DIR, "index.html"))

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
