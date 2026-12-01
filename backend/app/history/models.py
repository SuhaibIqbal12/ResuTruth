from collections import defaultdict
from datetime import datetime
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field
from ..models import AnalysisOptions, Finding

Category = Finding.model_fields["category"].annotation
Severity = Finding.model_fields["severity"].annotation
Verification = Finding.model_fields["verification_status"].annotation
FindingType = Finding.model_fields["finding_type"].annotation
ScoreKey = Literal[
    "overall",
    "ats",
    "impact",
    "clarity",
    "technical_depth",
    "job_relevance",
    "credibility",
]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class HistoryScore(StrictModel):
    key: ScoreKey
    value: int | None = Field(ge=0, le=100)


class FindingSummary(StrictModel):
    category: Category
    severity: Severity
    verification_status: Verification
    finding_type: FindingType
    count: int = Field(ge=1, le=10000)
    confidence: float = Field(ge=0, le=1)
    requires_user_verification: bool


class HistorySummary(StrictModel):
    version: Literal[1] = 1
    target_role: AnalysisOptions.model_fields["target_role"].annotation
    experience_level: AnalysisOptions.model_fields["experience_level"].annotation
    scores: list[HistoryScore] = Field(max_length=7)
    assessed_weight: int = Field(ge=0, le=100)
    provisional: bool
    finding_summaries: list[FindingSummary] = Field(max_length=200)
    ai_status: Literal["complete", "unavailable", "not_configured", "filtered"]
    jd_provided: bool


class HistoryRecord(StrictModel):
    analysis_id: UUID
    created_at: datetime
    counted: bool
    plan: Literal["free", "plus"]
    summary: HistorySummary


def summarize(result: dict) -> dict:
    """An allowlist projection, not a regex scrub of arbitrary generated prose.

    No original title, quote, suggestion, skill, link, name, employer, JD, filename,
    date evidence, coordinates or source document can enter this data structure.
    """
    groups = defaultdict(list)
    for f in (
        result["verified_analysis"]["deterministic_findings"]
        + result["verified_analysis"]["ai_findings"]
        + result["jd_match"]["findings"]
    ):
        groups[
            (
                f["category"],
                f["severity"],
                f["verification_status"],
                f["finding_type"],
                f["requires_user_verification"],
            )
        ].append(f["confidence"])
    return HistorySummary(
        target_role=result["options"]["target_role"],
        experience_level=result["options"]["experience_level"],
        scores=[
            HistoryScore(key=s["key"], value=s["value"])
            for s in result["scores"]["cards"]
        ],
        assessed_weight=result["scores"]["assessed_weight"],
        provisional=result["scores"]["provisional"],
        finding_summaries=[
            FindingSummary(
                category=k[0],
                severity=k[1],
                verification_status=k[2],
                finding_type=k[3],
                requires_user_verification=k[4],
                count=len(v),
                confidence=round(sum(v) / len(v), 3),
            )
            for k, v in groups.items()
        ],
        ai_status=result["ai_status"]["state"],
        jd_provided=result["jd_match"]["provided"],
    ).model_dump(mode="json")
