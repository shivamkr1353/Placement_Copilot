from contextlib import asynccontextmanager
from secrets import compare_digest
from typing import Literal

from fastapi import APIRouter, Depends, FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

from .brief import Brief, BriefRequest, build_brief
from .config import Settings
from .errors import ApiError, http_error, validation_error
from .notion_routes import install as install_notion
from .observability import RequestMiddleware, log_event


class Probe(BaseModel):
    status: Literal["ok", "ready"]


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    production = settings.environment == "production"
    service_key = settings.service_token.get_secret_value().encode()
    bearer = HTTPBearer(auto_error=False)

    async def service_access(
        credential: HTTPAuthorizationCredentials | None = Depends(bearer),
    ):
        if len(service_key) < 32:
            raise HTTPException(503)
        if not credential or not compare_digest(
            credential.credentials.encode(), service_key
        ):
            raise HTTPException(401, headers={"WWW-Authenticate": "Bearer"})

    private = [Depends(service_access)] if production else []

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        log_event("startup", environment=settings.environment)
        app.state.ready = True
        try:
            yield
        finally:
            app.state.ready = False
            log_event("shutdown", environment=settings.environment)

    app = FastAPI(
        title="Placement Intelligence Copilot",
        version="0.1.0",
        lifespan=lifespan,
        redirect_slashes=False,
        openapi_url="/openapi.json"
        if settings.docs_enabled and settings.environment != "production"
        else None,
    )
    app.state.ready = False
    app.add_middleware(RequestMiddleware, timeout=settings.request_timeout_seconds)
    app.add_exception_handler(StarletteHTTPException, http_error)
    app.add_exception_handler(RequestValidationError, validation_error)

    api = APIRouter(
        prefix="/api/v1",
        responses={500: {"model": ApiError}, 504: {"model": ApiError}},
    )

    @api.get("/health")
    async def health() -> Probe:
        return Probe(status="ok")

    @api.get("/ready", responses={503: {"model": ApiError}})
    async def ready() -> Probe:
        if not app.state.ready:
            raise HTTPException(503, headers={"Retry-After": "1"})
        return Probe(status="ready")

    @api.post("/briefs", dependencies=private, responses={422: {"model": ApiError}})
    def brief(body: BriefRequest) -> Brief:
        return build_brief(body)

    app.include_router(api)
    if (
        settings.extension_id
        and settings.notion_client_id
        and settings.notion_client_secret.get_secret_value()
    ):
        install_notion(app, settings, private)
    return app


app = create_app()
