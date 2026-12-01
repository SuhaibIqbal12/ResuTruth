"""Transport models shared by extraction and deterministic analysis."""

from typing import Literal
from pydantic import BaseModel, Field, ConfigDict

SectionKind = Literal[
    "contact",
    "summary",
    "education",
    "experience",
    "projects",
    "skills",
    "certifications",
    "achievements",
    "publications",
    "other",
]


class ResumeTextBlock(BaseModel):
    id: str
    text: str
    page_number: int = Field(ge=1)
    x0: float
    y0: float
    x1: float
    y1: float
    page_width: float = Field(gt=0)
    page_height: float = Field(gt=0)


class ResumeLink(BaseModel):
    url: str
    page_number: int = Field(ge=1)
    source: Literal["text", "pdf_link"]
    block_id: str | None = None


class ResumePage(BaseModel):
    page_number: int = Field(ge=1)
    width: float = Field(gt=0)
    height: float = Field(gt=0)
    rotation: int = 0
    text: str
    blocks: list[ResumeTextBlock]


class ResumeDocument(BaseModel):
    page_count: int = Field(ge=1)
    full_text: str
    pages: list[ResumePage]
    links: list[ResumeLink] = Field(default_factory=list)
    coordinate_system: str = "unrotated page points, top-left origin"
    warnings: list[str] = Field(default_factory=list)


class AnalysisOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target_role: Literal[
        "Software Engineer",
        "Backend Engineer",
        "Frontend Engineer",
        "AI/ML Engineer",
        "Data Scientist",
        "Data Analyst",
        "DevOps Engineer",
        "Other",
    ] = "Software Engineer"
    experience_level: Literal[
        "Student / Fresher", "0–2 years", "2–5 years", "5+ years"
    ] = "Student / Fresher"
    job_description: str = Field(default="", max_length=20000)
    roast_mode: Literal["Constructive", "Brutal", "Nuclear 💀"] = "Constructive"


class BoundingBox(BaseModel):
    x0: float
    y0: float
    x1: float
    y1: float
    page_width: float
    page_height: float


class Finding(BaseModel):
    id: str
    section: SectionKind | None = None
    category: Literal[
        "contact",
        "format",
        "quantification",
        "action_verbs",
        "dates",
        "repetition",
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
        "jd_match",
    ]
    title: str
    severity: Literal["info", "improvement", "warning", "strength"]
    finding_type: Literal["DETERMINISTIC", "AI_INTERPRETATION"] = "DETERMINISTIC"
    verification_status: Literal[
        "VERIFIED", "INTERPRETATION", "NEEDS_USER_VERIFICATION"
    ] = "VERIFIED"
    confidence: float = Field(ge=0, le=1)
    quote: str | None = None
    page_number: int | None = None
    bounding_box: BoundingBox | None = None
    explanation: str
    why_it_matters: str
    suggestion: str
    requires_user_verification: bool = False
    evidence_matched: bool = False
    evidence_match_score: float = Field(default=0, ge=0, le=1)
    evidence_match_method: str | None = None
    evidence_block_ids: list[str] = Field(default_factory=list)


class DetectedSection(BaseModel):
    id: str
    kind: SectionKind
    heading: str | None
    page_number: int
    confidence: float = Field(ge=0, le=1)
    text: str
    block_ids: list[str]


class ContactDetails(BaseModel):
    emails: list[str] = Field(default_factory=list)
    phones: list[str] = Field(default_factory=list)
    linkedin: list[str] = Field(default_factory=list)
    github: list[str] = Field(default_factory=list)
    portfolio_urls: list[str] = Field(default_factory=list)


class DateEvidence(BaseModel):
    text: str
    section: SectionKind
    page_number: int
    block_id: str
    start_year: int
    start_month: int | None = None
    end_year: int | None = None
    end_month: int | None = None
    expected: bool = False


class SummaryMetrics(BaseModel):
    page_count: int
    word_count: int
    bullet_count: int
    quantified_bullet_count: int
    quantified_bullet_ratio: float
    project_count: int
    experience_entry_count: int
    skill_count: int
    detected_sections: list[SectionKind]
    detected_links: list[str]


class DeterministicAnalysis(BaseModel):
    metrics: SummaryMetrics
    sections: list[DetectedSection]
    contacts: ContactDetails
    dates: list[DateEvidence]
    findings: list[Finding]
    limitations: list[str]
