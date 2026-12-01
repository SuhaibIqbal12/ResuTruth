import pytest
from app.pdf_parser import parse_pdf
from app.analysis.rules import analyze_document
from app.models import AnalysisOptions, ResumeDocument, ResumePage, ResumeTextBlock


def analyze(make_pdf, lines, **options):
    return analyze_document(
        parse_pdf(make_pdf([lines]), "resume.pdf"), AnalysisOptions(**options)
    )


@pytest.mark.parametrize(
    "education",
    [
        "Expected Graduation: 2027",
        "Expected Graduation: May 2027",
        "B.Tech 2023 - 2027",
        "Anticipated graduation May 2035",
    ],
)
def test_student_future_graduation_never_flagged(make_pdf, education):
    result = analyze(
        make_pdf,
        [
            "Alex Morgan",
            "EDUCATION",
            education,
            "PROJECTS",
            "Resume Checker",
            "- Built a PDF extraction application.",
        ],
    )
    assert "education" in result.metrics.detected_sections
    assert not [f for f in result.findings if f.category == "dates"]
    assert result.dates


def test_experienced_candidate(make_pdf):
    result = analyze(
        make_pdf,
        [
            "Alex Morgan",
            "alex@example.com | +91 9876543210",
            "PROFESSIONAL EXPERIENCE",
            "Backend Engineer | Example Co | Jan 2020 - Dec 2023",
            "- Built 12 REST APIs for internal tools.",
            "Senior Engineer | Other Co | Jan 2024 - Present",
            "- Designed 4 services for reporting.",
            "TECHNICAL SKILLS",
            "Languages: Python, Java",
            "Tools: Docker, Git",
        ],
    )
    assert result.metrics.experience_entry_count == 2
    assert result.metrics.skill_count == 4
    assert result.contacts.emails == ["alex@example.com"]
    assert result.contacts.phones
    assert len(result.dates) == 2
    assert not [f for f in result.findings if f.category == "dates"]


def test_missing_github_is_optional(make_pdf):
    result = analyze(
        make_pdf, ["Alex Morgan", "alex@example.com", "SKILLS", "Python, SQL"]
    )
    finding = next(
        f for f in result.findings if f.id.startswith("contact.missing.github")
    )
    assert finding.severity == "info"
    assert finding.requires_user_verification


def test_unit_bearing_metrics_not_years_or_versions(make_pdf):
    result = analyze(
        make_pdf,
        [
            "EXPERIENCE",
            "Engineer",
            "- Built 12 APIs for internal teams.",
            "- Reduced latency by 25% in a benchmark.",
            "- Used Python 3.11 for an application in 2025.",
            "- Delivered a reporting dashboard.",
        ],
    )
    assert result.metrics.bullet_count == 4
    assert result.metrics.quantified_bullet_count == 2
    assert result.metrics.quantified_bullet_ratio == 0.5
    assert not any(
        f.severity == "strength"
        for f in result.findings
        if f.category == "quantification"
    )


def test_no_metrics_is_observation_not_semantic_judgment(make_pdf):
    result = analyze(
        make_pdf,
        [
            "PROJECTS",
            "API Service",
            "- Built a customer support API.",
            "- Documented the endpoints for maintainers.",
        ],
    )
    assert result.metrics.quantified_bullet_ratio == 0
    finding = next(f for f in result.findings if f.category == "quantification")
    assert finding.severity == "info"
    assert "Do not invent" in finding.suggestion


def test_two_pages_no_automatic_length_penalty(make_pdf):
    document = parse_pdf(
        make_pdf(
            [
                ["Alex", "EXPERIENCE", "Engineer", "- Built a service."],
                ["PROJECTS", "Tool", "- Created an API."],
            ]
        ),
        "resume.pdf",
    )
    result = analyze_document(document)
    assert result.metrics.page_count == 2
    assert not any(f.id.startswith("format.pages") for f in result.findings)
    assert result.metrics.project_count == 1


def test_repeated_action_verbs_threshold(make_pdf):
    result = analyze(
        make_pdf,
        [
            "EXPERIENCE",
            "Engineer",
            *[f"- Built a distinct module for subsystem {i}." for i in range(4)],
        ],
    )
    assert len([f for f in result.findings if f.category == "action_verbs"]) == 1
    result = analyze(
        make_pdf,
        [
            "EXPERIENCE",
            "Engineer",
            "- Built an API.",
            "- Built a dashboard.",
            "- Designed an interface.",
        ],
    )
    assert not any(f.category == "action_verbs" for f in result.findings)


