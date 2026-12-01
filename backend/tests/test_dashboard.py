import asyncio
import json
import pytest
from app.models import AnalysisOptions
from app.pdf_parser import parse_pdf
from app.analysis.rules import analyze_document
from app.jd import analyze_jd
from app.scoring import build_scores, WEIGHTS
from app.ai.service import run_verified_ai
from app.ai.schemas import VerifiedAnalysis, AIRubric
from app.ai.providers import MockProvider, get_ai_provider
from app.ai.rubric_verifier import verify_rubric
from app.main import app

QUOTE = "Built a reporting API using Python and PostgreSQL for student teams."
JD = "Backend Engineer\nRequired skills: Python, AWS, SQL\nPreferred: Docker\nResponsibilities\nBuild reliable REST APIs and maintain technical documentation.\nMinimum 3 years of professional experience."


@pytest.fixture
def example(make_pdf):
    document = parse_pdf(
        make_pdf(
            [
                [
                    "Alex Morgan",
                    "alex@example.com",
                    "+91 9876543210",
                    "EDUCATION",
                    "Expected Graduation: 2027",
                    "PROJECTS",
                    "Reporting service",
                    "- " + QUOTE,
                    "SKILLS",
                    "SQL, Python, PostgreSQL",
                ]
            ]
        ),
        "resume.pdf",
    )
    options = AnalysisOptions(job_description=JD)
    return document, analyze_document(document, options), options


def test_jd_required_preferred_and_evidence_classification(example):
    document, analysis, options = example
    result = analyze_jd(*example)
    values = {m.skill: m for m in result.matches}
    assert values["Python"].status == "present_evidenced"
    assert values["SQL"].status == "present_weak"
    assert values["AWS"].status == "missing"
    assert values["Docker"].priority == "preferred"
    assert values["Python"].page_number == 1 and values["Python"].bounding_box
    assert values["AWS"].bounding_box is None
    assert result.job_title == "Backend Engineer"
    assert result.responsibilities and result.keywords and result.interview_questions
    assert "3 years of professional experience" in result.experience_expectations
    assert (
        next(s.value for s in result.scores if s.key == "required") == 38
    )  # Python 1 + SQL .5 over four required technologies
    assert next(s.value for s in result.scores if s.key == "experience") is None
    assert not [f for f in analysis.findings if f.category == "dates"]
    assert all(f.category == "jd_match" for f in result.findings)
    assert all(
        "If you genuinely have" in f.suggestion
        for f in result.findings
        if f.severity != "strength"
    )


def test_jd_not_provided_and_unknown_terms_stay_unavailable(example):
    document, analysis, options = example
    assert not analyze_jd(
        document, analysis, options.model_copy(update={"job_description": ""})
    ).provided
    unknown = analyze_jd(
        document,
        analysis,
        options.model_copy(
            update={"job_description": "Looking for a thoughtful colleague."}
        ),
    )
    assert unknown.provided and not unknown.matches
    assert all(s.value is None for s in unknown.scores)


def test_alias_boundaries_and_negated_claims(make_pdf):
    document = parse_pdf(
        make_pdf(
            [
                [
                    "PROJECTS",
                    "- Built JavaScript tools.",
                    "- Learning AWS; no experience with deployments.",
                    "SKILLS",
                    "C++",
                ]
            ]
        ),
        "resume.pdf",
    )
    options = AnalysisOptions(job_description="Required: Java, AWS, C, C++, JavaScript")
    result = analyze_jd(document, analyze_document(document, options), options)
    matches = {m.skill: m.status for m in result.matches}
    assert matches["Java"] == "missing" and matches["C"] == "missing"
    assert (
        matches["C++"] == "present_weak"
        and matches["JavaScript"] == "present_evidenced"
    )
    assert matches["AWS"] == "insufficient"


def test_overlapping_work_ranges_not_double_counted(make_pdf):
    document = parse_pdf(
        make_pdf(
            [
                [
                    "EXPERIENCE",
                    "Engineer | A | Jan 2020 - Dec 2021",
                    "Engineer | B | Jan 2021 - Dec 2022",
                ]
            ]
        ),
        "resume.pdf",
    )
    options = AnalysisOptions(
        experience_level="2–5 years",
        job_description="Engineer\nRequired: Python\n4 years of professional experience",
    )
    result = analyze_jd(document, analyze_document(document, options), options)
    assert next(s.value for s in result.scores if s.key == "experience") == 75


def test_scores_are_bounded_and_missing_rubrics_not_invented(example):
    document, analysis, options = example
    checked = VerifiedAnalysis(deterministic_findings=analysis.findings)
    jd = analyze_jd(*example)
    report = build_scores(document, analysis, checked, jd)
    cards = {c.key: c for c in report.cards}
    assert cards["impact"].value is None and cards["technical_depth"].value is None
    assert report.provisional and report.assessed_weight < 100
    assert all(c.value is None or 0 <= c.value <= 100 for c in report.cards)
    available = [c for c in report.cards if c.key != "overall" and c.value is not None]
    assert cards["overall"].value == round(
        sum(c.value * WEIGHTS[c.key] for c in available)
        / sum(WEIGHTS[c.key] for c in available)
    )


