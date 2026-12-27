"""No credentials or real workspace. Stateful Notion HTTP contract for T3–T4."""

import json
from tempfile import NamedTemporaryFile
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import httpx2 as http
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.notion_sync import APPLICATION, COMPANY

A, C = str(uuid4()), str(uuid4())
ORIGIN = "chrome-extension://" + "a" * 32
ROOT = "/api/v1/notion/"


def parts(text):
    return [{"plain_text": text, "type": "text"}]


def ok(data):
    return http.Response(200, json=data)


class Workspace:
    def __init__(self):
        self.pages = {A: [], C: []}
        self.blocks = []
        self.writes = []
        self.revoked = False
        self.timeout = False
        self.fail_after_blocks = False
        self.throttle = 0
        self.calls = 0
        self.owner = str(uuid4())
        self.workspace = str(uuid4())

    def schema(self, source):
        return {
            "id": source,
            "object": "data_source",
            "title": parts("Roles" if source == A else "Companies"),
            "parent": {"database_id": source},
            "properties": {
                name: {"id": name, "type": kind}
                for name, kind in (APPLICATION if source == A else COMPANY).items()
            },
        }

    def __call__(self, req):
        self.calls += 1
        path = req.url.path.removeprefix("/v1/").split("/")
        data = json.loads(req.content or b"{}")
        if path[0] == "oauth":
            assert data["code"] == "fake-code" and req.headers[
                "authorization"
            ].startswith("Basic ")
            return ok(
                {
                    "access_token": "synthetic-access",
                    "owner": {"type": "user", "user": {"id": self.owner}},
                    "workspace_id": self.workspace,
                    "workspace_name": "Demo",
                }
            )
        assert req.headers["authorization"] == "Bearer synthetic-access"
        if self.revoked:
            return http.Response(403)
        if self.throttle:
            self.throttle -= 1
            return http.Response(429, headers={"Retry-After": "1"})
        if path[0] == "search":
            rows = [self.schema(A), self.schema(C)]
        elif path[0] == "data_sources":
            if len(path) == 2:
                return ok(self.schema(path[1]))
            key = data["filter"]["rich_text"]["equals"]
            rows = [
                r
                for r in self.pages[path[1]]
                if r["properties"]["key"]["rich_text"][0]["plain_text"] == key
            ]
        elif path[0] == "pages":
            self.writes.append(path)
            if len(path) == 1:
                source = data["parent"]["data_source_id"]
                page = {
                    "id": str(uuid4()),
                    "properties": {
                        name: {
                            **prop,
                            prop["type"]: None if prop["type"] == "url" else [],
                        }
                        for name, prop in self.schema(source)["properties"].items()
                    },
                }
                self.pages[source].append(page)
            else:
                page = next(
                    r
                    for rows in self.pages.values()
                    for r in rows
                    if r["id"] == path[1]
                )
            for name, payload in data["properties"].items():
                kind, content = next(iter(payload.items()))
                page["properties"][name][kind] = (
                    content if kind == "url" else parts(content[0]["text"]["content"])
                )
            if self.timeout:
                self.timeout = False
                raise http.ReadTimeout("private response")
            return ok(page)
        elif req.method == "PATCH":
            self.writes.append(path)
            for block in data.get("children", [data]):
                if "children" in data:
                    obj = {"id": str(uuid4()), "type": block["type"]}
                    self.blocks.append(obj)
                else:
                    obj = next(b for b in self.blocks if b["id"] == path[1])
                kind = obj["type"]
                obj[kind] = {
                    "rich_text": parts(block[kind]["rich_text"][0]["text"]["content"])
                }
            if self.fail_after_blocks:
                self.revoked = True
                raise http.ReadTimeout("private")
            return ok({})
        else:
            rows = self.blocks
        return ok({"has_more": False, "results": rows})


def connect(client):
    start = client.post(ROOT + "start").json()
    state = parse_qs(urlsplit(start["url"]).query)["state"][0]
    client.headers["X-Copilot-Session"] = start["session"]
    body = {"state": state, "code": "fake-code"}
    res = client.post(ROOT + "exchange", json=body)
    assert res.status_code == 200 and "synthetic-access" not in res.text
    return body


@pytest.fixture
def journal_file():
    with NamedTemporaryFile(delete_on_close=False) as journal:
        journal.close()
        yield journal.name


@pytest.fixture
def pilot(journal_file):
    w = Workspace()
    app = create_app(
        Settings(
            extension_id="a" * 32,
            notion_client_id="fake",
            notion_client_secret="demo-only",
            notion_journal=journal_file,
        )
    )
    app.state.notion_transport = http.MockTransport(w)
    with TestClient(app, headers={"Origin": ORIGIN}) as client:
        yield client, w


