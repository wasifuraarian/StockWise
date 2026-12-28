"""StockWise API and built React frontend served from one local address."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy.exc import IntegrityError, OperationalError

import app.models  # noqa: F401 (registers every table on Base.metadata)
from app.core.config import settings
from app.core.dependencies import require_user
from app.core.exceptions import DomainError
from app.database.base import Base
from app.database.session import engine
from app.routes import (
    alerts,
    auth,
    catalog,
    dashboard,
    fleet,
    forecast,
    inventory,
    products,
    purchase_orders,
    restock,
    returns,
    sales,
    shops,
    staff,
    stock,
    system,
    transfers,
)

log = logging.getLogger("stockwise")
PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        Base.metadata.create_all(bind=engine)
    except Exception as exc:  # keep API available so health reports the DB problem
        log.error(
            "Could not create tables - check that XAMPP MySQL is running, "
            "the stockwise database exists, and backend/.env is correct: %s",
            exc,
        )
    yield


def create_app() -> FastAPI:
    application = FastAPI(title="StockWise API", version="1.1.0", lifespan=lifespan)

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.exception_handler(DomainError)
    async def domain_error_handler(_: Request, exc: DomainError):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    @application.exception_handler(IntegrityError)
    async def integrity_error_handler(_: Request, exc: IntegrityError):
        return JSONResponse(
            status_code=409,
            content={"detail": "The change conflicts with existing data (duplicate or in use)."},
        )

    @application.exception_handler(OperationalError)
    async def db_error_handler(_: Request, exc: OperationalError):
        return JSONResponse(status_code=503, content={"detail": "Database is unavailable."})

    # Every URL is declared in app/routes; each route calls one controller.
    # Health and sign-in/registration are public; every other route needs a login.
    for module in (system, auth):
        application.include_router(module.router, prefix="/api")
    for module in (
        catalog,
        products,
        stock,
        fleet,
        restock,
        alerts,
        sales,
        forecast,
        purchase_orders,
        dashboard,
        inventory,
        transfers,
        returns,
        staff,
        shops,
    ):
        application.include_router(
            module.router, prefix="/api", dependencies=[Depends(require_user)]
        )

    # Serve the production React build from the same origin as the API.
    # The fallback supports React Router URLs such as /products and /stock.
    @application.get("/", include_in_schema=False)
    def frontend_root():
        index_file = FRONTEND_DIST / "index.html"
        if index_file.is_file():
            return FileResponse(index_file)
        return {
            "name": "StockWise API",
            "docs": "/docs",
            "message": "Frontend build not found. Run start.cmd from the project folder.",
        }

    @application.get("/{full_path:path}", include_in_schema=False)
    def frontend_fallback(full_path: str):
        # Unknown API URLs should remain API 404s, not return the React app.
        if full_path == "api" or full_path.startswith("api/"):
            return JSONResponse(status_code=404, content={"detail": "Not Found"})

        index_file = FRONTEND_DIST / "index.html"
        if not index_file.is_file():
            return JSONResponse(status_code=404, content={"detail": "Frontend build not found"})

        dist_root = FRONTEND_DIST.resolve()
        requested_file = (dist_root / full_path).resolve()
        if requested_file.is_relative_to(dist_root) and requested_file.is_file():
            return FileResponse(requested_file)

        # Unknown frontend paths are handled by the React router.
        return FileResponse(index_file)

    return application


app = create_app()
