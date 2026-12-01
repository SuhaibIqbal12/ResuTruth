"""Reuse Truth Check to gate every rubric sample before it can affect scores."""

from .schemas import AIFinding, AIOutput
from .verifier import verify_ai_findings
from ..report_models import RubricEvidence


def verify_rubric(samples, document, analysis, options):
    accepted, seen = [], set()
    for sample in samples:
        if sample.dimension in seen or sample.confidence < 0.6:
            continue
        finding = AIFinding(
            category=sample.dimension,
            title="Evidence rubric assessment",
            severity="info",
            confidence=sample.confidence,
            quote=sample.quote,
            explanation=sample.rationale,
            why_it_matters="A rubric assessment of this passage only.",
            suggestion="Review the source passage in context.",
            requires_user_verification=False,
        )
        checked = verify_ai_findings(
            AIOutput(findings=[finding]), document, analysis, options
        )
        if not checked.ai_findings:
            continue
        item = checked.ai_findings[0]
        # Outside-world credibility checks cannot be used as score penalties.
        if (
            item.requires_user_verification
            or not item.evidence_matched
            or item.page_number is None
        ):
            continue
        accepted.append(
            RubricEvidence(
                dimension=sample.dimension,
                level=sample.level,
                confidence=item.confidence,
                quote=item.quote,
                rationale=sample.rationale,
                page_number=item.page_number,
                bounding_box=item.bounding_box,
            )
        )
        seen.add(sample.dimension)
    return accepted
