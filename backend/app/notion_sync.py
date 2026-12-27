"""A private, server-held Notion plan. Only the executor may send mutations."""

import hashlib
import json
import re
import sqlite3
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from .brief import BriefRequest, build_brief, checked
from .notion_api import Notion, Stop, plain, require, rich
from .observability import log_event

APPLICATION = {
    "company": "title",
    "role": "rich_text",
    "cycle": "rich_text",
    "deadline": "rich_text",
    "stipend": "rich_text",
    "compensation": "rich_text",
    "source": "rich_text",
    "revision": "rich_text",
    "research": "url",
    "key": "rich_text",
}
COMPANY = {"company": "title", "key": "rich_text"}
LINK = "[link to the new company page]"
LABELS = {
    "description": "Role details",
    "required_skills": "Preparation topics",
    "eligibility": "Eligibility",
    "hiring_process": "Reported selection process",
    "location": "Location",
    "duration": "Duration",
    "job_type": "Job type",
}


class Destination(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: UUID
    mapping: dict[str, str] = Field(max_length=12)


class Experience(BaseModel):
    model_config = ConfigDict(extra="forbid")
    campus: str = Field(min_length=1, max_length=100)
    date_reported: date
    topic: str = Field(min_length=1, max_length=80)
    url: str = Field(
        max_length=400, pattern=r"^https://[a-zA-Z0-9.-]+/[a-zA-Z0-9_./%-]+$"
    )


class Proposal(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    application: Destination
    company: Destination
    cycle: str = Field(pattern=r"^[0-9]{4}(?:-[0-9]{2,4})?$")
    posting: str = Field(pattern="^[a-f0-9]{64}$")
    brief: BriefRequest
    alumni: list[str] = Field(default_factory=list, max_length=3)
    experience: Experience | None = None


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def mapped(schema, destination, types):
    props = {p["id"]: p for p in schema["properties"]}
    mapping = destination.mapping
    require(
        set(mapping) == set(types) and len(set(mapping.values())) == len(types),
        "mapping",
        422,
    )
    for field, kind in types.items():
        p = props.get(mapping[field])
        require(
            p
            and p["type"] == kind
            and p["name"].strip().casefold()
            not in {
                "notes",
                "status",
                "personal notes",
                "student notes",
                "application status",
            },
            "mapping",
            422,
        )
    return {k: props[v]["name"] for k, v in mapping.items()}


def raw_value(prop, kind):
    require(prop["type"] == kind, "mapping", 422)
    if kind == "url":
        return prop[kind] or ""
    parts = prop[kind]
    # Never flatten a manually formatted or linked property into generated text.
    for p in parts:
        require(
            p.get("type") == "text"
            and not p.get("href")
            and not any(v for k, v in p.get("annotations", {}).items() if k != "color")
            and p.get("annotations", {}).get("color", "default") == "default",
            "edited",
        )
    return plain(parts)


def properties(mapping, types, changes):
    return {
        mapping[field]: {types[field]: value if types[field] == "url" else rich(value)}
        for field, value in changes.items()
    }


class Journal:
    """No bearer credentials or submitted values. Persist intent before dispatch."""

    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS receipts (key TEXT PRIMARY KEY, remote TEXT, fingerprint TEXT, pending INTEGER, operation TEXT)"
            )

    def read(self, key):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute(
                "SELECT remote,fingerprint,pending FROM receipts WHERE key=?", (key,)
            ).fetchone()

    def mark(self, operation, items, pending):
        with closing(sqlite3.connect(self.path)) as db, db:
            for key, remote, value in items:
                db.execute(
                    "INSERT OR REPLACE INTO receipts VALUES(?,?,?,?,?)",
                    (key, remote, digest(value), pending, operation),
                )

    def inspect(self, op, key, remote, value):
        row = self.read(key)
        if not row:
            require(not remote or not value, "ambiguous")
            return
        old_id, expected, pending = row
        require(
            remote and (not old_id or remote == old_id) and digest(value) == expected,
            "uncertain" if pending else "edited",
        )
        if pending:
            self.mark(op, [(key, remote, value)], False)
            log_event("notion_recovery", operation=op, outcome="verified")

    @contextmanager
    def sending(self, operation, items):
        previous = {key: self.read(key) for key, _, _ in items}
        self.mark(operation, items, True)
        try:
            yield
        except Stop as exc:
            # A definite refusal leaves the previous receipts valid. Timeouts
            # and other uncertain outcomes keep the intent for reconciliation.
            if exc.code == "uncertain":
                return
            if exc.code in {"provider_rejected", "reconnect", "throttled", "limit"}:
                with closing(sqlite3.connect(self.path)) as db, db:
                    for key, row in previous.items():
                        if row:
                            db.execute(
                                "UPDATE receipts SET remote=?, fingerprint=?, pending=? WHERE key=?",
                                (*row, key),
                            )
                        else:
                            db.execute("DELETE FROM receipts WHERE key=?", (key,))
            raise


@dataclass
class Page:
    dest: Destination
    types: dict
    key: str
    remote: str
    old: dict
    changes: dict

    def receipt(self, field):
        return digest([self.key, self.dest.mapping[field]])

    def diff(self):
        return {
            field: {"before": self.old.get(field), "after": value}
            for field, value in self.changes.items()
        }


async def load_page(api, journal, dest, types, key, values):
    row = await api.find(dest.source, dest.mapping["key"], key)
    remote = row["id"] if row else ""
    props = {p["id"]: p for p in row["properties"].values()} if row else {}
    page = Page(dest, types, key, remote, {}, {})
    # The stable key has a separate binding to catch mapping changes.
    journal.inspect(
        api.operation, key, remote, [str(dest.source), dest.mapping] if remote else None
    )
    for field, value in {"key": key, **values}.items():
        old = raw_value(props[dest.mapping[field]], types[field]) if row else ""
        journal.inspect(api.operation, page.receipt(field), remote, old)
        if old != value:
            page.old[field] = old
            page.changes[field] = value
    return page


def section_text(proposal, brief, drive, values):
    sections = {"heading": ("heading_2", f"{values['role']} · {proposal.cycle}")}
    for field, label in LABELS.items():
        if field in values:
            refs = ", ".join(brief.verification[field].citations)
            sections[field] = (
                "bulleted_list_item",
                f"{label} — {values[field]} [{refs}]",
            )
    if exp := proposal.experience:
        topics = {
            t.strip().rstrip(".").casefold()
            for t in re.split(r"[,;\n•|]", values.get("required_skills", ""))
        }
        require(
            exp.topic.casefold() in topics
            and "." in (urlsplit(exp.url).hostname or "")
            and exp.date_reported <= date.today(),
            "invalid_experience",
            422,
        )
        try:
            campus = checked("location", exp.campus)
        except ValueError:
            raise Stop("invalid_experience", 422) from None
        sections["experience"] = (
            "bulleted_list_item",
            f"Student-selected public experience · {campus} · {exp.date_reported} · {values['role']} · {exp.topic} · {exp.url}",
        )
    for link in dict.fromkeys(proposal.alumni):
        require(
            re.fullmatch(r"https://www\.linkedin\.com/in/[A-Za-z0-9_-]+/?", link),
            "invalid_link",
            422,
        )
        sections[digest(link)[:16]] = (
            "bulleted_list_item",
            f"{link} · Current employment unverified",
        )
    return {
        f"[PC {drive[:18]} {field}]": (kind, f"[PC {drive[:18]} {field}] {text}")
        for field, (kind, text) in sections.items()
    }


async def block_changes(api, journal, company, sections):
    existing = {}
    if company.remote:
        blocks = await api.list_all(f"blocks/{company.remote}/children")
        for block in blocks:
            kind = block["type"]
            if kind not in ("heading_2", "bulleted_list_item"):
                continue
            parts = block[kind]["rich_text"]
            marker = plain(parts).partition("]")[0] + "]"
            if marker in sections:
                require(marker not in existing, "ambiguous")
                require(
                    kind == sections[marker][0]
                    and not block.get("has_children")
                    and block[kind].get("color", "default") == "default",
                    "edited",
                )
                existing[marker] = (
                    block["id"],
                    raw_value({"type": "rich_text", "rich_text": parts}, "rich_text"),
                )
    changes = []
    for marker, (kind, text) in sections.items():
        remote, before = existing.get(marker, ("", ""))
        receipt = digest([company.key, marker])
        journal.inspect(api.operation, receipt, remote, before)
        if before != text:
            rich(text)
            changes.append(
                {
                    "receipt": receipt,
                    "id": remote,
                    "kind": kind,
                    "before": before,
                    "after": text,
                }
            )
    return changes


@dataclass
class Plan:
    company: Page
    application: Page
    blocks: list
    view: dict


async def prepare(api: Notion, journal: Journal, owner: str, p: Proposal):
    require(p.application.source != p.company.source, "mapping", 422)
    app_schema = await api.schema(p.application.source)
    company_schema = await api.schema(p.company.source)
    app_names = mapped(app_schema, p.application, APPLICATION)
    company_names = mapped(company_schema, p.company, COMPANY)
    brief = build_brief(p.brief)
    values = {
        k: f.value for k, f in brief.verification.items() if f.status == "reported"
    }
    require(
        not brief.unread and values.get("company") and values.get("role"),
        "incomplete",
        422,
    )
    employer = " ".join(values["company"].casefold().split())
    role = " ".join(values["role"].casefold().split())
    company_key = digest([owner, str(p.company.source), employer])
    drive = digest(
        [owner, str(p.application.source), employer, p.posting, role, p.cycle]
    )
    company = await load_page(
        api, journal, p.company, COMPANY, company_key, {"company": values["company"]}
    )
    app_values = {
        k: values[k]
        for k in ("company", "role", "deadline", "stipend", "compensation")
        if k in values
    }
    app_values.update(
        cycle=p.cycle,
        source="RecruitSage · " + p.posting[:16],
        revision=digest(values),
        research=company_link(company.remote) if company.remote else LINK,
    )
    application = await load_page(
        api, journal, p.application, APPLICATION, drive, app_values
    )
    sections = section_text(p, brief, drive, values)
    changes = await block_changes(api, journal, company, sections)
    for page in (company, application):
        properties(page.dest.mapping, page.types, page.changes)
    view = {
        "applications": app_schema["name"],
        "research": company_schema["name"],
        "applicationDatabase": app_schema["database"],
        "companyDatabase": company_schema["database"],
        "applicationMapping": app_names,
        "companyMapping": company_names,
        "application": application.diff(),
        "company": company.diff(),
        "blocks": [{k: b[k] for k in ("kind", "before", "after")} for b in changes],
        "withheld": [
            k for k, f in brief.verification.items() if f.status != "reported"
        ],
        "revision": app_values["revision"],
    }
    return Plan(company, application, changes, view)


def company_link(remote):
    return "https://www.notion.so/" + UUID(remote).hex


async def save_page(api, journal, page):
    if not page.changes:
        return page.remote
    items = [
        (page.receipt(field), page.remote, value)
        for field, value in page.changes.items()
    ]
    if not page.remote:
        items.append((page.key, "", [str(page.dest.source), page.dest.mapping]))
    body = {"properties": properties(page.dest.mapping, page.types, page.changes)}
    with journal.sending(api.operation, items):
        if page.remote:
            await api.call("pages/" + page.remote, body, write=True, method="PATCH")
        else:
            body["parent"] = {
                "type": "data_source_id",
                "data_source_id": str(page.dest.source),
            }
            await api.call("pages", body, write=True)
    check = await load_page(api, journal, page.dest, page.types, page.key, page.changes)
    require(check.remote and not check.changes, "uncertain", 503)
    return check.remote


async def save_blocks(api, journal, company, changes):
    additions = [b for b in changes if not b["id"]]
    groups = [[b] for b in changes if b["id"]] + ([additions] if additions else [])
    for group in groups:

        def payload(b):
            return {b["kind"]: {"rich_text": rich(b["after"])}}

        first = group[0]
        if first["id"]:
            path = "blocks/" + first["id"]
            body = payload(first)
        else:
            path = f"blocks/{company.remote}/children"
            body = {
                "children": [
                    {"object": "block", "type": b["kind"], **payload(b)} for b in group
                ]
            }
        targets = {
            b["after"].partition("]")[0] + "]": (b["kind"], b["after"]) for b in group
        }
        # Another editor may have touched the page while a preceding step ran.
        require(await block_changes(api, journal, company, targets) == group, "stale")
        with journal.sending(
            api.operation, [(b["receipt"], b["id"], b["after"]) for b in group]
        ):
            await api.call(path, body, write=True, method="PATCH")
        require(
            not await block_changes(api, journal, company, targets), "uncertain", 503
        )


async def execute(api, journal, owner, proposal, approved, steps):
    plan = await prepare(api, journal, owner, proposal)
    require(plan == approved, "stale")
    company = plan.company
    company.remote = await save_page(api, journal, company)
    steps.append("company")
    await save_blocks(api, journal, company, plan.blocks)
    steps.append("research")
    page = plan.application
    if page.changes.get("research") == LINK:
        page.changes["research"] = company_link(company.remote)
    latest = await load_page(
        api, journal, page.dest, page.types, page.key, page.changes
    )
    require(
        latest.remote == page.remote
        and latest.changes == page.changes
        and latest.old == page.old,
        "stale",
    )
    await save_page(api, journal, page)
    steps.append("application")
    log_event("notion_save", operation=api.operation, outcome="verified")
