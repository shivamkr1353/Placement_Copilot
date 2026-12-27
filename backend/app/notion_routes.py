"""Single-process pilot. Sessions and approvals expire in memory."""

import asyncio
import secrets
from dataclasses import dataclass, field
from time import monotonic
from urllib.parse import urlencode
from uuid import UUID, uuid4

import httpx2 as http
from fastapi import APIRouter, FastAPI, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from .notion_api import Notion, Stop, require
from .notion_sync import (
    APPLICATION,
    COMPANY,
    Journal,
    Plan,
    Proposal,
    digest,
    execute,
    prepare,
)
from .observability import log_event

MESSAGES = {
    "disabled": "Configure Notion OAuth on the local backend first.",
    "reconnect": "Access unavailable. Reconnect and select shared databases again.",
    "mapping": "Choose different sources and a compatible, distinct property for every field.",
    "incomplete": "Check the employer and role and include the unread notice first.",
    "too_long": "A proposed property or section exceeds the Notion text limit. Review the source.",
    "edited": "Managed content changed or disappeared. Review it in Notion before proceeding.",
    "ambiguous": "Ownership or matching is ambiguous. Check for duplicate rows or sections.",
    "stale": "Preview expired or changed. Review a fresh preview.",
    "uncertain": "Save outcome uncertain. Inspect Notion and open a new preview to reconcile.",
    "unavailable": "Notion is unavailable. Wait and open a fresh preview.",
    "provider_rejected": "Notion rejected a request. Check permissions and destination settings.",
    "limit": "Too many results or calls. Narrow the workspace shared with the connection.",
    "invalid_link": "Choose only public LinkedIn profile links without tracking parameters.",
    "invalid_experience": "Check the campus, public source, date and exact required skill.",
    "throttled": "Notion rate limited this request. Wait before opening a fresh preview.",
}


@dataclass
class Approval:
    proposal: Proposal
    plan: Plan
    expires: float
    operation: str = field(default_factory=lambda: uuid4().hex)
    status: str = "preview"
    steps: list[str] = field(default_factory=list)


@dataclass
class Session:
    state: str
    expires: float
    token: str = ""
    owner: str = ""
    workspace: str = ""
    sources: set[str] = field(default_factory=set)
    approval: Approval | None = None


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class Exchange(Input):
    state: str = Field(min_length=1, max_length=256)
    code: str = Field(min_length=1, max_length=4096)


class Selection(Input):
    application: UUID
    company: UUID


class Decision(Input):
    preview: str
    approved: StrictBool


