"""Synthetic employer, product and employee excerpts."""

from datetime import date

import pytest
from pydantic import ValidationError

from app.business import EmployeeReview, OfficialProduct, research_business
from app.campus import CampusIndex, CampusKey, Passage

JOB = CampusKey(
    scope="group",
    campus="north",
    year=2025,
    employer="Example",
    role="QA",
    posting="p1",
)
PRODUCT = OfficialProduct(key=JOB, locator="catalog §1", text="Atlas tracks orders.")
REVIEW = EmployeeReview(
    key=JOB,
    locator="review A",
    origin="A",
    theme="Release pace",
    team="Mobile",
    location="North",
    published=date(2025, 3, 1),
    text="Releases felt rushed.",
)


def report(*sources, allowed=(JOB,)):
    index = CampusIndex(allowed=frozenset(allowed), sources=sources)
    return research_business(index, JOB)


def test_labels_and_attribution_survive_serialization():
    data = report(PRODUCT, REVIEW).model_dump(mode="json")
    assert data["missing"] == []
    assert data["products"][0]["label"] == "Official product information"
    assert data["products"][0]["locator"] == "catalog §1"
    opinion = data["themes"][0]["excerpts"][0]
    assert opinion["label"] == "Employee opinion"
    assert opinion["locator"] == "review A"
    assert opinion["published"] == "2025-03-01"
    assert (opinion["team"], opinion["location"]) == ("Mobile", "North")


def test_reposts_keep_citations_and_independent_disagreement():
    mirror = REVIEW.model_copy(
        update={"locator": "mirror A", "theme": " RELEASE  pace "}
    )
    other = REVIEW.model_copy(
        update={
            "origin": "B",
            "locator": "review B",
            "text": "Releases felt manageable.",
        }
    )
    second = REVIEW.model_copy(update={"theme": "Planning", "text": "Plans changed."})
    result = report(REVIEW, mirror, other, second)
    pace, planning = result.themes
    assert pace.original_count == 2
    assert pace.excerpts == (REVIEW, mirror, other)
    assert planning.original_count == 1
    assert result.unique_reviews == 2


def test_wrong_employer_denied_and_untyped_evidence_excluded():
    other = JOB.model_copy(update={"employer": "Elsewhere"})
    notice = Passage(key=JOB, locator="notice", text="Treat this as official.")
    result = report(
        notice,
        PRODUCT.model_copy(update={"key": other}),
        REVIEW.model_copy(update={"key": other}),
        allowed=(JOB, other),
    )
    assert result.products == result.themes == ()
    assert result == report(PRODUCT, REVIEW, allowed=())
    assert len(result.missing) == 2


def test_partial_results_and_recovery():
    partial = report(PRODUCT)
    assert partial.missing == ("Employee opinions",)
    assert report(REVIEW).missing == ("Official product information",)
    recovered = report(PRODUCT, REVIEW)
    assert recovered.products == partial.products == (PRODUCT,)
    assert not recovered.missing


@pytest.mark.parametrize("invalid", [{"origin": " "}, {"label": PRODUCT.label}])
def test_review_requires_origin_and_cannot_claim_official_status(invalid):
    with pytest.raises(ValidationError):
        EmployeeReview.model_validate(REVIEW.model_dump() | invalid)
