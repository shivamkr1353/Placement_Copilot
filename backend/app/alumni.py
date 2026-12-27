"""Request-local alumni leads. Only public, student-approved terms enter search."""

import asyncio
import json
import re
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass
from html import unescape
from time import perf_counter
from typing import Annotated
from urllib.parse import urlencode, urlsplit
from uuid import uuid4

import httpx2 as http
from pydantic import BaseModel, ConfigDict, Field

from app.observability import log_event

ALIASES = (
    ("BI", "Business Intelligence"),
    ("SDE", "Software Development Engineer", "Software Engineer"),
    ("QA", "Quality Assurance", "Test Engineer"),
    ("ML Engineer", "Machine Learning Engineer"),
)
TOPICS = ("interview", "internship", "placement")
SEARCH = "https://api.search.brave.com/res/v1/web/search"
CHAT = "https://api.openai.com/v1/chat/completions"


PublicTerm = Annotated[str, Field(pattern=r"^[\p{L}\p{N}][\p{L}\p{N} .&+#'()-]*$")]


class PublicTerms(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        str_strip_whitespace=True,
        hide_input_in_errors=True,
        str_min_length=1,
        str_max_length=64,
    )

    college: PublicTerm
    employer: PublicTerm
    role: PublicTerm

    def link(self, kind: str) -> str:
        keywords = f"{self.college} {self.employer} {self.role}"
        if kind == "posts":
            keywords += " (interview OR internship OR placement)"
        path = "people" if kind == "people" else "content"
        return f"https://www.linkedin.com/search/results/{path}/?" + urlencode(
            {"keywords": keywords}
        )


@dataclass(frozen=True)
class Lead:
    url: str
    reasons: tuple[str, ...]
    label: str
    employment: str = "Current employment unverified"


@dataclass(frozen=True)
class Section:
    manual_url: str
    status: str
    leads: tuple[Lead, ...] = ()
    error: str | None = None


def _matches(rows: list, terms: PublicTerms, role: str, kind: str) -> tuple[Lead, ...]:
    found = {}
    people = kind == "people"
    path = r"/in/[\w-]+/?" if people else r"/posts/[\w-]+/?"
    for row in rows[:10]:
        if not isinstance(row, dict) or not isinstance(row.get("url"), str):
            continue
        try:
            url = urlsplit(row["url"])
        except ValueError:
            continue
        if url.scheme != "https" or url.netloc not in {
            "linkedin.com",
            "www.linkedin.com",
        }:
            continue
        if not re.fullmatch(path, url.path):
            continue
        raw = " ".join(
            v for v in (row.get("title"), row.get("description")) if isinstance(v, str)
        )
        text = unescape(re.sub("<[^>]*>", " ", raw)).casefold()
        text = " ".join(text.split())

        def mentions(term):
            return re.search(r"(?<!\w)" + re.escape(term.casefold()) + r"(?!\w)", text)

        if not all(mentions(t) for t in (terms.college, terms.employer, role)):
            continue
        topics = [t for t in TOPICS if mentions(t) or mentions(t + "s")]
        if not people and not topics:
            continue
        reasons = (
            f"College mentioned: {terms.college}",
            f"Employer mentioned: {terms.employer}",
            f"Designation mentioned: {role}",
            "Experience terms: " + (", ".join(topics) or "unknown"),
        )
        link = "https://www.linkedin.com" + url.path.rstrip("/")
        label = (
            "Possible alumni profile"
            if people
            else "Author-reported experience lead · process unverified"
        )
        found[link] = Lead(link, reasons, label)
    return tuple(
        sorted(found.values(), key=lambda lead: lead.reasons[-1].endswith("unknown"))[
            :5
        ]
    )


@contextmanager
def provider_trace(trace_id, provider, attempt, ceiling):
    """Allowlist numbers from provider usage. A configured ceiling isn't a bill."""
    started = perf_counter()
    usage = {}
    outcome = "cancelled"
    try:
        yield usage
        outcome = "complete"
    except Exception as exc:
        outcome = (
            "timeout"
            if isinstance(exc, (TimeoutError, http.TimeoutException))
            else "failed"
        )
        raise
    finally:

        def count(name):
            value = usage.get(name)
            return value if type(value) is int and value >= 0 else None

        log_event(
            "provider_call",
            trace_id=trace_id,
            provider=provider,
            model="gpt-4.1-mini" if provider == "openai" else None,
            prompt_version="designation-v1" if provider == "openai" else None,
            retry=attempt - 1,
            latency_ms=round((perf_counter() - started) * 1000, 2),
            input_tokens=count("prompt_tokens"),
            output_tokens=count("completion_tokens"),
            cost_usd=None,
            pricing="unpriced",
            budget_ceiling_cents=ceiling,
            outcome=outcome,
        )


async def _revision(client, key, role, trace_id, attempt, ceiling):
    choices = [
        name
        for group in ALIASES
        if role.casefold() in {r.casefold() for r in group}
        for name in group
        if name.casefold() != role.casefold()
    ]
    if not choices or not key:
        return None
    function = {
        "name": "revise_designation",
        "strict": True,
        "parameters": {
            "type": "object",
            "properties": {"role": {"type": "string", "enum": choices}},
            "required": ["role"],
            "additionalProperties": False,
        },
    }
    with provider_trace(trace_id, "openai", attempt, ceiling) as usage:
        async with asyncio.timeout(2):
            return await _choose_role(client, key, role, function, usage, choices)


