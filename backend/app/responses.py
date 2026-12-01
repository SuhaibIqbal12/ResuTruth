from pydantic import BaseModel
from .models import ResumeDocument, DeterministicAnalysis, AnalysisOptions
from .ai.schemas import VerifiedAnalysis, AIStatus
from .recruiter import RecruiterView
from .report_models import ScoreReport, JDReport


class AnalysisResponse(BaseModel):
    recruiter_view: RecruiterView | None = None
    usage: dict | None = None
    message: str = "Extraction successful"
    document: ResumeDocument
    analysis: DeterministicAnalysis
    verified_analysis: VerifiedAnalysis
    ai_status: AIStatus
    options: AnalysisOptions
    character_count: int
    text_block_count: int
    ai_enabled: bool = False
    scores: ScoreReport
    jd_match: JDReport
