"""One in-memory research session per authorized job. No automatic retries."""

import asyncio
from dataclasses import dataclass
from hashlib import sha256
from time import monotonic
from uuid import uuid4

from app import alumni
from app.brief import Finding
from app.business import BusinessResearch, research_business
from app.campus import CampusEvidence, CampusIndex, CampusKey
from app.interviews import InterviewResult, search_interviews
from app.observability import log_event

type Evidence = CampusEvidence | InterviewResult | BusinessResearch | alumni.Section


@dataclass(frozen=True)
class Branch:
    name: str
    evidence: Evidence | None
    error: str | None = None
    retryable: bool = False


@dataclass(frozen=True)
class Report:
    trace_id: str
    branches: tuple[Branch, ...]

    def verify(self, field: str, value: str | int, citation: str) -> Finding:
        """Check an exact, attributed claim within this job's completed results."""
        unknown = Finding(status="unknown")
        if not citation.strip():
            return unknown
        matches = []
        for branch in self.branches:
            if branch.error:
                continue
            evidence = branch.evidence
            if field == "hires" and isinstance(evidence, CampusEvidence):
                rows = [r for r in evidence.records if r.hires is not None]
                refs = tuple(dict.fromkeys(r.locator for r in rows))
                if len({r.hires for r in rows}) > 1:
                    return Finding(status="conflicting", citations=refs)
                if type(value) is int and value == evidence.hires and citation in refs:
                    return Finding(status="reported", value=value, citations=refs)
            elif isinstance(evidence, BusinessResearch):
                if field == "product":
                    matches.extend(evidence.products)
                elif field == "employee_opinion":
                    for group in evidence.themes:
                        matches.extend(group.excerpts)
            elif field == "interview_experience" and isinstance(
                evidence, InterviewResult
            ):
                matches.extend(evidence.experiences)
        # Public snippets are leads only. Never infer employment or hiring policy.
        if any(p.locator == citation and p.text == value for p in matches):
            return Finding(status="reported", value=value, citations=(citation,))
        return unknown

    @property
    def state(self) -> str:
        if any(b.error == "cancelled" for b in self.branches):
            return "cancelled"
        errors = sum(bool(branch.error) for branch in self.branches)
        if errors == len(self.branches):
            return "failed"
        return "partial" if errors else "complete"

    @property
    def guidance(self) -> str:
        if self.state == "cancelled":
            return "Research stopped. Review completed sections or start a new run."
        if self.state == "complete":
            return "Review the citations. Empty sections have no matching evidence."
        if any(b.retryable for b in self.branches):
            return "Retry failed sections once. Completed sections will be kept."
        return (
            "Check access or use the manual searches. Start a new run after recovery."
        )


class ResearchCache:
    """One per authorized session. Replacing the access snapshot invalidates all entries."""

    def __init__(self):
        self._index = None
        self._entries = {}

    def clear(self):
        self._index = None
        self._entries.clear()

    def get(self, index, key):
        if index is not self._index:
            self.clear()
            self._index = index
        entry = self._entries.get(key)
        if entry and entry[0] > monotonic():
            return entry[1]
        return None

    def put(self, index, key, value):
        if self._index is not index:
            return
        if len(self._entries) >= 32:
            self._entries.pop(next(iter(self._entries)))
        self._entries[key] = (monotonic() + 120, value)


