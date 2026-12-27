"""R5 acceptance checks with synthetic jobs and simulated network responses."""

import asyncio
import json
from threading import Barrier

import httpx2 as http
import pytest

from app.alumni import CHAT, SEARCH, Budget, PublicTerms
from app.business import OfficialProduct
from app.campus import CampusIndex, CampusKey
from app.interviews import InterviewPassage
from app.research import ResearchRun

JOB = CampusKey(
    scope="private-group",
    campus="North",
    employer="Example",
    role="BI",
    posting="p1",
    year=2025,
)
TERMS = PublicTerms(college="North", employer="Example", role="BI")


def session(public=True):
    sources = [
        InterviewPassage(
            key=JOB, locator="note", text="SQL", origin="guide", round_name="Technical"
        ),
        OfficialProduct(key=JOB, locator="catalog", text="Example product"),
    ]
    index = CampusIndex(allowed=frozenset({JOB}), sources=sources)
    return ResearchRun(index, JOB, "database", approved_terms=TERMS if public else None)


def execute(run, handler, **kwargs):
    return asyncio.run(
        run.run(
            search_key="fake-search",
            model_key="fake-model",
            budget=Budget(1, 1),
            transport=http.MockTransport(handler),
            **kwargs,
        )
    )


def search(path, role="BI"):
    rows = (
        [
            {
                "url": f"https://linkedin.com/{path}/synthetic",
                "description": f"North Example {role} interview",
            }
        ]
        if path
        else []
    )
    return http.Response(200, json={"web": {"results": rows}})


def model(role):
    call = {
        "type": "function",
        "function": {
            "name": "revise_designation",
            "arguments": json.dumps({"role": role}),
        },
    }
    return http.Response(200, json={"choices": [{"message": {"tool_calls": [call]}}]})


def test_parallel_local_readers_and_no_implicit_public_search(monkeypatch):
    gate = Barrier(3, timeout=2)
    original = CampusIndex.lookup

    def gated(index, job):
        gate.wait()
        return original(index, job)

    monkeypatch.setattr(CampusIndex, "lookup", gated)
    report = execute(session(False), lambda req: pytest.fail("Unapproved network"))
    assert report.state == "complete" and len(report.branches) == 3
    assert report.branches[1].evidence.experiences[0].text == "SQL"
    assert report.branches[2].evidence.products[0].locator == "catalog"


def test_invalid_revision_retry_only_posts_and_safe_trace(caplog):
    run = session()
    calls = []

    def handler(req):
        if str(req.url) == CHAT:
            calls.append("model")
            return model(
                "Sales" if calls.count("model") == 1 else "Business Intelligence"
            )
        assert str(req.url) == SEARCH
        query = json.loads(req.content)["q"]
        if "/in/" in query:
            calls.append("people")
            return search("in")
        if "Business Intelligence" in query:
            calls.append("revised")
            return search("posts", "Business Intelligence")
        calls.append("posts")
        return search(None)

    partial = execute(run, handler)
    assert partial.state == "partial"
    assert partial.branches[-1].error == "invalid_revision"
    assert partial.branches[-1].retryable and "Retry" in partial.guidance
    assert partial.branches[-2].evidence.leads
    with pytest.raises(ValueError):
        asyncio.run(run.run(retry=True))
    with pytest.raises(ValueError, match="model"):
        asyncio.run(run.run(retry=True, search_key="fake", budget=Budget(1, 1)))
    assert run.report == partial
    done = execute(run, handler, retry=True)
    assert done.state == "complete" and done.trace_id == partial.trace_id
    assert all(
        a is b for a, b in zip(done.branches[:-1], partial.branches[:-1], strict=True)
    )
    assert calls == ["people", "posts", "model", "posts", "model", "revised"]
    events = [json.loads(r.message) for r in caplog.records if r.name == "copilot"]
    trace = [e for e in events if e.get("trace_id") == done.trace_id]
    assert [e["outcome"] for e in trace if e["event"] == "alumni_revision"] == [
        "invalid_revision",
        "approved_synonym",
    ]
    assert any(e.get("query") == "synonym" and e["outcome"] == "matched" for e in trace)
    for private in (
        "North",
        "synthetic",
        "Example",
        "fake-model",
        "Business Intelligence",
        "private-group",
    ):
        assert private not in caplog.text
    with pytest.raises(ValueError):
        execute(run, handler, retry=True)


