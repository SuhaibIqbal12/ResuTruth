from contextlib import asynccontextmanager
import asyncio
import hashlib
import json
from uuid import UUID
from fastapi import FastAPI, Request, Response, Depends
from starlette.concurrency import run_in_threadpool
from .uploads import read_upload
from .pdf_runtime import analyze_pdf
from .responses import AnalysisResponse
from .auth import get_current_user, User
from .usage import get_usage_store, UsageStore, until_disconnect
from .plans import PLANS
from .errors import ApplicationError
from .recruiter import build_recruiter_view
from .billing.routes import router as billing_router
from .history.routes import router as history_router
from .privacy import SafeErrorBoundary, configure_private_logging
from .retention import retention_loop
from .billing.service import public_billing_config, worker_loop
from .ai.providers import get_ai_provider, ResumeAIProvider
from .ai.service import run_verified_ai
from .jd import analyze_jd
from .scoring import build_scores
from pydantic import BaseModel
from starlette.middleware.cors import CORSMiddleware
from .config import get_settings
from .errors import register_error_handlers

settings = get_settings()
configure_private_logging()


@asynccontextmanager
async def lifespan(app):
    if settings.environment in {"staging", "production"}:
        try:
            release = await UsageStore(settings).rpc("resutruth_release_check", {})
            if not isinstance(release, dict) or release.get("schema_version") != 4:
                raise ValueError("schema version mismatch")
        except Exception:
            raise RuntimeError(
                "Database release check failed. Apply migrations 001–004 and verify backend Supabase configuration before starting hosted ResuTruth."
            ) from None
    worker = (
        asyncio.create_task(worker_loop())
        if public_billing_config()["enabled"]
        else None
    )
    retention = asyncio.create_task(retention_loop())
    try:
        yield
    finally:
        retention.cancel()
        await asyncio.gather(retention, return_exceptions=True)
        if worker:
            worker.cancel()
            await asyncio.gather(worker, return_exceptions=True)


app = FastAPI(title=settings.app_name, version="0.14.0", lifespan=lifespan)
app.include_router(billing_router)
app.include_router(history_router)
register_error_handlers(app)


class HealthResponse(BaseModel):
    status: str
    service: str


@app.get("/health", response_model=HealthResponse, tags=["health"])
def health() -> HealthResponse:
    return HealthResponse(status="ok", service=settings.app_name)


@app.post(
    "/api/resumes/analyze",
    response_model=AnalysisResponse,
    tags=["resumes"],
    summary="Extract a PDF, run deterministic checks, and verify optional AI findings",
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "multipart/form-data": {
                    "schema": {
                        "type": "object",
                        "required": ["file"],
                        "properties": {
                            "file": {"type": "string", "format": "binary"},
                            "target_role": {
                                "type": "string",
                                "default": "Software Engineer",
                            },
                            "experience_level": {
                                "type": "string",
                                "default": "Student / Fresher",
                            },
                            "job_description": {"type": "string", "maxLength": 20000},
                            "roast_mode": {"type": "string", "default": "Constructive"},
                        },
                    }
                }
            },
        }
    },
)
async def analyze_resume(
    request: Request,
    response: Response,
    provider: ResumeAIProvider | None = Depends(get_ai_provider),
    user: User | None = Depends(get_current_user),
    store: UsageStore = Depends(get_usage_store),
) -> AnalysisResponse:
    data, filename, content_type, options = await read_upload(request)
    key, reservation = None, None
    if user:
        try:
            key = UUID(request.headers.get("Idempotency-Key", ""))
        except ValueError:
            raise ApplicationError(
                "IDEMPOTENCY_REQUIRED",
                "A valid analysis ID is required. Refresh the app and retry.",
                422,
            )
        digest = hashlib.sha256(
            data + b"\0" + json.dumps(options.model_dump(), sort_keys=True).encode()
        ).hexdigest()
        reservation = await store.reserve(user, key, digest)
        if reservation["state"] == "replay":
            response.headers["Cache-Control"] = "no-store"
            return AnalysisResponse.model_validate(reservation["result"])
    try:
        result = await until_disconnect(
            request, build_analysis(data, filename, content_type, options, provider)
        )
        if await request.is_disconnected():
            raise ApplicationError(
                "ANALYSIS_CANCELLED", "Analysis cancelled. No usage was consumed.", 499
            )
        if user:
            usable = result.ai_status.state == "complete" and bool(
                result.verified_analysis.ai_findings or result.verified_analysis.rubric
            )
            result.usage = {
                "analysis_id": str(key),
                "counted": usable,
                "message": (
                    "One full analysis counted."
                    if usable
                    else "No credit used: full AI analysis was unavailable or did not pass Truth Check."
                ),
            }
            completion = await store.finish(
                user,
                key,
                reservation["lease"],
                usable,
                result.model_dump(mode="json"),
            )
            if completion["state"] not in ("complete", "released"):
                raise ApplicationError(
                    "ANALYSIS_EXPIRED",
                    "This processing slot expired. Retry the same analysis. No credit was used by this attempt.",
                    409,
                )
        else:
            result.usage = {
                "counted": False,
                "message": "Local development mode: sign-in and monthly usage limits are disabled.",
            }
        response.headers["Cache-Control"] = "no-store"
        return result
    except BaseException:
        if user and reservation:
            try:
                await asyncio.shield(
                    store.finish(user, key, reservation["lease"], False)
                )
            except Exception:
                pass  # Lease expires automatically; never convert failed work into success.
        raise


