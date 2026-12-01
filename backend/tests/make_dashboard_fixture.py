"""Generate synthetic browser fixtures through the real API + explicitly mocked AI."""

import json
import sys
from pathlib import Path
import pymupdf
import os
os.environ["RAZORPAY_ENABLED"] = "false"
from fastapi.testclient import TestClient
from app.main import app
from app.auth import get_current_user
from app.ai.providers import get_ai_provider, MockProvider

quote = "Built a reporting API using Python and PostgreSQL for student teams."
other = "Designed a batch import pipeline with validation and error reporting."
with pymupdf.open() as pdf:
    for index in range(2):
        p = pdf.new_page(width=595, height=842)
        p.draw_line((42, 100), (553, 100), color=(0.15, 0.25, 0.35), width=0.8)
        p.insert_text(
            (42, 48),
            "ALEX MORGAN",
            fontname="hebo",
            fontsize=23,
            color=(0.08, 0.16, 0.22),
        )
        p.insert_text(
            (42, 70),
            "SOFTWARE ENGINEER / SYNTHETIC TEST RESUME",
            fontsize=9,
            color=(0.3, 0.4, 0.5),
        )
        p.insert_text(
            (42, 90),
            "alex@example.com  |  +91 9876543210  |  github.com/example",
            fontsize=9,
        )
        lines = (
            [
                "PROFILE",
                "Student building practical tools with clear, testable code.",
                "EDUCATION",
                "B.Tech Computer Science | Expected Graduation: May 2027",
                "TECHNICAL SKILLS",
                "Python, PostgreSQL, SQL, Git, Docker",
                "PROJECTS",
                "Reporting Service | Python, PostgreSQL",
                "- " + quote,
                "- Implemented request validation and documented error handling.",
                "Data Import Tool",
                "- " + other,
            ]
            if index == 0
            else [
                "EXPERIENCE",
                "Software Intern | Example Organization | Jan 2025 - Jan 2024",
                "- Developed a Python reporting workflow for internal data review.",
                "- Tested SQL transformations and documented edge cases.",
                "PROJECTS",
                "Service Dashboard",
                "- Created a React interface for reviewing pipeline job status.",
                "- Integrated error reporting and a repeatable local test setup.",
            ]
        )
        y = 130
        for line in lines:
            heading = line in [
                "PROFILE",
                "EDUCATION",
                "TECHNICAL SKILLS",
                "PROJECTS",
                "EXPERIENCE",
            ]
            p.insert_text(
                (42, y),
                line,
                fontname="hebo" if heading else "helv",
                fontsize=10 if heading else 9.4,
                color=(0.1, 0.25, 0.37) if heading else (0.15, 0.17, 0.18),
            )
            y += 34 if heading else 27
        p.insert_text(
            (42, 795),
            f"SYNTHETIC RESUME FOR AUTOMATED TESTING  /  PAGE {index+1}",
            fontsize=8,
            color=(0.5, 0.5, 0.5),
        )
    data = pdf.tobytes()
fields = dict(
    severity="improvement",
    confidence=0.9,
    quote=quote,
    category="impact",
    title="The delivery is clear; the outcome needs context",
    explanation="The passage identifies the tool and audience, but gives limited evidence of the outcome.",
    why_it_matters="A real outcome would make this contribution easier to evaluate.",
    suggestion="Describe the observed result using [real metric] only if verified.",
    requires_user_verification=False,
)
rubric = [
    dict(
        dimension=d,
        level=level,
        confidence=0.9,
        quote=quote,
        rationale="This passage identifies a concrete method and audience; there is limited outcome context.",
    )
    for d, level in [
        ("clarity", 3),
        ("impact", 2),
        ("technical_depth", 2),
        ("role_alignment", 3),
    ]
]
app.app.dependency_overrides[get_current_user] = lambda: None
provider = MockProvider([json.dumps({"findings": [fields], "rubric": rubric})])
app.app.dependency_overrides[get_ai_provider] = lambda: provider
with TestClient(app) as client:
    result = client.post(
        "/api/resumes/analyze",
        files={"file": ("synthetic-resume.pdf", data, "application/pdf")},
        data={
            "target_role": "Backend Engineer",
            "job_description": "Backend Engineer\nRequired: Python, SQL, AWS\nPreferred: Docker\nResponsibilities\nBuild reliable REST APIs and document system design.\n2 years of professional experience.",
        },
    )
    result.raise_for_status()
out = Path(__file__).resolve().parents[2] / "frontend/tests/fixtures"
out.mkdir(parents=True, exist_ok=True)
(out / "synthetic-resume.pdf").write_bytes(data)
(out / "analysis.json").write_text(json.dumps(result.json(), indent=2))
for variant in ("rotated", "cropped"):
    with pymupdf.open(stream=data, filetype="pdf") as pdf:
        if variant == "rotated":
            pdf[0].set_rotation(90)
        else:
            pdf[0].set_cropbox(pymupdf.Rect(20, 20, 575, 822))
        variant_data = pdf.tobytes()
    app.app.dependency_overrides[get_ai_provider] = lambda: MockProvider(
        [json.dumps({"findings": [fields], "rubric": rubric})]
    )
    with TestClient(app) as client:
        response = client.post(
            "/api/resumes/analyze",
            files={"file": (variant + ".pdf", variant_data, "application/pdf")},
            data={"job_description": "Required: Python, AWS, SQL"},
        )
        response.raise_for_status()
    (out / (variant + ".pdf")).write_bytes(variant_data)
    (out / (variant + ".json")).write_text(json.dumps(response.json(), indent=2))
print(
    "Generated synthetic fixtures through parser, rules, mocked AI, Truth Check, JD and scoring."
)
