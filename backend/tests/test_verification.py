"""Synthetic checks for field-level verification and withheld updates."""

import asyncio

import pytest

from app.brief import (
    BriefRequest,
    Claim,
    Excerpt,
    build_brief,
    preview_values,
    verify_claim,
)
from app.business import EmployeeReview, OfficialProduct
from app.campus import CampusIndex, CampusKey, DriveRecord
from app.interviews import InterviewPassage
from app.research import ResearchRun


def capture(*, attachment=None, unread=False, corrections=None):
    rows = [
        Excerpt(field="deadline", source="page", line=1, text="29 Dec"),
        Excerpt(field="stipend", source="page", line=2, text="INR 15000/month"),
    ]
    if attachment:
        rows.append(Excerpt(field="deadline", source="file", line=1, text=attachment))
    return BriefRequest(
        approved=True, unread=unread, excerpts=rows, corrections=corrections or {}
    )


def test_conflict_survives_cherry_picked_citation_and_edit_until_fresh_capture():
    disputed = capture(attachment="27 Dec", corrections={"deadline": "29 Dec"})
    proposal = Claim(
        field="deadline", status="reported", value="29 Dec", citations=["page:1"]
    )
    finding = verify_claim(proposal, disputed)
    assert finding.status == "conflicting" and finding.value is None
    assert finding.citations == ("page:1", "file:1")
    assert preview_values(disputed) == {"stipend": "INR 15000/month"}
    fixed = capture(attachment="29 Dec")
    assert preview_values(fixed)["deadline"] == "29 Dec"
    assert verify_claim(proposal, fixed).status == "unknown"
    assert "deadline" not in preview_values(disputed)


@pytest.mark.parametrize("refs", [[], ["page:1"], ["file:2"], ["page:2", "page:2"]])
def test_missing_invented_or_wrong_field_citation(refs):
    proposal = Claim(
        field="stipend", status="reported", value="INR 15000/month", citations=refs
    )
    result = verify_claim(proposal, capture())
    assert result.status == "unknown" and result.value is None


def test_units_and_date_precision_cannot_be_added_by_edit():
    body = capture(corrections={"stipend": "INR 15000/year", "deadline": "29 Dec 2026"})
    brief = build_brief(body)
    assert all(c.status == "corrected" for c in brief.claims)
    assert all(
        v.status == "unknown" and v.value is None for v in brief.verification.values()
    )
    assert preview_values(body) == {}
    assert build_brief(capture(unread=True)).verification["deadline"].value == "29 Dec"
    assert preview_values(capture(unread=True)) == {}
    assert preview_values(capture())["stipend"] == "INR 15000/month"


JOB = CampusKey(
    scope="group",
    campus="North",
    year=2025,
    employer="Example",
    role="QA",
    posting="p1",
)


def research(*sources):
    index = CampusIndex(allowed=frozenset({JOB}), sources=sources)
    return asyncio.run(ResearchRun(index, JOB, "SQL").run())


def test_records_only_and_conflicting_hire_totals():
    one = DriveRecord(key=JOB, locator="register A", hires=0)
    two = DriveRecord(key=JOB, locator="register B", hires=3)
    conflict = research(one, two).verify("hires", 3, "register B")
    assert conflict.status == "conflicting" and conflict.value is None
    assert conflict.citations == ("register A", "register B")
    report = research(one)
    assert report.verify("hires", 0, "register A").value == 0
    assert report.verify("hires", False, "register A").status == "unknown"
    assert report.verify("hires", 3, "register B").status == "unknown"


def test_attribution_does_not_establish_company_policy_or_employment():
    report = research(
        OfficialProduct(key=JOB, locator="catalog", text="Order tracking"),
        EmployeeReview(
            key=JOB, locator="review", text="Fast releases", origin="a", theme="pace"
        ),
        InterviewPassage(
            key=JOB,
            locator="note",
            text="SQL exercise",
            origin="b",
            round_name="Technical",
        ),
    )
    for field, text, ref in [
        ("product", "Order tracking", "catalog"),
        ("employee_opinion", "Fast releases", "review"),
        ("interview_experience", "SQL exercise", "note"),
    ]:
        assert report.verify(field, text, ref).status == "reported"
        assert report.verify(field, text, "wrong").status == "unknown"
    assert report.verify("product", "Fast releases", "review").status == "unknown"
    assert report.verify("hiring_process", "SQL exercise", "note").status == "unknown"
    assert report.verify("current_employment", "Example", "profile").status == "unknown"