def sample(**changes):
    value = dict(
        dimension="impact",
        level=3,
        confidence=0.9,
        quote=QUOTE,
        rationale="The passage identifies a concrete tool and its intended audience; the outcome remains limited.",
    )
    value.update(changes)
    return AIRubric(**value)


def test_rubric_must_pass_existing_truth_check(example):
    accepted = verify_rubric([sample()], *example)
    assert len(accepted) == 1 and accepted[0].quote == QUOTE
    assert accepted[0].verification_status == "INTERPRETATION"
    checked = VerifiedAnalysis(
        deterministic_findings=example[1].findings, rubric=accepted
    )
    report = build_scores(example[0], example[1], checked, analyze_jd(*example))
    assert next(c.value for c in report.cards if c.key == "impact") == 75


@pytest.mark.parametrize(
    "changes",
    [
        dict(quote="Invented a machine that is absent from this resume."),
        dict(rationale="This improved performance by 40%."),
        dict(rationale="Python is missing."),
        dict(rationale="The candidate is lying."),
        dict(
            quote="Expected Graduation: 2027",
            rationale="This future graduation is impossible.",
        ),
        dict(confidence=0.3),
        dict(
            dimension="credibility",
            rationale="Cannot independently verify this project result.",
        ),
    ],
)
def test_unverified_rubric_never_affects_scores(example, changes):
    assert not verify_rubric([sample(**changes)], *example)


def test_duplicate_rubric_cannot_inflate_weights(example):
    accepted = verify_rubric([sample(), sample(level=4)], *example)
    assert len(accepted) == 1 and accepted[0].level == 3


def test_new_rubric_goes_through_pipeline(example):
    provider = MockProvider(
        [json.dumps({"findings": [], "rubric": [sample().model_dump()]})]
    )
    checked, status = asyncio.run(run_verified_ai(*example, provider))
    assert status.state == "complete" and checked.rubric[0].level == 3
    assert len(provider.calls) == 1


def test_tone_does_not_change_backend_scores_or_jd(example):
    document, analysis, options = example
    checked = VerifiedAnalysis(deterministic_findings=analysis.findings)
    values = []
    for tone in ["Constructive", "Brutal", "Nuclear 💀"]:
        result = analyze_jd(
            document, analysis, options.model_copy(update={"roast_mode": tone})
        )
        values.append(
            (
                result.model_dump(),
                build_scores(document, analysis, checked, result).model_dump(),
            )
        )
    assert values[0] == values[1] == values[2]


def test_api_returns_scores_jd_and_no_debug_metadata(client, make_pdf):
    pdf = make_pdf([["PROJECTS", "- " + QUOTE, "SKILLS", "Python, SQL"]])
    response = client.post(
        "/api/resumes/analyze",
        files={"file": ("resume.pdf", pdf, "application/pdf")},
        data={"job_description": JD},
    )
    assert response.status_code == 200
    data = response.json()
    assert len(data["scores"]["cards"]) == 7 and data["jd_match"]["provided"]
    assert "discarded_findings" not in data["verified_analysis"]
    assert any(f["bounding_box"] for f in data["jd_match"]["findings"])


def test_present_work_range_uses_current_month_without_counting_education(make_pdf):
    from datetime import date

    today = date.today()
    doc = parse_pdf(
        make_pdf(
            [
                [
                    "EDUCATION",
                    "Expected Graduation: 2027",
                    "EXPERIENCE",
                    f"Engineer | Example | Jan {today.year-1} - Present",
                ]
            ]
        ),
        "resume.pdf",
    )
    options = AnalysisOptions(
        job_description="Required: Python\n2 years of professional experience"
    )
    jd = analyze_jd(doc, analyze_document(doc, options), options)
    months = 12 + today.month
    assert next(s.value for s in jd.scores if s.key == "experience") == round(
        min(100, months / 24 * 100)
    )


def test_multiple_date_findings_keep_unique_click_targets(client, make_pdf):
    data = make_pdf(
        [
            ["EXPERIENCE", "Engineer | A | Jan 2025 - Jan 2024"],
            ["EXPERIENCE", "Engineer | B | Jan 2023 - Jan 2022"],
        ]
    )
    response = client.post(
        "/api/resumes/analyze", files={"file": ("resume.pdf", data, "application/pdf")}
    )
    assert response.status_code == 200
    findings = [
        f
        for f in response.json()["verified_analysis"]["deterministic_findings"]
        if f["category"] == "dates"
    ]
    assert len(findings) == 2 and len({f["id"] for f in findings}) == 2
    assert {f["page_number"] for f in findings} == {1, 2}
