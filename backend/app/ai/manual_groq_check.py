"""Optional live smoke check. Not imported or collected by pytest."""

import argparse
import asyncio
import json
from pathlib import Path
import pymupdf
from ..config import get_settings
from ..models import AnalysisOptions
from ..pdf_parser import parse_pdf
from ..analysis.rules import analyze_document
from .groq import GroqProvider, GroqProviderError
from .service import run_verified_ai


def main():
    parser = argparse.ArgumentParser(
        description="Optional live Groq check using a synthetic resume. Consumes API quota."
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Explicitly authorize live Groq requests (maximum two with schema correction).",
    )
    parser.add_argument(
        "--pdf", type=Path,
        help="Optional local resume PDF. Its selected extracted text is sent to Groq; the raw PDF is not sent.",
    )
    args = parser.parse_args()
    if not args.live:
        parser.error("Pass --live to run this optional integration check.")
    settings = get_settings()
    if (
        not settings.groq_api_key
        or not settings.groq_api_key.get_secret_value().strip()
    ):
        parser.error("Set GROQ_API_KEY in backend/.env before running this check.")
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text(
            (40, 40),
            "EDUCATION\nExpected Graduation: 2027\n\nPROJECTS\nReporting tool\n- Built REST APIs using Python for internal reporting.\n\nSKILLS\nPython, SQL",
            fontsize=11,
        )
        document = parse_pdf(pdf.tobytes(), "synthetic.pdf")
    if args.pdf:
        try:
            # Bound reads before parsing; do not load an arbitrarily large file.
            with args.pdf.open("rb") as source:
                data = source.read(10 * 1024 * 1024 + 1)
            document = parse_pdf(data, args.pdf.name)
        except Exception:
            parser.error("Cannot read this PDF. Check that it is a text-based, unlocked PDF under 10 MB.")
    options = AnalysisOptions()
    analysis = analyze_document(document, options)
    provider = DiagnosticGroqProvider(
        settings.groq_api_key.get_secret_value(),
        settings.groq_model,
        settings.ai_timeout_seconds,
        settings.groq_max_output_tokens,
    )
    result, status = asyncio.run(
        run_verified_ai(
            document, analysis, options, provider, settings.ai_timeout_seconds
        )
    )
    print(
        json.dumps(
            {
                "model": settings.groq_model,
                "ai_status": status.state,
                "warning": status.warning,
                "deterministic_findings": len(result.deterministic_findings),
                "truth_checked_ai_findings": len(result.ai_findings),
                "roast_produced": bool(result.ai_findings),
                "failure_code": provider.failure_code,
                "next_step": next_step(status.state, provider.failure_code),
            }
        )
    )
    return 0 if status.state == "complete" else 1


class DiagnosticGroqProvider(GroqProvider):
    """Record only a safe error code for this explicitly invoked manual command."""

    failure_code: str | None = None

    async def analyze_resume(self, payload, corrective_schema_prompt=None):
        try:
            return await super().analyze_resume(payload, corrective_schema_prompt)
        except GroqProviderError as error:
            self.failure_code = error.code
            raise


def next_step(state: str, code: str | None) -> str:
    if state == "complete":
        return "Live Groq request and Truth Check completed. Review the finding count; zero means no AI finding was returned."
    if state == "filtered":
        return "Groq replied, but its feedback did not pass Truth Check. Deterministic checks remain available."
    return {
        "authentication": "Check GROQ_API_KEY in backend/.env, then restart the backend. Do not share the key.",
        "missing_key": "Set GROQ_API_KEY in backend/.env, then restart the backend.",
        "rate_limit": "Groq rate limit reached. Wait before trying manually again; no automatic retry was made.",
        "timeout": "Groq timed out. Check your connection and try manually later.",
        "model_or_request_unavailable": "Check GROQ_MODEL and whether that model supports the requested Responses API and structured output.",
        "provider_outage": "Check your connection and Groq availability, then try manually later.",
    }.get(code, "The request timed out or its output was unusable. Deterministic checks remain available. Try manually later.")


if __name__ == "__main__":
    raise SystemExit(main())
