"""Local search over approved, round-level interview excerpts."""

import math
import re
from dataclasses import dataclass

from app.campus import CampusIndex, CampusKey, NonBlank, Passage


class InterviewPassage(Passage):
    origin: NonBlank
    round_name: NonBlank


@dataclass(frozen=True)
class InterviewResult:
    experiences: tuple[InterviewPassage, ...]
    reformulated: bool


# Each dimension represents one topic. Unknown terms still use keyword search.
_TOPICS = (
    {"sql", "database", "databases", "dbms"},
    {"algorithms", "algorithm", "dsa"},
    {"behavioral", "behavioural", "leadership", "teamwork"},
    {"architecture", "scalability", "distributed"},
    {"coding", "programming"},
    {"testing", "automation", "selenium"},
)


def _terms(text: str) -> set[str]:
    text = text.casefold()
    terms = set(re.findall(r"\w+[+#]*", text))
    if re.search(r"\bonline[ -]assessment\b", text):
        terms.add("online_assessment")
    if re.search(r"\blow[ -]level[ -]design\b", text):
        terms.add("low_level_design")
    return terms


def _vector(terms: set[str]) -> tuple[float, ...]:
    counts = [len(terms & group) for group in _TOPICS]
    norm = math.hypot(*counts) or 1
    return tuple(n / norm for n in counts)


def _rank(
    query: set[str], passages: list[InterviewPassage]
) -> tuple[InterviewPassage, ...]:
    vector = _vector(query)
    scores = []
    for passage in passages:
        terms = _terms(f"{passage.round_name} {passage.text}")
        keyword = len(query & terms) / len(query)
        cosine = math.sumprod(vector, _vector(terms))
        if keyword or cosine:
            scores.append((keyword + cosine, passage))

    # Keep the strongest excerpt per original round, even across reposts.
    best: dict[tuple[str, str], InterviewPassage] = {}
    for _, passage in sorted(scores, key=lambda pair: -pair[0]):
        best.setdefault((passage.origin, passage.round_name), passage)
        if len(best) == 5:
            break
    return tuple(best.values())


def search_interviews(
    index: CampusIndex, job: CampusKey, query: str
) -> InterviewResult:
    """Never relax job or access filters when reformulating an empty search."""
    passages = [
        p for p in index.lookup(job).passages if isinstance(p, InterviewPassage)
    ]
    terms = _terms(query)
    matches = _rank(terms, passages) if terms else ()
    if matches or not passages:
        return InterviewResult(matches, False)

    # A blank request asks for an overview. For specific misses only expand
    # known abbreviations, avoiding unrelated rounds as a substitute answer.
    expanded = set()
    if not terms:
        expanded = {term for p in passages for term in _terms(p.round_name)}
    if "oa" in terms:
        expanded.add("online_assessment")
    if "lld" in terms:
        expanded.add("low_level_design")
    if not expanded:
        return InterviewResult((), False)
    return InterviewResult(_rank(expanded, passages), True)
