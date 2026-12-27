"""Request-local lookup over permitted campus evidence. No external reads."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

NonBlank = Annotated[str, StringConstraints(pattern=r"\S")]


class CampusKey(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    scope: NonBlank
    campus: NonBlank
    year: int = Field(ge=1000, le=9999)
    employer: NonBlank
    role: NonBlank
    posting: NonBlank


class Passage(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    key: CampusKey
    locator: NonBlank
    text: NonBlank


class DriveRecord(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    key: CampusKey
    locator: NonBlank
    hires: int | None = Field(default=None, ge=0)


class CampusIndex:
    """Build per request using grants supplied by the trusted access layer."""

    def __init__(
        self,
        *,
        allowed: frozenset[CampusKey],
        sources: Iterable[Passage | DriveRecord],
    ) -> None:
        self._passages: dict[CampusKey, list[Passage]] = {}
        self._records: dict[CampusKey, list[DriveRecord]] = {}
        for source in sources:
            if source.key not in allowed:
                continue
            if isinstance(source, Passage):
                self._passages.setdefault(source.key, []).append(source)
            else:
                self._records.setdefault(source.key, []).append(source)

    def lookup(self, key: CampusKey) -> CampusEvidence:
        return CampusEvidence(
            passages=tuple(self._passages.get(key, ())),
            records=tuple(self._records.get(key, ())),
        )


class CampusEvidence(BaseModel):
    model_config = ConfigDict(frozen=True)

    passages: tuple[Passage, ...]
    records: tuple[DriveRecord, ...]

    @property
    def hires(self) -> int | None:
        """Each numeric record reports a whole-drive total, never a subtotal."""
        totals = {row.hires for row in self.records if row.hires is not None}
        return totals.pop() if len(totals) == 1 else None