def test_overall_deadline_preserves_profile_and_retry_skips_it():
    run = session()
    calls = []

    async def handler(req):
        if "/in/" in json.loads(req.content)["q"]:
            calls.append("people")
            return search("in")
        calls.append("posts")
        if calls.count("posts") == 1:
            await asyncio.sleep(5)
        return search("posts")

    partial = execute(run, handler, deadline=0.15)
    assert partial.state == "partial"
    assert partial.branches[-1].error == "timeout"
    assert partial.branches[-1].evidence.manual_url
    assert partial.branches[-2].evidence.leads
    assert execute(run, handler, retry=True).state == "complete"
    assert calls == ["people", "posts", "posts"]


def test_total_failure_is_bounded_and_redacted(monkeypatch, caplog):
    def fail(*args):
        raise RuntimeError("private evidence")

    monkeypatch.setattr(CampusIndex, "lookup", fail)
    run = session(False)
    first = asyncio.run(run.run())
    assert first.state == "failed" and all(b.retryable for b in first.branches)
    second = asyncio.run(run.run(retry=True))
    assert second.state == "failed" and not any(b.retryable for b in second.branches)
    assert "new run" in second.guidance
    assert "private evidence" not in caplog.text
    with pytest.raises(ValueError):
        asyncio.run(run.run(retry=True))


def test_wrong_job_and_rate_limit_do_not_trigger_retries():
    with pytest.raises(ValueError):
        ResearchRun(
            CampusIndex(allowed=frozenset(), sources=[]),
            JOB,
            "",
            approved_terms=TERMS.model_copy(update={"role": "Sales"}),
        )
    run = session()
    report = execute(run, lambda req: http.Response(429, headers={"Retry-After": "60"}))
    assert report.state == "partial"
    assert not any(b.retryable for b in report.branches)
    assert all(b.error == "provider_rejected" for b in report.branches[-2:])


def test_cancellation_keeps_finished_results_and_blocks_overlapping_runs():
    async def scenario():
        run = session()
        started = asyncio.Event()

        async def handler(req):
            if "/in/" in json.loads(req.content)["q"]:
                return search("in")
            started.set()
            await asyncio.sleep(10)

        task = asyncio.create_task(
            run.run(
                search_key="fake",
                budget=Budget(1, 1),
                transport=http.MockTransport(handler),
            )
        )
        await asyncio.wait_for(started.wait(), timeout=1)
        with pytest.raises(ValueError, match="active"):
            await run.run()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert run.report.state == "cancelled"
        assert run.report.branches[-2].evidence.leads
        assert run.report.branches[-1].error == "cancelled"

    asyncio.run(scenario())


def test_private_cache_invalidation_and_branch_refresh(monkeypatch, caplog):
    from app import research
    from app.research import ResearchCache

    now = [10]
    monkeypatch.setattr(research, "monotonic", lambda: now[0])
    cache = ResearchCache()
    row = InterviewPassage(
        key=JOB, locator="demo", origin="manual", round_name="Lab", text="database"
    )
    index = CampusIndex(allowed=frozenset({JOB}), sources=[row])

    def read(query, source=index):
        result = asyncio.run(ResearchRun(source, JOB, query, cache=cache).run())
        events = [json.loads(r.message) for r in caplog.records if r.name == "copilot"]
        hits = {
            e["stage"]
            for e in events
            if e.get("trace_id") == result.trace_id and e.get("cache_hit")
        }
        return result.branches, hits

    cold, hits = read("database")
    assert not hits and cold[1].evidence.experiences == (row,)
    warm, hits = read("database")
    assert warm == cold and len(hits) == 3
    revised, hits = read("unrelated")
    assert hits == {"campus", "business"} and not revised[1].evidence.experiences
    now[0] += 121
    assert not read("database")[1]
    denied, hits = read("database", CampusIndex(allowed=frozenset(), sources=[row]))
    assert not hits and not denied[1].evidence.experiences
    assert "database" not in caplog.text


def test_provider_telemetry_only_numeric_counts(caplog):
    def handler(req):
        if str(req.url) == CHAT:
            data = model("Business Intelligence").json()
            data["usage"] = {
                "prompt_tokens": 42,
                "completion_tokens": 5,
                "private": "never-log",
            }
            return http.Response(200, json=data)
        return search(None)

    report = execute(session(), handler)
    calls = [json.loads(r.message) for r in caplog.records if r.name == "copilot"]
    events = [e for e in calls if e["event"] == "provider_call"]
    assert len(events) == 5 and all(e["trace_id"] == report.trace_id for e in events)
    event = next(e for e in events if e["provider"] == "openai")
    assert event["input_tokens"] == 42 and event["output_tokens"] == 5
    assert event["pricing"] == "unpriced" and event["cost_usd"] is None
    assert event["latency_ms"] >= 0 and "never-log" not in caplog.text