def install(app: FastAPI, settings, private):
    router = APIRouter(prefix="/api/v1/notion", dependencies=private)
    sessions = {}
    lock = asyncio.Lock()
    extension = settings.extension_id
    redirect = f"https://{extension}.chromiumapp.org/notion"
    app.state.notion_transport = None

    @app.exception_handler(Stop)
    async def stopped(request: Request, exc: Stop):
        request.state.error_code = exc.code
        return JSONResponse(
            {
                "code": exc.code,
                "message": MESSAGES.get(
                    exc.code, "Check the destination and review again."
                ),
                "traceId": request.state.request_id,
                "retryable": exc.code == "unavailable",
            },
            status_code=exc.status,
            headers={"Cache-Control": "no-store"},
        )

    def session(request, connected=True):
        require(
            extension
            and settings.notion_client_id
            and settings.notion_client_secret.get_secret_value(),
            "disabled",
            503,
        )
        require(
            request.headers.get("origin") == "chrome-extension://" + extension,
            "reconnect",
            403,
        )
        for sid in list(sessions):
            if sessions[sid].expires <= monotonic():
                del sessions[sid]
        if not connected:
            return
        entry = sessions.get(request.headers.get("x-copilot-session"))
        require(entry and entry.token, "reconnect", 401)
        return entry

    def client():
        return http.AsyncClient(
            transport=app.state.notion_transport,
            trust_env=False,
            timeout=4,
            follow_redirects=False,
        )

    @router.post("/start")
    async def start(request: Request, response: Response):
        session(request, False)
        require(len(sessions) < 64, "limit", 503)
        nonce = secrets.token_urlsafe(32)
        sid = secrets.token_urlsafe(32)
        sessions[sid] = Session(nonce, monotonic() + 300)
        response.headers["Cache-Control"] = "no-store"
        return {
            "session": sid,
            "url": "https://api.notion.com/v1/oauth/authorize?"
            + urlencode(
                {
                    "owner": "user",
                    "client_id": settings.notion_client_id,
                    "redirect_uri": redirect,
                    "response_type": "code",
                    "state": nonce,
                }
            ),
        }

    @router.post("/exchange")
    async def exchange(body: Exchange, request: Request, response: Response):
        session(request, False)
        sid = request.headers.get("x-copilot-session")
        entry = sessions.get(sid)
        require(
            entry
            and entry.state
            and secrets.compare_digest(entry.state.encode(), body.state.encode()),
            "reconnect",
            403,
        )
        sessions.pop(sid)
        async with client() as conn:
            api = Notion(conn, request.state.request_id)
            token = await api.call(
                "oauth/token",
                {
                    "grant_type": "authorization_code",
                    "code": body.code,
                    "redirect_uri": redirect,
                },
                auth=(
                    settings.notion_client_id,
                    settings.notion_client_secret.get_secret_value(),
                ),
            )
            require(
                token.get("owner", {}).get("type") == "user"
                and token.get("access_token"),
                "reconnect",
                403,
            )
            api.token = token["access_token"]
            sources = await api.destinations()
            owner = digest(
                [
                    str(UUID(token["workspace_id"])),
                    str(UUID(token["owner"]["user"]["id"])),
                ]
            )
            sessions[sid] = Session(
                "",
                monotonic() + 1800,
                api.token,
                owner,
                token.get("workspace_name") or "Notion",
                {s["id"] for s in sources},
            )
            response.headers["Cache-Control"] = "no-store"
            return {"workspace": sessions[sid].workspace, "sources": sources}

    @router.post("/disconnect")
    async def disconnect(request: Request):
        session(request, False)
        async with lock:
            sessions.pop(request.headers.get("x-copilot-session"), None)
        return {"disconnected": True}

    def selected(entry, a, b):
        require(a != b and {str(a), str(b)} <= entry.sources, "mapping", 422)

    @router.post("/schema")
    async def schema(body: Selection, request: Request, response: Response):
        async with lock, client() as conn:
            entry = session(request)
            entry.approval = None
            selected(entry, body.application, body.company)
            api = Notion(conn, request.state.request_id, entry.token)
            response.headers["Cache-Control"] = "no-store"
            return {
                "application": await api.schema(body.application),
                "company": await api.schema(body.company),
                "types": {"application": APPLICATION, "company": COMPANY},
            }

    @router.post("/preview")
    async def preview(body: Proposal, request: Request, response: Response):
        async with lock, client() as conn:
            entry = session(request)
            entry.approval = None
            selected(entry, body.application.source, body.company.source)
            api = Notion(conn, request.state.request_id, entry.token)
            plan = await prepare(
                api, Journal(settings.notion_journal), entry.owner, body
            )
            approval = Approval(body, plan, min(monotonic() + 300, entry.expires))
            entry.approval = approval
            response.headers["Cache-Control"] = "no-store"
            return {
                "preview": approval.operation,
                "workspace": entry.workspace,
                "changes": plan.view,
            }

    @router.post("/commit")
    async def commit(body: Decision, request: Request):
        async with lock:
            entry = session(request)
            item = entry.approval
            require(item and item.operation == body.preview, "stale")
            if item.status == "verified":
                return {"status": "verified", "steps": item.steps}
            require(item.status == "preview" and monotonic() < item.expires, "stale")
            if not body.approved:
                entry.approval = None
                return {"status": "declined", "steps": []}
            item.status = "saving"
            try:
                async with client() as conn:
                    api = Notion(conn, item.operation, entry.token)
                    await execute(
                        api,
                        Journal(settings.notion_journal),
                        entry.owner,
                        item.proposal,
                        item.plan,
                        item.steps,
                    )
                item.status = "verified"
            finally:
                if item.status == "saving":
                    item.status = "interrupted"
                log_event(
                    "notion_operation",
                    operation=item.operation,
                    outcome=item.status,
                    verified=len(item.steps),
                )
            return {"status": item.status, "steps": item.steps}

    @router.post("/status")
    async def status(request: Request):
        entry = session(request)
        item = entry.approval
        require(item, "stale")
        return {"preview": item.operation, "status": item.status, "steps": item.steps}

    app.include_router(router)
