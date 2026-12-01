"""Evidence-backed first-impression simulation; no invented recruiter beliefs."""

from pydantic import BaseModel, Field
from .jd import ACTION, UNCERTAIN


class RecruiterPoint(BaseModel):
    text: str
    quote: str | None = None
    page_number: int | None = None
    source: str = "resume"
    finding_id: str | None = None


class RecruiterView(BaseModel):
    heading: str = "Likely first-impression signals"
    disclaimer: str = (
        "A concise simulation based on visible resume evidence and your selected context, not a prediction of what every recruiter thinks."
    )
    positioning: RecruiterPoint
    strongest_evidence: list[RecruiterPoint] = Field(default_factory=list)
    top_concerns: list[RecruiterPoint] = Field(default_factory=list)
    missing_evidence: list[RecruiterPoint] = Field(default_factory=list)
    strongest_project: RecruiterPoint | None = None
    differentiation: RecruiterPoint | None = None
    immediately_clear: list[RecruiterPoint] = Field(default_factory=list)
    unclear: list[RecruiterPoint] = Field(default_factory=list)
    memorable: list[RecruiterPoint] = Field(default_factory=list)
    may_create_doubt: list[RecruiterPoint] = Field(default_factory=list)
    interview_questions: list[RecruiterPoint] = Field(default_factory=list)


def build_recruiter_view(document, analysis, verified, jd, options):
    sections = {bid: s.kind for s in analysis.sections for bid in s.block_ids}
    blocks = [b for p in document.pages for b in p.blocks]
    practical = [
        b
        for b in blocks
        if sections.get(b.id) in ("projects", "experience")
        and ACTION.search(b.text)
        and not UNCERTAIN.search(b.text)
    ]
    # Rank specificity of visible examples, not candidate worth or prestige.
    ranked = sorted(practical, key=lambda b: min(len(b.text.split()), 60), reverse=True)
    evidence = [
        RecruiterPoint(
            text="A visible example of applied work; review the quoted contribution.",
            quote=b.text,
            page_number=b.page_number,
        )
        for b in ranked[:3]
    ]
    concerns = [
        RecruiterPoint(
            text=f.explanation,
            quote=f.quote,
            page_number=f.page_number,
            finding_id=f.id,
        )
        for f in verified.deterministic_findings + verified.ai_findings
        if f.severity in ("warning", "improvement") and f.quote and f.evidence_matched
    ][:3]
    missing = [
        RecruiterPoint(text=m.explanation, source="resume_and_jd")
        for m in jd.matches
        if m.status in ("missing", "insufficient")
    ][:3]
    project = next((b for b in ranked if sections.get(b.id) == "projects"), None)
    strongest = (
        RecruiterPoint(
            text="Most detailed visible project example in the extracted text; this is a heuristic selection, not a hiring judgment.",
            quote=project.text,
            page_number=project.page_number,
        )
        if project
        else None
    )
    distinct = next(
        (
            f
            for f in verified.ai_findings
            if f.severity == "strength" and f.evidence_matched
        ),
        None,
    )
    differentiation = (
        RecruiterPoint(
            text=distinct.explanation,
            quote=distinct.quote,
            page_number=distinct.page_number,
            finding_id=distinct.id,
        )
        if distinct
        else evidence[0] if evidence else None
    )
    unclear = concerns[:2] + missing[:2]
    # No professional experience requirement is imposed on students.
    questions = [
        RecruiterPoint(text=q, source="resume_and_jd")
        for q in jd.interview_questions[:3]
    ]
    for b in ranked[:2]:
        questions.append(
            RecruiterPoint(
                text="For this example, what did you personally build, which technical decisions did you make, and how did you check that it worked?",
                quote=b.text,
                page_number=b.page_number,
            )
        )
    return RecruiterView(
        positioning=RecruiterPoint(
            text=f"{options.experience_level} targeting {options.target_role} roles",
            source="user_selected_context",
        ),
        strongest_evidence=evidence,
        top_concerns=concerns,
        missing_evidence=missing,
        strongest_project=strongest,
        differentiation=differentiation,
        immediately_clear=evidence[:2],
        unclear=unclear,
        memorable=[strongest] if strongest else evidence[:1],
        may_create_doubt=concerns[:2],
        interview_questions=questions[:5],
    )