def proposal(date="29 Dec", skill="Rust", role="Analyst"):
    rows = {
        "company": "Synthetic Orchard",
        "role": role,
        "deadline": date,
        "required_skills": skill,
        "compensation": "8 LPA only on conversion",
        "stipend": "INR 20000/month",
    }
    return {
        "cycle": "2026-27",
        "posting": "a" * 64,
        "application": {"source": A, "mapping": {n: n for n in APPLICATION}},
        "company": {"source": C, "mapping": {n: n for n in COMPANY}},
        "brief": {
            "approved": True,
            "unread": False,
            "excerpts": [
                {"field": k, "text": v, "line": i, "source": "page"}
                for i, (k, v) in enumerate(rows.items(), 1)
            ],
        },
    }


def preview(c, **kwargs):
    response = c.post(ROOT + "preview", json=proposal(**kwargs))
    assert response.status_code == 200, response.text
    return response.json()


def decide(c, p, approved=True):
    return c.post(ROOT + "commit", json={"preview": p["preview"], "approved": approved})


def test_oauth_selection_mapping_decline_and_revocation(pilot):
    c, w = pilot
    assert (
        c.post(
            ROOT + "start", headers={"origin": "https://example.invalid"}
        ).status_code
        == 403
    )
    assert (
        c.post(ROOT + "exchange", json={"state": "bad", "code": "fake"}).status_code
        == 403
    )
    code = connect(c)
    assert c.post(ROOT + "exchange", json=code).status_code == 403
    assert (
        c.post(ROOT + "schema", json={"application": A, "company": C}).status_code
        == 200
    )
    bad = proposal()
    bad["application"]["mapping"]["role"] = "company"
    assert c.post(ROOT + "preview", json=bad).status_code == 422
    p = preview(c)
    assert p["changes"]["application"]["deadline"]["after"] == "29 Dec"
    assert decide(c, p, False).json()["status"] == "declined"
    assert decide(c, p).status_code == 409
    p = preview(c)
    w.revoked = True
    assert decide(c, p).json()["code"] == "reconnect"
    assert not w.writes


def test_save_revision_duplicate_recovery_and_redaction(pilot, caplog):
    c, w = pilot
    connect(c)
    p = preview(c)
    w.timeout = True
    result = decide(c, p)
    assert result.json()["status"] == "verified"
    assert decide(c, p).json() == result.json()
    assert len(w.writes) == 3 and len(w.pages[A]) == len(w.pages[C]) == 1
    app = w.pages[A][0]["properties"]
    app["notes"] = {
        "id": "notes",
        "type": "rich_text",
        "rich_text": parts("private notes"),
    }
    app["status"] = {"id": "status", "type": "status", "status": {"name": "applied"}}
    w.blocks.append({"type": "paragraph", "id": "private"})
    revision = preview(c, date="27 Dec", skill="Lua")
    assert set(revision["changes"]["application"]) == {"deadline", "revision"}
    assert len(revision["changes"]["blocks"]) == 1
    assert decide(c, revision).status_code == 200
    assert app["deadline"]["rich_text"] == parts("27 Dec")
    assert (
        app["notes"]["rich_text"] == parts("private notes")
        and app["status"]["status"]["name"] == "applied"
    )
    assert w.blocks[-1]["id"] == "private"
    assert decide(c, preview(c, role="Designer")).status_code == 200
    assert len(w.pages[C]) == 1 and len(w.pages[A]) == 2 and len(w.blocks) == 5
    for term in (
        "Synthetic Orchard",
        "synthetic-access",
        "fake-code",
        "private notes",
        "27 Dec",
    ):
        assert term not in caplog.text


def test_stale_changed_and_conflicting_fields(pilot):
    c, w = pilot
    connect(c)
    stale = preview(c)
    newer = preview(c)
    assert decide(c, stale).status_code == 409 and not w.writes
    assert decide(c, newer).status_code == 200
    disputed = proposal()
    disputed["brief"]["excerpts"].append(
        {"field": "deadline", "text": "27 Dec", "line": 1, "source": "file"}
    )
    change = c.post(ROOT + "preview", json=disputed).json()
    assert "deadline" in change["changes"]["withheld"]
    assert "deadline" not in change["changes"]["application"]
    w.blocks[1]["bulleted_list_item"]["rich_text"][0]["plain_text"] += " manual edit"
    assert decide(c, change).status_code == 409
    assert len(w.writes) == 3


