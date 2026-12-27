"""Stateless, extractive briefs from explicitly reviewed evidence."""

import re
from collections import defaultdict
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StrictBool, model_validator

from .notice import Notice, clean_text

FIELDS = tuple(k for k in Notice.model_fields if k != "source")
MULTI = {"description", "required_skills", "hiring_process", "eligibility"}
Text = Annotated[str, Field(min_length=1, max_length=50_000)]


class Excerpt(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    field: str
    source: Literal["page", "file", "paste"]
    line: int = Field(ge=1, le=2000, strict=True)
    text: Text


def checked(field: str, text: str) -> str:
    warnings = set()
    value = clean_text(field, text, warnings)
    if field not in FIELDS or not value or warnings:
        raise ValueError("Review the excerpt for unsupported or private values.")
    if field in {"company", "role"} and ("\n" in value or len(value) > 500):
        raise ValueError("Check the job heading.")
    return value


class BriefRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    approved: StrictBool
    excerpts: list[Excerpt] = Field(min_length=1, max_length=300)
    corrections: dict[str, Text] = Field(default_factory=dict, max_length=len(FIELDS))
    unread: StrictBool

    @model_validator(mode="after")
    def check_evidence(self) -> Self:
        if not self.approved or sum(len(e.text) for e in self.excerpts) > 100_000:
            raise ValueError("Confirm the preview and check the source size.")
        if sum(map(len, self.corrections.values())) > 100_000:
            raise ValueError("Review the correction size.")
        seen = set()
        fields = set()
        for e in self.excerpts:
            locator = (e.source, e.line, e.field)
            if locator in seen or (self.unread and e.source == "file"):
                raise ValueError("Check the source references.")
            seen.add(locator)
            fields.add(e.field)
            e.text = checked(e.field, e.text)
        if not self.corrections.keys() <= fields:
            raise ValueError("Missing evidence for a correction.")
        self.corrections = {k: checked(k, v) for k, v in self.corrections.items()}
        return self


class Claim(BaseModel):
    field: str
    status: Literal["reported", "corrected", "conflicting"]
    value: str | None
    citations: list[str]


class Finding(BaseModel):
    model_config = ConfigDict(frozen=True)
    status: Literal["reported", "conflicting", "unknown"]
    value: str | int | None = None
    citations: tuple[str, ...] = ()


class Brief(BaseModel):
    claims: list[Claim]
    verification: dict[str, Finding]
    missing: list[str]
    unread: bool


def source_value(field: str, rows: list[Excerpt]) -> str | None:
    unique = {}
    for row in rows:
        key = row.text.casefold().rstrip(".").strip()
        if field == "deadline":
            date = re.fullmatch(
                r"(?:(?:mon|tue|wed|thu|fri|sat|sun),\s*)?"
                r"(\d{1,2})\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)"
                r"\s*[,·]\s*(\d{1,2})(?::([0-5]\d))?\s*(am|pm)",
                key,
            )
            if date:
                day, month, hour, minute, period = date.groups()
                key = f"{int(day)} {month} {int(hour)}:{minute or '00'} {period}"
        unique.setdefault(key, row.text)
    if field == "role" and len(unique) == 3 and rows[0].source == "page":
        heading = rows[0].text
        heading_key = heading.casefold().rstrip(".").strip()
        names = set(heading_key.split(" and "))
        tracks = {
            (match[1], match[2])
            for key in unique
            if key != heading_key
            and (match := re.fullmatch(r"([12]):\s*(.+) intern", key))
        }
        if (
            len(names) == 2
            and {number for number, _ in tracks} == {"1", "2"}
            and names == {name for _, name in tracks}
            and all(
                row.source
                == (
                    "page"
                    if row.text.casefold().rstrip(".").strip() == heading_key
                    else "file"
                )
                for row in rows
            )
        ):
            return heading
    if field not in MULTI and len(unique) > 1:
        return None
    if field == "eligibility" and sum("cgpa" in text for text in unique) > 1:
        return None
    return "\n".join(unique.values())


def verify_claim(claim: Claim, body: BriefRequest) -> Finding:
    """Resolve the whole field in this capture, even if a citation was omitted."""
    rows = [e for e in body.excerpts if e.field == claim.field]
    refs = tuple(f"{row.source}:{row.line}" for row in rows)
    if not rows:
        return Finding(status="unknown")
    supported = source_value(claim.field, rows)
    if supported is None:
        return Finding(status="conflicting", citations=refs)
    if (
        sorted(claim.citations) != sorted(refs)
        or claim.value != supported
        or claim.status == "conflicting"
    ):
        return Finding(status="unknown", citations=refs)
    return Finding(status="reported", value=supported, citations=refs)


def preview_values(body: BriefRequest) -> dict[str, str]:
    """Regenerate from the reviewed capture. This grants no write permission."""
    if body.unread or not body.approved:
        return {}
    return {
        field: result.value
        for field, result in build_brief(body).verification.items()
        if result.status == "reported" and isinstance(result.value, str)
    }


def build_brief(body: BriefRequest) -> Brief:
    groups = defaultdict(list)
    for e in body.excerpts:
        groups[e.field].append(e)

    claims = []
    for field, rows in groups.items():
        supported = source_value(field, rows)
        # An edit is an annotation, never authority to settle a dispute.
        if supported is None:
            status, value = "conflicting", None
        elif field in body.corrections:
            status, value = "corrected", body.corrections[field]
        else:
            status, value = "reported", supported
        claims.append(
            Claim(
                field=field,
                status=status,
                value=value,
                citations=[f"{r.source}:{r.line}" for r in rows],
            )
        )
    return Brief(
        claims=claims,
        verification={c.field: verify_claim(c, body) for c in claims},
        missing=[k for k in FIELDS if k not in groups],
        unread=body.unread,
    )
