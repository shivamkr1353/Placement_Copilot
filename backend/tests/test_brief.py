import pytest
from fastapi.testclient import TestClient

from app.main import create_app


def row(field, text, source="page", line=1):
    return dict(field=field, source=source, line=line, text=text)


def request(*rows):
    return dict(approved=True, excerpts=list(rows), unread=False)


@pytest.fixture
def client():
    with TestClient(create_app()) as session:
        yield session


def test_equivalent_deadlines_and_matching_tracks_are_verified(client):
    payload = request(
        row("role", "Platform Engineering and Field Engineering"),
        row("role", "1: Platform Engineering intern", "file", 1),
        row("role", "2: Field Engineering intern", "file", 2),
        row("deadline", "28 Dec, 9 am", line=2),
        row("deadline", "Mon, 28 Dec · 9:00 am", line=3),
    )
    response = client.post("/api/v1/briefs", json=payload)
    assert response.status_code == 200
    verified = response.json()["verification"]
    assert verified["role"]["value"] == "Platform Engineering and Field Engineering"
    assert verified["deadline"]["value"] == "28 Dec, 9 am"
    assert len(verified["deadline"]["citations"]) == 2

    payload["excerpts"][-1]["text"] = "Mon, 28 Dec · 9:30 am"
    payload["excerpts"][2]["text"] = "1: Field Engineering intern"
    response = client.post("/api/v1/briefs", json=payload)
    assert response.json()["verification"]["deadline"]["status"] == "conflicting"
    assert response.json()["verification"]["role"]["status"] == "conflicting"


def test_reviewed_brief_withholds_conflict_and_keeps_both_sources(client, caplog):
    payload = request(
        row("deadline", "12 June"),
        row("deadline", "13 June", "file"),
        row("role", "Lab trainee", line=2),
        row("required_skills", "Git", line=3),
        row("required_skills", "GIT.", "file", 2),
    )
    payload["corrections"] = {"deadline": "15 June", "role": "Lab intern"}
    response = client.post("/api/v1/briefs", json=payload)
    assert response.status_code == 200
    brief = response.json()
    deadline, role, skills = brief["claims"]
    assert deadline == dict(
        field="deadline",
        value=None,
        status="conflicting",
        citations=["page:1", "file:1"],
    )
    assert role["value"] == "Lab intern" and role["status"] == "corrected"
    assert skills["value"] == "Git" and len(skills["citations"]) == 2
    assert "stipend" in brief["missing"]
    assert "Lab intern" not in caplog.text
    assert client.post("/api/v1/briefs", json=payload).json() == brief


@pytest.mark.parametrize(
    "bad",
    [
        {"approved": False},
        {"approved": 1},
        {"corrections": {"location": "secret"}},
        {"corrections": {"role": "private@example.invalid"}},
        {"excerpts": [row("role", "Email: private@example.invalid")]},
        {"excerpts": [row("role", "intern", "file")], "unread": True},
        {"excerpts": [row("account", "secret")]},
        {"excerpts": [row("role", "intern")] * 301},
        {"excerpts": []},
        {"excerpts": [row("deadline", "yesterday"), row("deadline", "tomorrow")]},
    ],
)
def test_safe_failure_and_partial_recovery(client, bad, caplog):
    payload = request(row("role", "Developer"))
    response = client.post("/api/v1/briefs", json=payload | bad)
    assert response.status_code == 422
    assert response.json()["traceId"] == response.headers["x-request-id"]
    assert "private@example" not in response.text + caplog.text
    recovery = client.post("/api/v1/briefs", json=payload | {"unread": True}).json()
    assert recovery["unread"] and recovery["claims"][0]["value"] == "Developer"


def test_no_conversion_inference(client):
    payload = request(
        row("stipend", "INR 18,000/month"),
        row("compensation", "6 LPA only on conversion", line=2),
    )
    claims = client.post("/api/v1/briefs", json=payload).json()["claims"]
    assert [c["value"] for c in claims] == [
        "INR 18,000/month",
        "6 LPA only on conversion",
    ]