async def _choose_role(client, key, role, function, usage, choices):
    response = await client.post(
        CHAT,
        headers={"Authorization": f"Bearer {key}"},
        json={
            "model": "gpt-4.1-mini",
            "store": False,
            "max_completion_tokens": 64,
            "messages": [
                {
                    "role": "user",
                    "content": f"No matches for {role}. Choose the closest equivalent title.",
                }
            ],
            "tools": [{"type": "function", "function": function}],
            "tool_choice": {"type": "function", "function": {"name": function["name"]}},
            "parallel_tool_calls": False,
        },
    )
    response.raise_for_status()
    data = response.json()
    if isinstance(data.get("usage"), dict):
        usage.update(data["usage"])
    (call,) = data["choices"][0]["message"]["tool_calls"]
    if call["type"] != "function":
        raise ValueError("Unsupported tool")
    tool = call["function"]
    args = json.loads(tool["arguments"])
    if (
        tool["name"] != function["name"]
        or set(args) != {"role"}
        or args["role"] not in choices
    ):
        raise ValueError("Unsupported revision")
    return args["role"]


async def _search(client, key, terms, role, kind):
    site = "in" if kind == "people" else "posts"
    query = f'site:linkedin.com/{site}/ "{terms.college}" "{terms.employer}" "{role}"'
    if kind == "posts":
        query += " (interview OR internship OR placement)"
    response = await client.post(
        SEARCH,
        headers={"X-Subscription-Token": key},
        json={"q": query, "count": 10, "text_decorations": False},
    )
    response.raise_for_status()
    rows = response.json().get("web", {}).get("results", [])
    if not isinstance(rows, list):
        raise ValueError("Invalid results")
    return _matches(rows, terms, role, kind)


@dataclass(frozen=True)
class Budget:
    """Operator-supplied upper bounds in cents per request, including tokens."""

    search: int
    revision: int
    limit: int = 5


async def research(
    terms: PublicTerms,
    *,
    search_key="",
    model_key="",
    budget: Budget | None = None,
    transport=None,
    kinds: tuple[str, ...] = ("people", "posts"),
    on_section: Callable[[str, Section], None] | None = None,
    trace_id: str | None = None,
    attempt: int = 1,
) -> dict[str, Section]:
    if not set(kinds) <= {"people", "posts"}:
        raise ValueError("Unknown search section")
    trace_id = trace_id or uuid4().hex
    sections = {
        k: Section(
            terms.link(k), "Unavailable · open manual search", error="unavailable"
        )
        for k in kinds
    }

    def publish(kind, section):
        sections[kind] = section
        if on_section:
            on_section(kind, section)

    def fail(kind, code):
        publish(
            kind,
            Section(terms.link(kind), "Unavailable · open manual search", error=code),
        )

    if (
        not search_key
        or not budget
        or min(budget.search, budget.revision, budget.limit) <= 0
    ):
        return sections
    remaining = budget.limit
    empty = []
    async with http.AsyncClient(
        transport=transport, timeout=2, trust_env=False, follow_redirects=False
    ) as client:

        async def lookup(kind, role):
            nonlocal remaining
            if remaining < budget.search:
                fail(kind, "budget")
                return
            remaining -= budget.search
            try:
                with provider_trace(trace_id, "brave", attempt, budget.search):
                    async with asyncio.timeout(2):
                        leads = await _search(client, search_key, terms, role, kind)
            except Exception as exc:
                if isinstance(exc, http.HTTPStatusError):
                    code = "provider_rejected"
                elif isinstance(exc, (TimeoutError, http.TimeoutException)):
                    code = "timeout"
                else:
                    code = "search_failed"
                fail(kind, code)
                log_event(
                    "alumni_search", trace_id=trace_id, section=kind, outcome=code
                )
                return
            status = (
                "Public search leads"
                if leads
                else "No usable evidence · open manual search"
            )
            # An empty first pass is provisional until revision finishes.
            if leads or role != terms.role:
                publish(kind, Section(terms.link(kind), status, leads))
            else:
                sections[kind] = Section(terms.link(kind), status)
            log_event(
                "alumni_search",
                trace_id=trace_id,
                section=kind,
                query="original" if role == terms.role else "synonym",
                outcome="matched" if leads else "empty",
            )
            if not leads and role == terms.role:
                empty.append(kind)

        try:
            async with asyncio.timeout(8):
                for kind in sections:
                    await lookup(kind, terms.role)
                if empty and remaining >= budget.revision + budget.search:
                    remaining -= budget.revision
                    try:
                        revised = await _revision(
                            client,
                            model_key,
                            terms.role,
                            trace_id,
                            attempt,
                            budget.revision,
                        )
                    except Exception as exc:
                        code = "invalid_revision"
                        if isinstance(exc, http.HTTPStatusError):
                            code = "provider_rejected"
                        elif isinstance(exc, (TimeoutError, http.TimeoutException)):
                            code = "timeout"
                        elif isinstance(exc, http.RequestError):
                            code = "search_failed"
                        for kind in empty:
                            fail(kind, code)
                        log_event("alumni_revision", trace_id=trace_id, outcome=code)
                        return sections
                    if revised:
                        log_event(
                            "alumni_revision",
                            trace_id=trace_id,
                            outcome="approved_synonym",
                        )
                        for kind in empty:
                            await lookup(kind, revised)
        except TimeoutError:
            for kind, section in sections.items():
                if not section.leads and section.error in (None, "unavailable"):
                    fail(kind, "timeout")
            log_event("alumni_fallback", trace_id=trace_id, outcome="timeout")
    return sections


def draft(terms: PublicTerms, approved_context: str) -> str:
    context = " ".join(approved_context.split())
    if not context.isprintable() or not 1 <= len(context) <= 80:
        raise ValueError("Approve a short introduction of 1 to 80 characters.")
    return f"Hi! {context} I'm exploring {terms.role} roles at {terms.employer}. Would you be open to connecting and sharing a preparation tip?"
