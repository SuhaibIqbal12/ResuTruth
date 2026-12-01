from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from ..models import Finding
from ..report_models import RubricEvidence

AI_CATEGORY = Literal[
    "clarity",
    "impact",
    "technical_depth",
    "project_quality",
    "experience_descriptions",
    "skill_evidence",
    "credibility",
    "role_alignment",
    "recruiter_concerns",
    "interview_questions",
    "contact",
    "dates",
    "quantification",
]


class AIFinding(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    category: AI_CATEGORY
    title: str = Field(min_length=1, max_length=200)
    severity: Literal["info", "improvement", "warning", "strength"]
    confidence: float = Field(ge=0, le=1)
    quote: str = Field(max_length=1500)
    explanation: str = Field(min_length=1, max_length=2000)
    why_it_matters: str = Field(min_length=1, max_length=1000)
    suggestion: str = Field(min_length=1, max_length=1500)
    requires_user_verification: bool
    finding_type: Literal["AI_INTERPRETATION"] = "AI_INTERPRETATION"


class AIRubric(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    dimension: Literal[
        "clarity", "impact", "technical_depth", "role_alignment", "credibility"
    ]
    level: int = Field(ge=0, le=4)
    confidence: float = Field(ge=0, le=1)
    quote: str = Field(min_length=12, max_length=400)
    rationale: str = Field(min_length=1, max_length=500)


class AIJDInterpretation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    jd_quote: str = Field(min_length=12, max_length=300)
    resume_quote: str = Field(min_length=12, max_length=400)
    relationship: Literal["related", "partial", "unclear"]


class AIOutput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    jd_interpretations: list[AIJDInterpretation] = Field(
        default_factory=list, max_length=3
    )
    findings: list[AIFinding] = Field(max_length=20)
    rubric: list[AIRubric] = Field(default_factory=list, max_length=10)


class DiscardedFinding(BaseModel):
    id: str
    category: str
    reason: str
    match_score: float = 0.0


class VerifiedAnalysis(BaseModel):
    deterministic_findings: list[Finding]
    ai_findings: list[Finding] = Field(default_factory=list)
    jd_notes: list[Finding] = Field(default_factory=list, exclude=True)
    rubric: list[RubricEvidence] = Field(default_factory=list)
    # Retained only inside the request for tests/debugging. Never serialized or logged.
    discarded_findings: list[DiscardedFinding] = Field(
        default_factory=list, exclude=True, repr=False
    )


class AIStatus(BaseModel):
    state: Literal["complete", "unavailable", "not_configured", "filtered"]
    warning: str | None = None
    input_truncated: bool = False
