"""Minimize provider input: no PDF bytes, geometry, filenames or contact values."""

from ..config import get_settings
from ..models import ResumeDocument, DeterministicAnalysis, AnalysisOptions
from ..privacy import Redactor

MAX_RESUME_CHARS = 60000
MAX_JD_CHARS = 12000


def build_ai_input(
    document: ResumeDocument, analysis: DeterministicAnalysis, options: AnalysisOptions
) -> dict:
    settings = get_settings()
    resume_limit = min(MAX_RESUME_CHARS, settings.ai_max_resume_chars)
    jd_limit = min(MAX_JD_CHARS, settings.ai_max_jd_chars)
    redact = Redactor(document.full_text, analysis)

    sections, remaining, truncated = [], resume_limit, False
    for section in analysis.sections:
        if section.kind == "contact" or not section.text:
            continue
        text = redact(section.text)
        if len(text) > remaining:
            truncated = True
        if remaining <= 0:
            continue
        sections.append(
            {
                "kind": section.kind,
                "page_number": section.page_number,
                "text": text[:remaining],
            }
        )
        remaining -= len(text[:remaining])
    # A headingless resume still gets analyzed, minus detected personal contact patterns.
    if not sections:
        text = redact(document.full_text)
        sections = [{"kind": "other", "page_number": 1, "text": text[:resume_limit]}]
        truncated = len(text) > resume_limit
    jd = redact(options.job_description)
    return {
        "resume_sections": sections,
        "deterministic_summary": analysis.metrics.model_dump(
            exclude={"detected_links"}
        ),
        "estimated_fields": [
            "project_count",
            "experience_entry_count",
            "skill_count",
            "detected_sections",
        ],
        "contact_presence": {
            "email": bool(analysis.contacts.emails),
            "phone": bool(analysis.contacts.phones),
            "linkedin": bool(analysis.contacts.linkedin),
            "github": bool(analysis.contacts.github),
            "portfolio_candidate": bool(analysis.contacts.portfolio_urls),
        },
        "date_context": redact.tree(
            [d.model_dump(exclude={"block_id"}) for d in analysis.dates]
        ),
        "target_role": options.target_role,
        "experience_level": options.experience_level,
        "job_description": jd[:jd_limit],
        "input_truncated": truncated or len(jd) > jd_limit,
    }