def test_interrupted_report_then_reconnect_reconciles_without_replay(pilot):
    c, w = pilot
    connect(c)
    w.fail_after_blocks = True
    p = preview(c)
    assert decide(c, p).status_code == 403
    assert c.post(ROOT + "status").json()["steps"] == ["company"]
    assert len(w.pages[C]) == 1 and not w.pages[A]
    w.revoked = w.fail_after_blocks = False
    connect(c)
    again = preview(c)
    assert again["changes"]["blocks"] == []
    assert decide(c, again).status_code == 200
    assert len(w.writes) == 3


def test_throttling_stops_and_recovers(pilot, monkeypatch):
    c, w = pilot
    connect(c)
    waits = []

    async def sleep(seconds):
        waits.append(seconds)

    monkeypatch.setattr("app.notion_api.asyncio.sleep", sleep)
    w.throttle = 3
    assert c.post(ROOT + "preview", json=proposal()).status_code == 429
    assert waits == [1, 1, 1]
    assert preview(c) and not w.writes


def test_expiry_and_other_session_cannot_authorize(pilot, monkeypatch):
    from app import notion_routes

    c, w = pilot
    connect(c)
    old = c.headers["x-copilot-session"]
    p = preview(c)
    connect(c)
    assert decide(c, p).status_code == 409
    c.headers["X-Copilot-Session"] = old
    future = notion_routes.monotonic() + 301
    monkeypatch.setattr(notion_routes, "monotonic", lambda: future)
    assert decide(c, p).json()["code"] == "stale"
    assert c.post(ROOT + "disconnect").status_code == 200
    assert decide(c, p).status_code == 401
    assert not w.writes


def test_explicit_public_links_and_no_extra_private_inputs(pilot):
    c, w = pilot
    connect(c)
    data = proposal()
    data["alumni"] = ["https://www.linkedin.com/in/synthetic-only"]
    data["experience"] = {
        "campus": "Synthetic Campus",
        "date_reported": "2024-01-01",
        "topic": "Rust",
        "url": "https://example.invalid/story",
    }
    response = c.post(ROOT + "preview", json=data)
    assert response.status_code == 200
    view = response.json()["changes"]
    assert "Current employment unverified" in str(view["blocks"])
    assert "Synthetic Campus · 2024-01-01 · Analyst · Rust" in str(view["blocks"])
    assert (
        c.post(ROOT + "preview", json=data | {"resume": "do not send"}).status_code
        == 422
    )
    data["experience"]["topic"] = "Other"
    assert c.post(ROOT + "preview", json=data).status_code == 422
    assert not w.writes


def test_unknown_create_stops_without_reissuing(pilot):
    c, w = pilot
    connect(c)
    p = preview(c)

    def lost(req):
        if req.url.path == "/v1/pages":
            w.writes.append("unconfirmed")
            raise http.ReadTimeout("private")
        return w(req)

    c.app.state.notion_transport = http.MockTransport(lost)
    assert decide(c, p).json()["code"] == "uncertain"
    assert decide(c, p).status_code == 409
    assert c.post(ROOT + "preview", json=proposal()).json()["code"] == "uncertain"
    assert w.writes == ["unconfirmed"]


def test_definite_refusal_can_be_retried_with_fresh_approval(pilot):
    c, w = pilot
    connect(c)
    p = preview(c)
    c.app.state.notion_transport = http.MockTransport(
        lambda req: http.Response(403) if req.url.path == "/v1/pages" else w(req)
    )
    assert decide(c, p).status_code == 403
    assert not w.writes
    c.app.state.notion_transport = http.MockTransport(w)
    connect(c)
    assert decide(c, preview(c)).status_code == 200
    w.pages[A].append(w.pages[A][0])
    assert c.post(ROOT + "preview", json=proposal()).json()["code"] == "ambiguous"


def test_fresh_backend_reconciles_after_interruption(pilot, journal_file):
    c, w = pilot
    connect(c)
    p = preview(c)
    w.fail_after_blocks = True
    assert decide(c, p).status_code == 403
    w.revoked = w.fail_after_blocks = False
    restarted = create_app(
        Settings(
            environment="test",
            extension_id="a" * 32,
            notion_client_id="fake",
            notion_client_secret="demo-only",
            notion_journal=journal_file,
        )
    )
    restarted.state.notion_transport = http.MockTransport(w)
    with TestClient(restarted, headers={"Origin": ORIGIN}) as fresh:
        assert decide(fresh, p).status_code == 401
        connect(fresh)
        pending = preview(fresh)
        assert not pending["changes"]["blocks"] and not pending["changes"]["company"]
        assert decide(fresh, pending).status_code == 200
        assert len(w.pages[C]) == len(w.pages[A]) == 1 and len(w.writes) == 3