def test_reversed_ranges_have_grounded_evidence(make_pdf):
    result = analyze(
        make_pdf, ["EXPERIENCE", "Engineer | Aug 2025 - Jun 2025", "- Built an API."]
    )
    finding = next(f for f in result.findings if f.category == "dates")
    assert finding.finding_type == "DETERMINISTIC"
    assert finding.verification_status == "VERIFIED"
    assert "Aug 2025" in finding.quote
    assert finding.page_number == 1 and finding.bounding_box


def test_same_year_without_months_not_negative(make_pdf):
    result = analyze(
        make_pdf, ["EXPERIENCE", "Engineer | 2025 - 2025", "- Built an API."]
    )
    assert not any(f.category == "dates" for f in result.findings)


def test_links_validate_host_and_deduplicate(make_pdf):
    result = analyze(
        make_pdf,
        [
            "Alex",
            "github.com/alex",
            "https://github.com/alex",
            "https://linkedin.com/in/alex",
            "https://alex.dev",
            "https://github.com.evil.example/x",
        ],
    )
    assert len(result.contacts.github) == 1
    assert result.contacts.linkedin == ["https://linkedin.com/in/alex"]
    assert "https://alex.dev" in result.contacts.portfolio_urls
    assert "https://github.com.evil.example/x" not in result.contacts.github


def test_inline_skills_empty_heading_and_aliases(make_pdf):
    result = analyze(
        make_pdf,
        [
            "PROFILE",
            "Backend developer",
            "Skills: Python, SQL, Docker",
            "CERTIFICATES",
            "AWARDS",
            "Hackathon winner",
        ],
    )
    assert result.metrics.skill_count == 3
    assert "summary" in result.metrics.detected_sections
    assert "achievements" in result.metrics.detected_sections
    assert any(
        f.id.startswith("format.empty_section") and f.requires_user_verification
        for f in result.findings
    )


def test_exact_repetition_and_unique_ids(make_pdf):
    bullet = "- Built a customer support application using Python and FastAPI."
    result = analyze(
        make_pdf, ["PROJECTS", "Project One", bullet, "Project Two", bullet]
    )
    assert result.metrics.project_count == 2
    assert any(f.category == "repetition" for f in result.findings)
    assert len({f.id for f in result.findings}) == len(result.findings)
    for f in result.findings:
        assert f.finding_type == "DETERMINISTIC"
        assert not f.quote or f.page_number


def test_tone_role_jd_do_not_change_deterministic_findings(make_pdf):
    document = parse_pdf(
        make_pdf(
            [
                [
                    "EDUCATION",
                    "Expected graduation: May 2027",
                    "PROJECTS",
                    "API",
                    "- Built a dashboard.",
                ]
            ]
        ),
        "resume.pdf",
    )
    a = analyze_document(document, AnalysisOptions(roast_mode="Constructive"))
    b = analyze_document(
        document,
        AnalysisOptions(
            roast_mode="Nuclear 💀",
            target_role="DevOps Engineer",
            job_description="AWS required",
        ),
    )
    assert a == b


def test_density_and_long_paragraph_rules_use_measured_evidence():
    text = " ".join(["word"] * 850)
    block = ResumeTextBlock(
        id="p1-b1",
        text=text,
        page_number=1,
        x0=10,
        y0=10,
        x1=500,
        y1=800,
        page_width=595,
        page_height=842,
    )
    document = ResumeDocument(
        page_count=1,
        full_text=text,
        pages=[
            ResumePage(page_number=1, width=595, height=842, text=text, blocks=[block])
        ],
    )
    result = analyze_document(document)
    assert any(f.id.startswith("format.density") for f in result.findings)
    assert any(f.id.startswith("format.paragraph") for f in result.findings)
    assert result.metrics.word_count == 850


def test_very_long_bullet(make_pdf):
    result = analyze(
        make_pdf, ["PROJECTS", "Tool", "- Built " + " ".join(["word"] * 51)]
    )
    assert any(f.id.startswith("format.long_bullet") for f in result.findings)


def test_heading_and_body_inside_same_pdf_block():
    text = "SKILLS\nPython, SQL\nEDUCATION\nExpected Graduation: 2027"
    block = ResumeTextBlock(
        id="p1-b0",
        text=text,
        page_number=1,
        x0=20,
        y0=20,
        x1=400,
        y1=200,
        page_width=595,
        page_height=842,
    )
    document = ResumeDocument(
        page_count=1,
        full_text=text,
        pages=[
            ResumePage(page_number=1, width=595, height=842, text=text, blocks=[block])
        ],
    )
    result = analyze_document(document)
    assert result.metrics.skill_count == 2
    assert "education" in result.metrics.detected_sections
    assert not [f for f in result.findings if f.category == "dates"]
