"""Clean one structured job notice before storage or analysis."""

import re
import unicodedata
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError


class Notice(BaseModel):
    """Sanitised evidence. Dates, units and conditions keep their source wording."""

    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    source: Literal["page", "file", "paste"]
    company: str = Field(min_length=1, max_length=500, pattern=r"^[^\n]+$")
    role: str = Field(min_length=1, max_length=500, pattern=r"^[^\n]+$")
    job_type: str | None = None
    location: str | None = None
    duration: str | None = None
    posted_date: str | None = None
    deadline: str | None = None
    eligibility: str | None = None
    description: str | None = None
    required_skills: str | None = None
    hiring_process: str | None = None
    compensation: str | None = None
    stipend: str | None = None


class CleanedNotice(BaseModel):
    notice: Notice
    warnings: tuple[str, ...]


class NoticeError(ValueError):
    code = "invalid_notice"

    def __init__(self):
        super().__init__("Provide one notice with a valid source, company and role.")


UNKNOWN = {"", "-", "—", "unknown", "n/a", "tbd", "not specified", "to be notified"}
MAX_FIELD_LENGTH = 50_000

# Drop whole labelled lines so multi-word names and cookie values cannot leak.
PRIVATE_LINE = re.compile(
    r"\b(?:(?:applicant|student|candidate|account|user)[ _-]*(?:name|id|number)"
    r"|roll[ _-]*(?:no|number)|registration[ _-]*(?:no|number)"
    r"|application[ _-]*(?:id|status|date)|my status|applied on"
    r"|(?:token|phone|mobile|contact|name|email|session|cookie|password|api[ _-]?key"
    r"|authorization|signature|x-amz-signature|x-goog-signature)(?=\s*[:=])"
    r"|(?:access|refresh|session)[ _-]?token"
    r"|session[ _-]?id|bearer)\b",
    re.IGNORECASE,
)
BADGE = re.compile(
    r"(?:^|\s*[|•]\s*)(?:shortlisted|not shortlisted|rejected|selected|offer"
    r"|applied(?: (?:mon|tue|wed|thu|fri|sat|sun)\b.*| \d.*)?|view journey)$",
    re.IGNORECASE,
)
URL = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)
EMAIL = re.compile(r"[\w.+%-]{1,254}@[\w.-]+")
PHONE = re.compile(
    r"(?<!\d)(?:\+?91[ -]?)?(?:[6-9](?:[ -]?\d){9}|\(\d{3}\) ?\d{3}-\d{4})(?!\d)"
)
PAY_RANGE = re.compile(
    r"(?:₹|INR|Rs\.?)?\s*\d{5}\s*-\s*\d{5}(?:\s*(?:per |/)\s*(?:month|mo|year))?",
    re.IGNORECASE,
)


def _clean_text(name: str, text: str, warnings: set[str]) -> str | None:
    text = unicodedata.normalize("NFC", text)
    # Strip invisible formatting before checking for private labels or addresses.
    text = "".join(char for char in text if char.isprintable() or char.isspace())
    lines = []
    for raw in text.splitlines():
        line = " ".join(raw.split())
        # Mask full URLs first so a query parameter cannot discard job facts.
        line, links = URL.subn("[redacted]", line)
        if links:
            warnings.add("redacted")
        if PRIVATE_LINE.search(line):
            warnings.add("redacted")
            continue
        line, removed = BADGE.subn("", line)
        if removed:
            warnings.add("redacted")
        # Only a standalone range in a pay field can bypass phone matching.
        is_range = name in {"stipend", "compensation"} and PAY_RANGE.fullmatch(line)
        for pattern in (EMAIL,) if is_range else (EMAIL, PHONE):
            line, count = pattern.subn("[redacted]", line)
            if count:
                warnings.add("redacted")
        if line and line != "[redacted]":
            lines.append(line)
    value = "\n".join(lines)
    return None if value.casefold() in UNKNOWN else value


def clean_notice(data: object) -> CleanedNotice:
    """Return safe fields and review warnings, or a payload-free identity error."""
    if not isinstance(data, dict):
        raise NoticeError()

    warnings = set()
    if any(key not in Notice.model_fields for key in data):
        # Never forward an arbitrary key, even in a warning.
        warnings.add("ignored_fields")

    fields = {}
    for name in Notice.model_fields:
        value = data.get(name)
        if value is None:
            continue
        if not isinstance(value, str) or len(value) > MAX_FIELD_LENGTH:
            warnings.add(f"invalid:{name}")
            continue
        fields[name] = _clean_text(name, value, warnings)

    try:
        notice = Notice.model_validate(fields)
    except ValidationError:
        raise NoticeError() from None
    return CleanedNotice(notice=notice, warnings=tuple(sorted(warnings)))
