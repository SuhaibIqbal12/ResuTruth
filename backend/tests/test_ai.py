import asyncio
import json
import httpx
import pytest
from app.pdf_parser import parse_pdf
from app.analysis.rules import analyze_document
from app.models import AnalysisOptions
from app.ai.schemas import AIOutput
from app.ai.verifier import verify_ai_findings
from app.ai.evidence import match_evidence, normalize
from app.ai.service import run_verified_ai
from app.ai.providers import (
    MockProvider,
    GeminiProvider,
    AIProviderError,
    get_ai_provider,
)
from app.ai.input import build_ai_input
from app.main import app

QUOTE = "Built 7 REST APIs using Python for internal reporting tools."


def finding(**changes):
    value = dict(
        category="impact",
        title="Outcome evidence is limited",
        severity="improvement",
        confidence=0.9,
        quote=QUOTE,
        explanation="The passage describes delivery but gives limited evidence of outcome.",
        why_it_matters="Outcome context can make the contribution easier to assess.",
        suggestion="Describe the verified outcome if available.",
        requires_user_verification=False,
    )
    value.update(changes)
    return value


@pytest.fixture
def resume(make_pdf):
    options = AnalysisOptions()
    document = parse_pdf(
        make_pdf(
            [
                [
                    "Alex Morgan",
                    "alex@example.com",
                    "https://github.com/alex",
                    "EDUCATION",
                    "Expected Graduation: 2027",
                    "PROJECTS",
                    "Reporting tool",
                    "- " + QUOTE,
                    "SKILLS",
                    "Python, SQL",
                ]
            ]
        ),
        "resume.pdf",
    )
    return document, analyze_document(document, options), options


def verify(resume, *items):
    return verify_ai_findings(
        AIOutput.model_validate({"findings": list(items)}), *resume
    )


def test_grounded_interpretation_preserves_deterministic_results(resume):
    result = verify(resume, finding())
    item = result.ai_findings[0]
    assert result.deterministic_findings == resume[1].findings
    assert item.finding_type == "AI_INTERPRETATION"
    assert item.verification_status == "INTERPRETATION"
    assert item.evidence_matched and item.evidence_match_score == 1
    assert item.page_number == 1 and item.bounding_box and item.evidence_block_ids


@pytest.mark.parametrize(
    "changes",
    [
        dict(title="GitHub profile is missing"),
        dict(title="Resume contains no metrics"),
        dict(title="Python is missing"),
        dict(quote="Invented a revolutionary quantum trading platform."),
        dict(
            quote="Expected Graduation: 2027",
            title="Graduation date is impossible because it is in the future",
        ),
        dict(explanation="This demonstrates a 40% performance improvement."),
        dict(title="This project is fake"),
        dict(title="The candidate is lying"),
        dict(title="Recruiters will reject this candidate"),
        dict(title="No professional work experience"),
    ],
)
def test_adversarial_findings_rejected(resume, changes):
    result = verify(resume, finding(**changes))
    assert not result.ai_findings
    assert len(result.discarded_findings) == 1
    assert "discarded_findings" not in result.model_dump()
    assert "discarded_findings" not in result.model_dump_json()


@pytest.mark.parametrize(
    "suggestion",
    [
        "Reduced latency by 40%.",
        "Saved $5000 annually.",
        "Improved performance by forty percent.",
    ],
)
def test_numeric_suggestions_become_placeholders(resume, suggestion):
    item = verify(resume, finding(suggestion=suggestion)).ai_findings[0]
    assert "[verified " in item.suggestion
    assert (
        "40" not in item.suggestion
        and "5000" not in item.suggestion
        and "forty" not in item.suggestion
    )


def test_credibility_needs_user_verification(resume):
    result = verify(resume, finding(category="credibility"))
    assert result.ai_findings[0].verification_status == "NEEDS_USER_VERIFICATION"
    assert result.ai_findings[0].requires_user_verification


@pytest.mark.parametrize(
    "quote",
    [
        QUOTE.upper(),
        "  Built  7 REST APIs using Python for internal reporting tools. ",
        QUOTE.replace("reporting", "reportign"),
    ],
)
def test_evidence_normalization_and_cautious_fuzzy(resume, quote):
    match = match_evidence(quote, resume[0])
    assert match.matched and match.score >= 0.94
    assert match.quote == QUOTE


@pytest.mark.parametrize(
    "quote",
    [
        QUOTE.replace("7", "9"),
        QUOTE.replace("Python", "Java"),
        "Built useful software.",
        "Did not " + QUOTE,
    ],
)
def test_evidence_rejects_changed_facts(resume, quote):
    assert not match_evidence(quote, resume[0]).matched


def test_normalizes_extraction_artifacts():
    assert normalize("• Devel-\noped   APIs") == normalize("developed APIs")


def test_retry_schema_once(resume):
    provider = MockProvider(["not json", json.dumps({"findings": [finding()]})])
    result, status = asyncio.run(run_verified_ai(*resume, provider))
    assert status.state == "complete" and result.ai_findings
    assert len(provider.calls) == 2 and provider.calls[1]["correction"]


@pytest.mark.parametrize(
    "responses", [["bad", "bad"], [RuntimeError("private-provider-data")]]
)
def test_fallback_keeps_deterministic_data(resume, responses):
    provider = MockProvider(responses)
    result, status = asyncio.run(run_verified_ai(*resume, provider))
    assert status.state == "unavailable" and not result.ai_findings
    assert result.deterministic_findings == resume[1].findings
    assert "private-provider-data" not in status.model_dump_json()


