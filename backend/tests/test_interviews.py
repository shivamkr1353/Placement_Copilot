"""Synthetic round excerpts only."""

from unittest.mock import patch

import pytest

from app import interviews
from app.campus import CampusIndex, CampusKey, Passage
from app.interviews import InterviewPassage, search_interviews

JOB = CampusKey(
    scope="group",
    campus="north",
    year=2025,
    employer="Example",
    role="QA",
    posting="p1",
)
OTHER = JOB.model_copy(update={"role": "Sales"})


def excerpt(text, *, key=JOB, origin="guide", locator="page 1", round_name="Technical"):
    return InterviewPassage(
        key=key, text=text, origin=origin, locator=locator, round_name=round_name
    )


def index(*sources, allowed=(JOB, OTHER)):
    return CampusIndex(allowed=frozenset(allowed), sources=sources)


def test_combined_ranking_preserves_citations_and_groups_reposts_by_round():
    related = excerpt("SQL joins", origin="notes")
    exact = excerpt("Database indexing", locator="page 3")
    repost = excerpt("Database indexing", locator="copy")
    second = excerpt("Database", round_name="Final")
    result = search_interviews(index(related, exact, repost, second), JOB, "database")
    assert result.experiences == (exact, second, related)
    assert not result.reformulated


def test_keyword_outside_vocabulary_and_limit():
    rows = [excerpt("Kotlin", origin=str(i)) for i in range(8)]
    assert search_interviews(index(*rows), JOB, "kotlin").experiences == tuple(rows[:5])


@pytest.mark.parametrize("query", ["database", "OA"])
def test_no_role_or_source_leak_even_on_retry(query):
    text = "Database interview online assessment"
    sources = index(
        excerpt(text, key=OTHER),
        Passage(key=JOB, text=text, locator="notice"),
        excerpt("Unrelated", round_name="Screen"),
    )
    assert not search_interviews(sources, JOB, query).experiences


def test_overview_uses_only_authorized_round_names():
    screen = excerpt("Portfolio review", round_name="Screen")
    other = excerpt("Portfolio review", key=OTHER, round_name="Screen")
    result = search_interviews(index(screen, other), JOB, "")
    assert result.reformulated
    assert result.experiences == (screen,)


def test_revoked_access_and_new_authorized_request():
    row = excerpt("SQL")
    assert not search_interviews(index(row, allowed=()), JOB, "SQL").experiences
    assert search_interviews(index(row), JOB, "SQL").experiences == (row,)


@pytest.mark.parametrize("query", [" ", "oa"])
def test_reformulation_recovers(query):
    row = excerpt("Online assessment")
    result = search_interviews(index(row), JOB, query)
    assert result.reformulated
    assert result.experiences == (row,)


def test_failed_expansion_stops_and_allows_new_query():
    sources = index(excerpt("High level design"))
    with patch.object(interviews, "_rank", wraps=interviews._rank) as rank:
        result = search_interviews(sources, JOB, "LLD")
        assert rank.call_count == 2
    assert result.reformulated and not result.experiences
    assert search_interviews(sources, JOB, "design").experiences
