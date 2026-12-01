"""Adversarial regressions discovered during the launch audit. No live LLM calls."""

import pytest
from app.ai.schemas import AIOutput
from app.ai.verifier import verify_ai_findings
from app.analysis.rules import analyze_document
from app.models import AnalysisOptions, ResumeDocument, ResumePage, ResumeTextBlock
from app.jd import analyze_jd
from test_ai import finding

QUOTE = "Built Python APIs with PostgreSQL for a college project."


def document(text=QUOTE):
    block = ResumeTextBlock(
        id="p1-b1",
        text=text,
        page_number=1,
        x0=40,
        y0=40,
        x1=550,
        y1=180,
        page_width=595,
        page_height=842,
    )
    return ResumeDocument(
        page_count=1,
        full_text=text,
        pages=[
            ResumePage(page_number=1, width=595, height=842, text=text, blocks=[block])
        ],
    )


@pytest.mark.parametrize(
    "prose",
    [
        "You deployed these services using Kubernetes.",
        "You implemented this using Elixir.",
        "You worked at Imaginary Dynamics and led its engineering team.",
        "Your employer is Fictional Labs.",
        "You lied about this project.",
        "Being a student makes you a weak candidate.",
        "This project achieved forty percent performance improvement.",
    ],
)
def test_real_quote_cannot_legitimize_invented_fact_in_explanation(prose):
    doc = document()
    opts = AnalysisOptions()
    parsed = analyze_document(doc, opts)
    output = AIOutput(findings=[finding(quote=QUOTE, explanation=prose)])
    assert not verify_ai_findings(output, doc, parsed, opts).ai_findings


def test_jd_skill_does_not_legitimize_claiming_candidate_used_it():
    doc = document()
    opts = AnalysisOptions(job_description="Required skills: Kubernetes")
    parsed = analyze_document(doc, opts)
    output = AIOutput(
        findings=[
            finding(quote=QUOTE, explanation="You used Kubernetes in this project.")
        ]
    )
    assert not verify_ai_findings(output, doc, parsed, opts).ai_findings


def test_jd_negation_on_other_line_does_not_remove_python_evidence():
    text = "PROJECTS\n- Built Python APIs with PostgreSQL.\n- Never used Docker."
    doc = document(text)
    opts = AnalysisOptions(job_description="Required skills: Python, Docker")
    jd = analyze_jd(doc, analyze_document(doc, opts), opts)
    matches = {m.skill: m for m in jd.matches}
    assert matches["Python"].status == "present_evidenced"
    assert matches["Docker"].status == "insufficient"


def test_unrelated_action_on_other_line_does_not_inflate_skill_evidence():
    text = "PROJECTS\n- Built a college portal.\nDocker"
    doc = document(text)
    opts = AnalysisOptions(job_description="Required skills: Docker")
    jd = analyze_jd(doc, analyze_document(doc, opts), opts)
    assert jd.matches[0].status == "present_weak"


def test_future_graduation_is_not_criticized_as_incorrect():
    text = "EDUCATION\nExpected Graduation: 2028"
    doc = document(text)
    opts = AnalysisOptions()
    parsed = analyze_document(doc, opts)
    output = AIOutput(
        findings=[
            finding(
                quote="Expected Graduation: 2028",
                explanation="Your graduation date 2028 is incorrect.",
            )
        ]
    )
    checked = verify_ai_findings(output, doc, parsed, opts)
    assert not checked.ai_findings
    assert checked.discarded_findings[0].reason == "future_graduation_not_an_error"


@pytest.mark.parametrize("claim", ["Pandas is missing", "NumPy is missing"])
def test_slash_separated_existing_skill_is_not_called_missing(claim):
    doc = document("SKILLS\nPandas/NumPy\nPROJECTS\n" + QUOTE)
    opts = AnalysisOptions()
    parsed = analyze_document(doc, opts)
    checked = verify_ai_findings(
        AIOutput(findings=[finding(quote=QUOTE, explanation=claim)]), doc, parsed, opts
    )
    assert not checked.ai_findings
    assert checked.discarded_findings[0].reason == "contradicts_skill_detection"
