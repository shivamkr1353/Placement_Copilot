import asyncio
import json
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app.main import create_app


@pytest.fixture
def api():
    app = create_app(
        Settings(environment="test", docs_enabled=True, request_timeout_seconds=0.2)
    )

    @app.get("/test/{number}")
    async def validate(number: int):
        raise RuntimeError("private exception")

    @app.get("/slow")
    async def slow():
        await asyncio.sleep(5)

    return app


def test_lifecycle(api, caplog):
    assert not api.state.ready
    with TestClient(api) as client:
        assert client.get("/api/v1/health").json() == {"status": "ok"}
        assert client.get("/api/v1/ready").json() == {"status": "ready"}
    assert not api.state.ready
    events = [
        json.loads(r.message)["event"] for r in caplog.records if r.name == "copilot"
    ]
    assert events == ["startup", "request", "request", "shutdown"]


def test_readiness_recovers_without_losing_liveness(api):
    with TestClient(api) as client:
        api.state.ready = False
        response = client.get("/api/v1/ready")
        assert response.status_code == 503
        assert response.headers["retry-after"] == "1"
        assert response.json()["code"] == "not_ready"
        assert response.json()["retryable"] is True
        assert client.get("/api/v1/health").status_code == 200
        api.state.ready = True
        assert client.get("/api/v1/ready").status_code == 200


def test_request_ids_are_generated_per_request(api):
    with TestClient(api) as client:
        ids = [
            UUID(
                client.get(
                    "/api/v1/health", headers={"X-Request-ID": "private"}
                ).headers["X-Request-ID"]
            )
            for _ in range(2)
        ]
    assert ids[0] != ids[1]
    assert all(value.version == 4 for value in ids)


@pytest.mark.parametrize(
    "path,status,code",
    [
        ("/private", 404, "not_found"),
        ("/test/private", 422, "invalid_request"),
        ("/test/1", 500, "internal_error"),
        ("/slow", 504, "timeout"),
    ],
)
def test_safe_errors_and_recovery(api, caplog, path, status, code):
    with TestClient(api) as client:
        response = client.get(
            path + "?token=private", headers={"Authorization": "private"}
        )
        assert response.status_code == status
        error = response.json()
        assert set(error) == {"code", "traceId", "message", "retryable"}
        assert error["code"] == code
        assert error["message"]
        assert error["traceId"] == response.headers["X-Request-ID"]
        assert error["retryable"] is (status == 504)
        assert "private" not in response.text
        assert "Traceback" not in response.text
        record = next(
            r for r in caplog.records if r.name == "copilot" and code in r.message
        )
        assert "private" not in record.message
        log = json.loads(record.message)
        assert log["status"] == status
        assert log["method"] == "GET"
        assert log["request_id"] == error["traceId"]
        assert log["latency_ms"] >= 0
        assert client.get("/api/v1/health").status_code == 200


def test_method_not_allowed(api):
    with TestClient(api) as client:
        response = client.post("/api/v1/health")
        assert response.status_code == 405
        assert "GET" in response.headers["allow"]
        assert response.json()["code"] == "method_not_allowed"


def test_public_routes_and_openapi(caplog):
    with TestClient(
        create_app(Settings(environment="test", docs_enabled=True, extension_id=""))
    ) as client:
        assert client.get("/docs").status_code == 200
        schema = client.get("/openapi.json").json()
        assert set(schema["paths"]) == {
            "/api/v1/health",
            "/api/v1/ready",
            "/api/v1/briefs",
        }
        assert "422" in schema["paths"]["/api/v1/briefs"]["post"]["responses"]
        assert "503" in schema["paths"]["/api/v1/ready"]["get"]["responses"]
        assert "ApiError" in schema["components"]["schemas"]
        paths = [
            json.loads(r.message)["path"]
            for r in caplog.records
            if r.name == "copilot" and json.loads(r.message)["event"] == "request"
        ]
        assert paths == ["/docs", "/openapi.json"]


def test_production_hides_docs_even_with_development_defaults():
    settings = Settings(environment="production", docs_enabled=True)
    with TestClient(create_app(settings)) as client:
        for path in ("/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect"):
            assert client.get(path).status_code == 404
        assert client.get("/api/v1/ready").status_code == 200


def test_production_service_auth_and_recovery(caplog):
    from secrets import token_urlsafe

    key = token_urlsafe(32)
    payload = {
        "approved": True,
        "unread": False,
        "excerpts": [
            {"field": "company", "source": "page", "line": 1, "text": "Demo employer"}
        ],
    }
    with TestClient(
        create_app(Settings(environment="production", service_token=""))
    ) as client:
        assert client.post("/api/v1/briefs", json=payload).status_code == 503
    with TestClient(
        create_app(
            Settings(
                environment="production",
                service_token=key,
                extension_id="a" * 32,
                notion_client_id="test",
                notion_client_secret="demo",
            )
        )
    ) as client:
        for route in ("briefs", "notion/start"):
            response = client.post("/api/v1/" + route, json=payload)
            assert response.status_code == 401
            assert response.json()["code"] == "authentication_required"
            assert response.headers["www-authenticate"] == "Bearer"
        assert (
            client.post(
                "/api/v1/briefs",
                json=payload,
                headers={"Authorization": "Bearer wrong"},
            ).status_code
            == 401
        )
        result = client.post(
            "/api/v1/briefs", json=payload, headers={"Authorization": "Bearer " + key}
        )
        assert result.status_code == 200
    assert key not in caplog.text and "Demo employer" not in caplog.text


def test_wrong_path_does_not_redirect_query_values(api):
    with TestClient(api) as client:
        response = client.get("/api/v1/health/?token=private", follow_redirects=False)
        assert response.status_code == 404
        assert "location" not in response.headers
        assert "private" not in response.text


@pytest.mark.parametrize("status", [503, 504])
def test_uncertain_write_does_not_recommend_replay(api, status):
    from fastapi import HTTPException

    @api.post("/write")
    async def write():
        if status == 503:
            raise HTTPException(503, detail="private")
        raise TimeoutError("private")

    with TestClient(api) as client:
        response = client.post("/write")
        assert response.status_code == status
        assert response.json()["retryable"] is False
        assert "private" not in response.text
        assert "saved" in response.json()["message"]
        assert "retry" not in response.json()["message"].lower()


def test_malformed_body_is_not_echoed(api, caplog):
    @api.post("/payload")
    async def payload(body: dict):
        return body

    with TestClient(api) as client:
        response = client.post(
            "/payload",
            content=b'{"private":',
            headers={"Content-Type": "application/json"},
        )
        assert response.status_code == 422
        assert "private" not in response.text
        assert "private" not in caplog.text


def test_config_from_environment(monkeypatch):
    monkeypatch.setenv("COPILOT_DOCS_ENABLED", "false")
    with TestClient(create_app()) as client:
        assert client.get("/openapi.json").status_code == 404
        assert client.get("/docs").status_code == 404
    monkeypatch.setenv("COPILOT_REQUEST_TIMEOUT_SECONDS", "0")
    with pytest.raises(ValidationError):
        Settings()
