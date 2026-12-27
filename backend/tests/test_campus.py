"""Synthetic campus evidence only."""

import pytest
from pydantic import ValidationError

from app.campus import CampusIndex, CampusKey, DriveRecord, Passage

JOB = CampusKey(
    scope="group-a",
    campus="north",
    year=2025,
    employer="Example",
    role="QA",
    posting="p1",
)
NOTE = Passage(key=JOB, locator="guide §2", text="A rumour mentions 99 hires.")
ROW = DriveRecord(key=JOB, locator="register row 1", hires=4)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("scope", "group-b"),
        ("campus", "south"),
        ("year", 2024),
        ("employer", "Other"),
        ("role", "Sales"),
        ("posting", "p2"),
    ],
)
def test_exact_job_even_with_multiple_grants(field, value):
    other = CampusKey(**(JOB.model_dump() | {field: value}))
    index = CampusIndex(allowed=frozenset({JOB, other}), sources=[NOTE, ROW])
    result = index.lookup(other)
    assert result.passages == result.records == ()
    assert result.hires is None


def test_access_is_checked_before_indexing_and_rebuilt_on_recovery():
    for allowed in (frozenset(), frozenset({JOB}), frozenset()):
        result = CampusIndex(allowed=allowed, sources=[NOTE, ROW]).lookup(JOB)
        assert result.passages == ((NOTE,) if allowed else ())
        assert result.records == ((ROW,) if allowed else ())
        assert result.hires == (4 if allowed else None)


@pytest.mark.parametrize(
    ("counts", "expected"),
    [([], None), ([None], None), ([0], 0), ([4, 4], 4), ([4, 5], None)],
)
def test_only_consistent_register_totals_count(counts, expected):
    rows = [
        DriveRecord(key=JOB, locator=f"register {i}", hires=n)
        for i, n in enumerate(counts)
    ]
    result = CampusIndex(allowed=frozenset({JOB}), sources=[NOTE, NOTE, *rows]).lookup(
        JOB
    )
    assert result.hires == expected
    assert result.records == tuple(rows)
    assert NOTE in result.passages


def test_invalid_inputs_rejected():
    with pytest.raises(ValidationError):
        CampusKey(**(JOB.model_dump() | {"scope": " "}))
    with pytest.raises(ValidationError):
        DriveRecord(key=JOB, locator="register", hires=-1)