async def build_analysis(
    data, filename, content_type, options, provider
) -> AnalysisResponse:

    def process():
        return analyze_pdf(data, filename, content_type, options)

    document, analysis = await run_in_threadpool(process)
    verified, status = await run_verified_ai(
        document, analysis, options, provider, settings.ai_timeout_seconds
    )
    jd = await run_in_threadpool(
        analyze_jd, document, analysis, options, verified.jd_notes
    )
    # Some legacy rules reuse a rule ID across source lines. Give each public
    # finding a stable distinct ID so PDF/panel selection cannot focus another page.
    seen_ids = set()
    for collection in (verified.deterministic_findings, verified.ai_findings):
        for index, finding in enumerate(collection):
            identifier, suffix = finding.id, 1
            while identifier in seen_ids:
                suffix += 1
                identifier = f"{finding.id}:{suffix}"
            seen_ids.add(identifier)
            collection[index] = finding.model_copy(update={"id": identifier})
    # Attach probable section metadata without changing canonical finding facts.
    for finding in verified.deterministic_findings + verified.ai_findings:
        for section in analysis.sections:
            if any(
                bid in finding.evidence_block_ids or bid in finding.id
                for bid in section.block_ids
            ):
                finding.section = section.kind
                break
            if finding.quote and finding.quote in section.text:
                finding.section = section.kind
                break
    scores = build_scores(document, analysis, verified, jd)
    result = AnalysisResponse(
        recruiter_view=build_recruiter_view(document, analysis, verified, jd, options),
        scores=scores,
        jd_match=jd,
        document=document,
        analysis=analysis,
        verified_analysis=verified,
        ai_status=status,
        options=options,
        character_count=len(document.full_text),
        text_block_count=sum(len(p.blocks) for p in document.pages),
        ai_enabled=status.state in {"complete", "filtered"},
    )
    return result


@app.get("/api/config")
def public_config():
    return {"auth_required": get_settings().auth_required, "plans": PLANS}


@app.get("/api/account")
async def account(
    response: Response,
    user: User | None = Depends(get_current_user),
    store: UsageStore = Depends(get_usage_store),
):
    response.headers["Cache-Control"] = "no-store"
    return await store.account(user) if user else {"local_mode": True}


# Wrap the whole application so unhandled error responses also receive CORS headers.
app.add_middleware(SafeErrorBoundary)
app = CORSMiddleware(
    app,
    allow_origins=[str(origin).rstrip("/") for origin in settings.cors_origins],
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "Idempotency-Key"],
)
