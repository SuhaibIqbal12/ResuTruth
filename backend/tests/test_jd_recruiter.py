import pytest
import asyncio
import json
from app.analysis.rules import analyze_document
from app.pdf_parser import parse_pdf
from app.models import AnalysisOptions
from app.ai.providers import MockProvider
from app.ai.service import run_verified_ai
from app.ai.schemas import VerifiedAnalysis
from app.jd import analyze_jd
from app.recruiter import build_recruiter_view


def test_unknown_explicit_skill_preserved_and_safe_missing_wording(make_pdf):
    doc = parse_pdf(
        make_pdf([["PROJECTS", "- Built APIs using Python.", "SKILLS", "Docker"]]),
        "resume.pdf",
    )
    options = AnalysisOptions(
        job_description="Backend Engineer\nRequired skills: Python, RabbitMQ\nPreferred technologies: Docker\nResponsibilities\nMaintain reliable messaging services."
    )
    analysis = analyze_document(doc, options)
    jd = analyze_jd(doc, analysis, options)
    assert jd.job_title == "Backend Engineer"
    rabbit = next(m for m in jd.matches if m.skill == "RabbitMQ")
    assert (
        rabbit.classification == "NOT_FOUND"
        and "does not currently provide evidence" in rabbit.explanation
    )
    assert rabbit.quote is None and rabbit.bounding_box is None
    assert (
        "Python" in jd.required_technologies and "Docker" in jd.preferred_technologies
    )
    assert jd.responsibilities and jd.important_phrases
    assert "know RabbitMQ" not in json.dumps(jd.model_dump())


def test_semantic_jd_quotes_require_both_sources_and_truth_check(make_pdf):
    quote = "Built event driven services using a message queue for reports."
    jd_quote = "Maintain reliable asynchronous messaging services."
    doc = parse_pdf(make_pdf([["PROJECTS", "- " + quote]]), "resume.pdf")
    options = AnalysisOptions(job_description=jd_quote)
    analysis = analyze_document(doc, options)
    rows = [
        {"jd_quote": jd_quote, "resume_quote": quote, "relationship": "related"},
        {
            "jd_quote": jd_quote,
            "resume_quote": "Invented project never mentioned in the document.",
            "relationship": "related",
        },
        {
            "jd_quote": "Imaginary requirement not present in the job description.",
            "resume_quote": quote,
            "relationship": "related",
        },
    ]
    verified, _ = asyncio.run(
        run_verified_ai(
            doc,
            analysis,
            options,
            MockProvider([json.dumps({"findings": [], "jd_interpretations": rows})]),
        )
    )
    assert len(verified.jd_notes) == 1
    note = verified.jd_notes[0]
    assert note.category == "jd_match" and note.evidence_matched and note.bounding_box
    assert note.verification_status == "INTERPRETATION"
    # Semantic assessments never invent coverage percentages or replace local scores.
    before = analyze_jd(doc, analysis, options)
    after = analyze_jd(doc, analysis, options, verified.jd_notes)
    assert before.scores == after.scores


def test_recruiter_student_context_and_every_quote_grounded(make_pdf):
    doc = parse_pdf(
        make_pdf(
            [
                [
                    "EDUCATION",
                    "Expected graduation: 2027",
                    "PROJECTS",
                    "- Built a reporting API using Python and PostgreSQL.",
                    "SKILLS",
                    "Python, SQL",
                ]
            ]
        ),
        "resume.pdf",
    )
    options = AnalysisOptions(
        target_role="Backend Engineer", job_description="Required: Python and Docker"
    )
    analysis = analyze_document(doc, options)
    verified = VerifiedAnalysis(deterministic_findings=analysis.findings)
    report = build_recruiter_view(
        doc, analysis, verified, analyze_jd(doc, analysis, options), options
    )
    assert report.heading == "Likely first-impression signals"
    assert report.positioning.source == "user_selected_context"
    assert "Student" in report.positioning.text and report.strongest_project
    for field in [
        "strongest_evidence",
        "top_concerns",
        "immediately_clear",
        "unclear",
        "memorable",
        "may_create_doubt",
        "interview_questions",
    ]:
        for point in getattr(report, field):
            assert point.quote is None or point.quote in doc.full_text
    text = report.model_dump_json().lower()
    assert "you lack" not in text and "suspicious graduation" not in text
    assert any("Docker" in p.text for p in report.missing_evidence)


def test_recruiter_no_projects_does_not_invent_a_project(make_pdf):
    doc = parse_pdf(make_pdf([["SKILLS", "Python"]]), "resume.pdf")
    options = AnalysisOptions()
    analysis = analyze_document(doc, options)
    report = build_recruiter_view(
        doc,
        analysis,
        VerifiedAnalysis(deterministic_findings=analysis.findings),
        analyze_jd(doc, analysis, options),
        options,
    )
    assert report.strongest_project is None
    assert not report.interview_questions


def test_title_can_follow_company_heading(make_pdf):
    doc = parse_pdf(make_pdf([["SKILLS", "Python"]]), "resume.pdf")
    options = AnalysisOptions(
        job_description="Example Company\nJob Title: Data Scientist\nRequired skills: Python"
    )
    report = analyze_jd(doc, analyze_document(doc, options), options)
    assert report.job_title == "Data Scientist"


@pytest.mark.parametrize("inline", [
    "Required skills: Python; Preferred technologies: Docker",
    "Required: Python. Preferred: Docker",
    "Qualifications: Python; Nice to have: Docker",
])
def test_inline_required_and_preferred_headings_do_not_mix_priorities(make_pdf, inline):
    doc = parse_pdf(make_pdf([['SKILLS', 'Python, Docker']]), 'resume.pdf')
    options = AnalysisOptions(job_description='Backend Engineer\n' + inline)
    jd = analyze_jd(doc, analyze_document(doc, options), options)
    assert 'Python' in jd.required_skills
    assert 'Python' not in jd.preferred_skills
    assert 'Docker' in jd.preferred_skills
