"""Offline synthetic benchmark. No held-out prompts, private inputs or network."""

import asyncio
import json
import logging
from math import ceil
from statistics import median
from time import perf_counter

from app.business import OfficialProduct
from app.campus import CampusIndex, CampusKey, DriveRecord
from app.interviews import InterviewPassage
from app.research import ResearchCache, ResearchRun


async def benchmark(repeats=30):
    job = CampusKey(
        scope="fixture",
        campus="Test",
        year=2026,
        employer="Fictional",
        role="Analyst",
        posting="one",
    )
    sources = [
        OfficialProduct(key=job, locator="catalog", text="Synthetic product"),
        DriveRecord(key=job, locator="row", hires=3),
    ]
    sources.extend(
        InterviewPassage(
            key=job,
            origin=f"guide-{i}",
            locator=f"round-{i}",
            round_name="Technical",
            text="Rust" if i % 2 else "Lua",
        )
        for i in range(100)
    )
    index = CampusIndex(allowed=frozenset({job}), sources=sources)
    denied = CampusIndex(allowed=frozenset(), sources=sources)
    timings = {k: [] for k in ("cold", "warm", "revised_query", "different_access")}
    for _ in range(repeats):
        cache = ResearchCache()
        for case, query, source in (
            ("cold", "Rust", index),
            ("warm", "Rust", index),
            ("revised_query", "Lua", index),
            ("different_access", "Rust", denied),
        ):
            start = perf_counter()
            report = await ResearchRun(source, job, query, cache=cache).run()
            timings[case].append((perf_counter() - start) * 1000)
            campus, interviews, business = (b.evidence for b in report.branches)
            if report.state != "complete":
                raise RuntimeError("Incomplete synthetic run")
            if source is denied:
                if (
                    campus.passages
                    or campus.records
                    or interviews.experiences
                    or business.products
                ):
                    raise RuntimeError("Access isolation check failed")
            elif (
                campus.hires != 3
                or len(business.products) != 1
                or len(interviews.experiences) != 5
                or any(p.text != query for p in interviews.experiences)
            ):
                raise RuntimeError("Synthetic quality check failed")
    return {
        "sample": "synthetic",
        "runs_per_case": repeats,
        "external_calls": 0,
        "checks": "exact hires, product count, five relevant interviews, empty denied result",
        "elapsed_ms": {
            key: {
                "median": round(median(t), 4),
                "p95": round(sorted(t)[ceil(0.95 * len(t)) - 1], 4),
            }
            for key, t in timings.items()
        },
    }


if __name__ == "__main__":
    logging.getLogger("copilot").setLevel(logging.WARNING)
    print(json.dumps(asyncio.run(benchmark()), indent=2))
