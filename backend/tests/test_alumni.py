"""Synthetic provider contracts. No requests leave the mock transport."""

import asyncio
import json

import httpx2 as http
import pytest
from pydantic import ValidationError

from app.alumni import CHAT, SEARCH, Budget, PublicTerms, draft, research

JOB = PublicTerms(college="North Institute", employer="Example", role="BI")
PROFILE = {
    "url": "https://www.linkedin.com/in/synthetic?tracking=private",
    "description": "BI internship at Example, North Institute",
}
POST = {
    "url": "https://linkedin.com/posts/example-123",
    "description": "North Institute Example Business Intelligence interview",
}


def run(handler, limit=5):
    return asyncio.run(
        research(
            JOB,
            search_key="fake-search",
            model_key="fake-model",
            budget=Budget(1, 1, limit),
            transport=http.MockTransport(handler),
        )
    )


def results(*rows):
    return http.Response(200, json={"web": {"results": list(rows)}})


def revision(role):
    tool = {
        "type": "function",
        "function": {
            "name": "revise_designation",
            "arguments": json.dumps({"role": role}),
        },
    }
    return http.Response(200, json={"choices": [{"message": {"tool_calls": [tool]}}]})


def test_deadline_cancels_stalled_lookup_and_preserves_people(monkeypatch):
    timeout = asyncio.timeout
    monkeypatch.setattr(
        asyncio, "timeout", lambda seconds: timeout(0.05 if seconds == 8 else 1)
    )

    async def handler(req):
        if "/in/" in json.loads(req.content)["q"]:
            return results(PROFILE)
        await asyncio.sleep(2)
        pytest.fail("Expected cancellation")

    report = run(handler)
    assert report["people"].leads
    assert "Unavailable" in report["posts"].status


def test_empty_posts_only_revised_once_with_approved_synonym(caplog):
    calls = []

    def handler(req):
        data = json.loads(req.content)
        calls.append(str(req.url))
        if str(req.url) == CHAT:
            assert "North Institute" not in str(data) and "Example" not in str(data)
            assert data["store"] is False and data["max_completion_tokens"] == 64
            assert data["tools"][0]["function"]["name"] == "revise_designation"
            assert "x-subscription-token" not in req.headers
            return revision("Business Intelligence")
        assert str(req.url) == SEARCH and "authorization" not in req.headers
        query = data["q"]
        assert '"North Institute" "Example"' in query
        if "/in/" in query:
            return results(PROFILE, PROFILE)
        return results(POST) if "Business Intelligence" in query else results()

    report = run(handler)
    assert calls == [SEARCH, SEARCH, CHAT, SEARCH]
    (person,) = report["people"].leads
    assert person.url == "https://www.linkedin.com/in/synthetic"
    assert person.employment == "Current employment unverified"
    assert "internship" in person.reasons[-1]
    (post,) = report["posts"].leads
    assert "process unverified" in post.label
    assert "Business Intelligence" in post.reasons[2]
    assert "synthetic" not in caplog.text and "private" not in caplog.text


@pytest.mark.parametrize(
    "limit,expected", [(0, 0), (1, 1), (2, 2), (3, 2), (4, 4), (5, 5), (100, 5)]
)
def test_empty_stops_at_call_and_cost_caps(limit, expected):
    calls = []

    def handler(req):
        calls.append(str(req.url))
        return revision("Business Intelligence") if str(req.url) == CHAT else results()

    report = run(handler, limit)
    assert len(calls) == expected
    assert all(not s.leads and "manual" in s.status for s in report.values())


def test_unapproved_model_output_never_enters_search():
    calls = []

    def handler(req):
        calls.append(str(req.url))
        return revision("Sales") if str(req.url) == CHAT else results()

    assert not run(handler)["people"].leads
    assert calls == [SEARCH, SEARCH, CHAT]


def test_unusable_sources_and_mismatched_role_rejected():
    rows = [
        PROFILE | {"url": url}
        for url in [
            "https://linkedin.com.evil/in/name",
            "https://linkedin.com/login",
            "https://linkedin.com/in/a/other",
            "http://linkedin.com/in/a",
        ]
    ]
    rows += [
        PROFILE | {"description": "North Institute Example biology"},
        POST | {"description": "North Institute Example BI"},
    ]
    report = run(lambda req: results(*rows), 2)
    assert all(not section.leads for section in report.values())


@pytest.mark.parametrize("failure", ["timeout", "rate", "invalid"])
def test_partial_failure_manual_links_and_recovery(failure, caplog):
    def handler(req):
        if "/in/" in json.loads(req.content)["q"]:
            return results(PROFILE)
        if failure == "timeout":
            raise http.ReadTimeout("secret-payload")
        if failure == "rate":
            return http.Response(429, headers={"Retry-After": "60"})
        return http.Response(200, content=b"secret-payload")

    report = run(handler)
    assert report["people"].leads
    assert "Unavailable" in report["posts"].status
    assert "secret-payload" not in caplog.text
    assert "/content/?keywords=North+Institute" in report["posts"].manual_url
    recovered = run(
        lambda req: results(
            PROFILE, POST | {"description": "North Institute BI Example placement"}
        )
    )
    assert all(section.leads for section in recovered.values())


def test_manual_default_and_private_draft():
    report = asyncio.run(research(JOB))
    assert "/people/?keywords=" in report["people"].manual_url
    note = draft(JOB, "I enjoy analytics.")
    assert "I enjoy analytics." in note and "BI" in note
    assert "North Institute" not in note and "you work" not in note
    with pytest.raises(ValueError):
        draft(JOB, " ")
    with pytest.raises(ValidationError):
        PublicTerms(**JOB.model_dump(), resume="private")
    with pytest.raises(ValidationError):
        PublicTerms(college="student@example.org", employer="Example", role="BI")


@pytest.mark.parametrize("decision", ["", "SEARCH"])
def test_preview_requires_consent_and_keeps_draft_local(monkeypatch, capsys, decision):
    from unittest.mock import AsyncMock

    from app import alumni_preview

    for name, value in {
        "BRAVE_SEARCH_API_KEY": "fake",
        "ALUMNI_SEARCH_CENTS": "1",
        "OPENAI_API_KEY": "fake",
        "ALUMNI_REVISION_CENTS": "1",
    }.items():
        monkeypatch.setenv(name, value)
    mock = AsyncMock(return_value={})
    monkeypatch.setattr(alumni_preview, "research", mock)
    answers = iter(
        ["North Institute", "Example", "BI", decision, "My private introduction.", ""]
    )
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))
    asyncio.run(alumni_preview.preview())
    assert mock.await_count == int(bool(decision))
    assert "private introduction" not in str(mock.await_args)
    output = capsys.readouterr().out
    assert "My private introduction." in output and "Nothing has been sent" in output
    assert "/people/" in output and "/content/" in output
