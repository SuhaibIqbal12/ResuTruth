"""Public dashboard models. Scores are estimates with explicit evidence coverage."""

from typing import Literal
from pydantic import BaseModel, Field, computed_field
from .models import Finding, BoundingBox


class RubricEvidence(BaseModel):
    dimension: Literal[
        "clarity", "impact", "technical_depth", "role_alignment", "credibility"
    ]
    level: int = Field(ge=0, le=4)
    confidence: float = Field(ge=0, le=1)
    quote: str
    rationale: str
    page_number: int
    bounding_box: BoundingBox | None = None
    verification_status: Literal["INTERPRETATION"] = "INTERPRETATION"


class ScoreCard(BaseModel):
    key: str
    label: str
    value: int | None = Field(default=None, ge=0, le=100)
    source: str
    formula: str
    explanation: str
    rubric_samples: int = 0


class ScoreReport(BaseModel):
    version: str = "1.0"
    cards: list[ScoreCard]
    assessed_weight: int
    provisional: bool
    disclaimer: str = (
        "Editorial estimates, not hiring predictions or independent verification of claims."
    )


class JDSkillMatch(BaseModel):
    @computed_field
    @property
    def classification(self) -> str:
        return {
            "present_evidenced": "PRESENT_AND_EVIDENCED",
            "present_weak": "PRESENT_WEAK_EVIDENCE",
            "missing": "NOT_FOUND",
            "insufficient": "INSUFFICIENT_INFORMATION",
        }[self.status]

    skill: str
    priority: Literal["required", "preferred"]
    status: Literal["present_evidenced", "present_weak", "missing", "insufficient"]
    quote: str | None = None
    page_number: int | None = None
    bounding_box: BoundingBox | None = None
    section: str | None = None
    explanation: str


class JDScore(BaseModel):
    key: str
    label: str
    value: int | None
    formula: str
    explanation: str


class JDReport(BaseModel):
    provided: bool
    job_title: str | None = None
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    required_technologies: list[str] = Field(default_factory=list)
    preferred_technologies: list[str] = Field(default_factory=list)
    important_phrases: list[str] = Field(default_factory=list)
    semantic_notes: list[Finding] = Field(default_factory=list)
    technologies: list[str] = Field(default_factory=list)
    experience_expectations: list[str] = Field(default_factory=list)
    responsibilities: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    matches: list[JDSkillMatch] = Field(default_factory=list)
    scores: list[JDScore] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    interview_questions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