def test_timeout(resume):
    class Slow:
        async def analyze_resume(self, *args):
            await asyncio.sleep(1)

    result, status = asyncio.run(run_verified_ai(*resume, Slow(), timeout=0.01))
    assert status.state == "unavailable" and result.deterministic_findings


def test_missing_provider(resume):
    result, status = asyncio.run(run_verified_ai(*resume, None))
    assert status.state == "not_configured" and result.deterministic_findings


def test_input_minimization(resume):
    payload = build_ai_input(*resume)
    serialized = json.dumps(payload)
    assert "alex@example.com" not in serialized and "github.com/alex" not in serialized
    assert "resume.pdf" not in serialized and "x0" not in serialized
    assert payload["contact_presence"]["github"]
    assert payload["target_role"] == resume[2].target_role


def test_gemini_transport_is_mocked_and_key_is_server_header():
    def handle(request):
        assert request.headers["x-goog-api-key"] == "test-secret"
        assert "test-secret" not in str(request.url)
        body = json.loads(request.content)
        assert (
            body["generationConfig"]["responseFormat"]["text"]["mimeType"]
            == "application/json"
        )
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "finishReason": "STOP",
                        "content": {
                            "parts": [
                                {"text": "private reasoning", "thought": True},
                                {"text": '{"findings": []}'},
                            ]
                        },
                    }
                ]
            },
        )

    provider = GeminiProvider(
        "test-secret", "test-model", transport=httpx.MockTransport(handle)
    )
    assert asyncio.run(provider.analyze_resume({})) == '{"findings": []}'


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(403, text="private-secret"),
        httpx.Response(200, json={"candidates": []}),
        httpx.Response(200, json={"candidates": [{"finishReason": "SAFETY"}]}),
        httpx.Response(200, content=b"x" * 270000),
    ],
)
def test_gemini_failure_is_safe(response):
    provider = GeminiProvider(
        "secret", "test-model", transport=httpx.MockTransport(lambda request: response)
    )
    with pytest.raises(AIProviderError) as exc:
        asyncio.run(provider.analyze_resume({}))
    assert "private-secret" not in str(exc.value)


def test_api_exposes_only_truth_checked_results(client, make_pdf):
    provider = MockProvider(
        [json.dumps({"findings": [finding(), finding(title="GitHub missing")]})]
    )
    app.app.dependency_overrides[get_ai_provider] = lambda: provider
    response = client.post(
        "/api/resumes/analyze",
        files={
            "file": (
                "resume.pdf",
                make_pdf([["https://github.com/alex", "PROJECTS", "- " + QUOTE]]),
                "application/pdf",
            )
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["ai_enabled"] and len(data["verified_analysis"]["ai_findings"]) == 1
    assert "discarded_findings" not in data["verified_analysis"]
    assert "GitHub missing" not in response.text


def test_cross_block_and_second_page_geometry(make_pdf):
    document = parse_pdf(
        make_pdf(
            [
                ["First page"],
                [
                    "Built a reporting service",
                    "using Python and SQL for internal tools.",
                ],
            ]
        ),
        "resume.pdf",
    )
    match = match_evidence(
        "Built a reporting service using Python and SQL for internal tools.", document
    )
    assert match.matched and match.method == "exact_document"
    assert match.block.page_number == 2 and len(match.block_ids) == 2


def test_spacing_match(resume):
    match = match_evidence(QUOTE.replace("reporting", "report ing"), resume[0])
    assert match.matched and match.method == "spacing_block"


def test_strict_schema_invalid_types_and_unknown_fields(resume):
    for changes in [
        dict(confidence="high"),
        dict(requires_user_verification="false"),
        dict(verification_status="VERIFIED"),
    ]:
        provider = MockProvider([json.dumps({"findings": [finding(**changes)]})] * 2)
        result, status = asyncio.run(run_verified_ai(*resume, provider))
        assert status.state == "unavailable" and not result.ai_findings
        assert len(provider.calls) == 2


def test_fully_filtered_output_has_clear_warning(resume):
    provider = MockProvider(
        [json.dumps({"findings": [finding(title="GitHub missing")]})]
    )
    result, status = asyncio.run(run_verified_ai(*resume, provider))
    assert status.state == "filtered" and status.warning and not result.ai_findings


def test_verifier_failure_never_returns_raw_ai(resume, monkeypatch):
    def fail(*args):
        raise RuntimeError("private evidence")

    monkeypatch.setattr("app.ai.service.verify_ai_findings", fail)
    provider = MockProvider([json.dumps({"findings": [finding()]})])
    result, status = asyncio.run(run_verified_ai(*resume, provider))
    assert status.state == "unavailable" and not result.ai_findings
    assert "private evidence" not in status.model_dump_json()


def test_provider_factory_never_automatically_uses_mock(monkeypatch):
    from app.config import Settings

    monkeypatch.setattr(
        "app.ai.providers.get_settings",
        lambda: Settings(_env_file=None, gemini_api_key=""),
    )
    assert get_ai_provider() is None
    monkeypatch.setattr(
        "app.ai.providers.get_settings",
        lambda: Settings(
            _env_file=None, gemini_api_key="test-key", ai_provider="gemini"
        ),
    )
    assert isinstance(get_ai_provider(), GeminiProvider)


def test_large_input_is_bounded_and_declared(resume):
    document, analysis, options = resume
    analysis = analysis.model_copy(deep=True)
    analysis.sections[-1].text = "Python " * 12000
    options = options.model_copy(update={"job_description": "role " * 3000})
    payload = build_ai_input(document, analysis, options)
    assert payload["input_truncated"]
    assert sum(len(s["text"]) for s in payload["resume_sections"]) <= 60000
    assert len(payload["job_description"]) <= 12000