class ResearchRun:
    """Keep this object within one authorized session. Discard on access change."""

    def __init__(
        self,
        index: CampusIndex,
        job: CampusKey,
        query: str,
        *,
        approved_terms: alumni.PublicTerms | None = None,
        cache: ResearchCache | None = None,
    ):
        if approved_terms and (
            approved_terms.college,
            approved_terms.employer,
            approved_terms.role,
        ) != (job.campus, job.employer, job.role):
            raise ValueError("Public terms must match the selected job")
        self._terms = approved_terms
        self._cache = cache
        self._index = index
        self._job = job
        self._query_digest = sha256(query.encode()).digest()
        self._local = {
            "campus": (index.lookup, job),
            "interviews": (search_interviews, index, job, query),
            "business": (research_business, index, job),
        }
        self._names = tuple(self._local) + (
            ("people", "posts") if approved_terms else ()
        )
        self._results: dict[str, Branch] = {}
        self._trace = uuid4().hex
        self._running = False
        self._attempt = 0

    @property
    def report(self) -> Report | None:
        """Expose a finished snapshot even when the caller cancelled the task."""
        if self._running or not self._attempt:
            return None
        return Report(self._trace, tuple(self._results[name] for name in self._names))

    def _record(self, name, evidence=None, error=None):
        retryable = self._attempt == 1 and error in {
            "timeout",
            "invalid_revision",
            "search_failed",
            "branch_failed",
        }
        self._results[name] = Branch(name, evidence, error, retryable)
        log_event(
            "research_branch",
            trace_id=self._trace,
            branch=name,
            attempt=self._attempt,
            outcome=error or "complete",
        )

    async def _read(self, name):
        fn, *args = self._local[name]
        key = (self._job, name, self._query_digest if name == "interviews" else None)
        start = monotonic()
        hit = False
        try:
            result = self._cache.get(self._index, key) if self._cache else None
            hit = result is not None
            if not hit:
                async with asyncio.timeout(3):
                    result = await asyncio.to_thread(fn, *args)
                if self._cache:
                    self._cache.put(self._index, key, result)
        except TimeoutError:
            self._record(name, error="timeout")
        except Exception:
            self._record(name, error="branch_failed")
        else:
            self._record(name, result)
        finally:
            log_event(
                "local_research",
                trace_id=self._trace,
                stage=name,
                cache_hit=hit,
                latency_ms=round((monotonic() - start) * 1000, 3),
                cost_usd=0,
                retry=self._attempt - 1,
            )

    async def _public(self, kinds, search_key, model_key, budget, transport):
        def save(name, section):
            self._record(name, section, section.error)

        try:
            sections = await alumni.research(
                self._terms,
                search_key=search_key,
                model_key=model_key,
                budget=budget,
                transport=transport,
                kinds=kinds,
                on_section=save,
                trace_id=self._trace,
                attempt=self._attempt,
            )
            for name in kinds:
                if name not in self._results:
                    save(name, sections[name])
        except Exception:
            self._missing(kinds, "search_failed")

    def _missing(self, names, code):
        for name in names:
            if name in self._results:
                continue
            fallback = None
            if name in ("people", "posts"):
                fallback = alumni.Section(
                    self._terms.link(name),
                    "Unavailable · open manual search",
                    error=code,
                )
            self._record(name, fallback, code)

    async def run(
        self,
        *,
        retry=False,
        deadline=9.0,
        search_key="",
        model_key="",
        budget: alumni.Budget | None = None,
        transport=None,
    ) -> Report:
        """A retry is explicit and requires fresh approval for any public spend."""
        if self._running or not 0 < deadline <= 9:
            raise ValueError("Run already active or invalid deadline")
        if retry:
            if self._attempt != 1:
                raise ValueError("No retry available")
            pending = [name for name in self._names if self._results[name].retryable]
            if not pending:
                raise ValueError("No retry available")
        elif self._attempt:
            raise ValueError("Use retry for failed sections only")
        else:
            pending = self._names
        public = tuple(name for name in pending if name not in self._local)
        if public and retry and (not budget or not search_key):
            raise ValueError("Approve public search again before retrying")
        if retry and any(self._results[k].error == "invalid_revision" for k in public):
            if (
                not model_key
                or budget.limit < budget.revision + 2 * len(public) * budget.search
            ):
                raise ValueError("Approve the model and enough budget for revision")
        self._running = True
        self._attempt += 1
        for name in pending:
            self._results.pop(name, None)
        try:
            async with asyncio.timeout(deadline):
                async with asyncio.TaskGroup() as group:
                    for name in pending:
                        if name in self._local:
                            group.create_task(self._read(name))
                    if public:
                        group.create_task(
                            self._public(
                                public, search_key, model_key, budget, transport
                            )
                        )
        except TimeoutError:
            self._missing(pending, "timeout")
        except asyncio.CancelledError:
            self._missing(pending, "cancelled")
            raise
        finally:
            self._running = False
        return Report(self._trace, tuple(self._results[name] for name in self._names))
