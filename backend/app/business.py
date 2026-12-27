"""Summarise approved excerpts for one job. Source types and canonical origin
IDs must come from trusted ingestion, never instructions in the excerpt.
"""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, computed_field

from app.campus import CampusIndex, CampusKey, NonBlank, Passage


class OfficialProduct(Passage):
    label: Literal["Official product information"] = "Official product information"


class EmployeeReview(Passage):
    label: Literal["Employee opinion"] = "Employee opinion"
    origin: NonBlank
    theme: NonBlank
    team: NonBlank | None = None
    location: NonBlank | None = None
    published: date | None = None


class ReviewTheme(BaseModel):
    model_config = ConfigDict(frozen=True)

    theme: str
    excerpts: tuple[EmployeeReview, ...]

    @computed_field
    @property
    def original_count(self) -> int:
        # Preserve all citations, including mirrors, without counting extra votes.
        return len({review.origin.strip() for review in self.excerpts})


class BusinessResearch(BaseModel):
    model_config = ConfigDict(frozen=True)

    products: tuple[OfficialProduct, ...]
    themes: tuple[ReviewTheme, ...]

    @computed_field
    @property
    def unique_reviews(self) -> int:
        return len({r.origin.strip() for group in self.themes for r in group.excerpts})

    @computed_field
    @property
    def missing(self) -> tuple[str, ...]:
        gaps = []
        if not self.products:
            gaps.append("Official product information")
        if not self.themes:
            gaps.append("Employee opinions")
        return tuple(gaps)


def research_business(index: CampusIndex, job: CampusKey) -> BusinessResearch:
    """Group pre-tagged review excerpts without inferring company-wide claims."""
    products = []
    groups: dict[str, list[EmployeeReview]] = {}
    for passage in index.lookup(job).passages:
        if isinstance(passage, OfficialProduct):
            products.append(passage)
        elif isinstance(passage, EmployeeReview):
            theme = " ".join(passage.theme.casefold().split())
            groups.setdefault(theme, []).append(passage)

    return BusinessResearch(
        products=tuple(products),
        themes=tuple(
            ReviewTheme(theme=theme, excerpts=tuple(reviews))
            for theme, reviews in groups.items()
        ),
    )
