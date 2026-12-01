import asyncio
from pydantic import ValidationError
from ..models import ResumeDocument, DeterministicAnalysis, AnalysisOptions
from .input import build_ai_input
from .providers import ResumeAIProvider
from .schemas import AIOutput, AIStatus, VerifiedAnalysis
from .verifier import verify_ai_findings
from .rubric_verifier import verify_rubric
from .evidence import normalize
from .schemas import AIFinding
from ..privacy import INSTRUCTION

MAX_OUTPUT_CHARS = 64000
UNAVAILABLE_WARNING = "AI interpretation is temporarily unavailable. Your deterministic resume checks are still available."
CORRECTION = "The previous output failed JSON/schema validation. Return a single JSON object with findings and rubric arrays and the exact finding fields/enums in the schema. Use real JSON types (confidence number, requires_user_verification boolean). No markdown, no extra fields, and no more than 20 findings."


async def run_verified_ai(
    document: ResumeDocument,
    analysis: DeterministicAnalysis,
    options: AnalysisOptions,
    provider: ResumeAIProvider | None,
    timeout: float = 20,
) -> tuple[VerifiedAnalysis, AIStatus]:
    fallback = VerifiedAnalysis(deterministic_findings=list(analysis.findings))
    if provider is None:
        return fallback, AIStatus(
            state="not_configured",
            warning="AI analysis is not configured. Deterministic results are available.",
        )
    try:
        payload = build_ai_input(document, analysis, options)
        for attempt in range(2):
            raw = await asyncio.wait_for(
                provider.analyze_resume(payload, CORRECTION if attempt else None),
                timeout=timeout,
            )
            try:
                if not isinstance(raw, str) or len(raw) > MAX_OUTPUT_CHARS:
                    raise ValueError("Invalid response size or type")
                output = AIOutput.model_validate_json(raw)
            except (ValidationError, ValueError):
                if attempt == 0:
                    continue
                return fallback, AIStatus(
                    state="unavailable",
                    warning=UNAVAILABLE_WARNING,
                    input_truncated=payload["input_truncated"],
                )
            had_output = bool(
                output.findings or output.rubric or output.jd_interpretations
            )
            # Embedded instruction text cannot itself serve as analysis evidence.
            output.findings = [
                f for f in output.findings if not INSTRUCTION.search(f.quote)
            ]
            output.rubric = [
                r for r in output.rubric if not INSTRUCTION.search(r.quote)
            ]
            output.jd_interpretations = [
                j
                for j in output.jd_interpretations
                if not INSTRUCTION.search(j.resume_quote + " " + j.jd_quote)
            ]
            verified = await asyncio.to_thread(
                verify_ai_findings, output, document, analysis, options
            )
            # Reuse Truth Check for each semantic relationship and additionally require its JD quote.
            for item in output.jd_interpretations:
                if not options.job_description or normalize(
                    item.jd_quote
                ) not in normalize(options.job_description):
                    continue
                candidate = AIFinding(
                    category="role_alignment",
                    title="Possible JD responsibility alignment",
                    severity="info",
                    confidence=0.65,
                    quote=item.resume_quote,
                    explanation=f"AI interpretation: the quoted resume example has a {item.relationship} relationship to this JD passage: {item.jd_quote}",
                    why_it_matters="A semantic relationship is an interpretation, not independent proof of proficiency.",
                    suggestion="Prepare to explain the real connection and your own contribution; do not claim experience you do not have.",
                    requires_user_verification=False,
                )
                checked = verify_ai_findings(
                    AIOutput(findings=[candidate]), document, analysis, options
                )
                for note in checked.ai_findings:
                    note.id = f"jd-semantic-{len(verified.jd_notes)}"
                    note.category = "jd_match"
                    verified.jd_notes.append(note)
            verified.rubric = verify_rubric(output.rubric, document, analysis, options)
            filtered = had_output and not (
                verified.ai_findings or verified.rubric or verified.jd_notes
            )
            return verified, AIStatus(
                state="filtered" if filtered else "complete",
                warning=(
                    "No AI feedback passed Truth Check. Deterministic results are available."
                    if filtered
                    else None
                ),
                input_truncated=payload["input_truncated"],
            )
    except Exception:
        # Includes timeouts, provider errors and verifier errors. Never fall back to raw AI.
        return fallback, AIStatus(
            state="unavailable",
            warning=UNAVAILABLE_WARNING,
        )
    return fallback, AIStatus(
        state="unavailable",
        warning=UNAVAILABLE_WARNING,
    )
