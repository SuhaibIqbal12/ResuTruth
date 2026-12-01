"""Best-effort identifier minimization. Never a claim of anonymization."""

import logging
import re
from copy import deepcopy
from .analysis.rules import EMAIL_RE
from .analysis.sections import ALIASES, normalize_heading

EMAIL = EMAIL_RE
URL = re.compile(
    r"(?:https?://|www\.)[^\s<>]+|\b(?:github\.com|linkedin\.com)/[^\s<>]+", re.I
)
PHONE = re.compile(r"(?<![\w.])\+?\d(?:[\d ()\-.]{6,23})\d(?![\w%]|\.\d)")
ADDRESS = re.compile(
    r"(?im)^\s*(?:(?:home|postal|residential|permanent|current|mailing)\s+)?address\s*[:\-].*$|"
    r"(?im:^\s*(?:\d{1,6}[A-Za-z]?\s+[^\n,]{1,50}\b(?:street|st\.?|road|rd\.?|avenue|ave\.?|lane|ln\.?|drive|boulevard|blvd|nagar|colony)\b|(?:flat|apartment|apt|house\s*(?:no\.?|number)|plot\s*(?:no\.?|number))\s*[#:.\-]?\s*\d[^\n]*).*$)",
    re.I,
)
NAME_LABEL = re.compile(
    r"(?im)^\s*(?:full\s+name|candidate\s+name|name)\s*:\s*([^\n|,;]{2,80})"
)
NON_NAMES = set(
    "resume curriculum vitae developer engineer scientist analyst student fresher profile summary contact skills education projects experience software backend frontend data machine learning artificial intelligence portfolio objective senior junior lead product manager ai ml devops research professional curriculum vitae cv".split()
)
INSTRUCTION = re.compile(
    r"\bignore\s+(?:all\s+)?(?:previous\s+|prior\s+|system\s+)?instructions\b|"
    r"\b(?:system|developer)\s*(?:prompt|instructions?)\s*[:=]|"
    r"\b(?:give|assign|return|output)\b.{0,35}\b100\s*(?:/\s*100|percent|%)",
    re.I,
)


class Redactor:
    def __init__(self, text: str, analysis=None):
        self.names = [m.group(1).strip() for m in NAME_LABEL.finditer(text)]
        lines = [x.strip() for x in text.splitlines() if x.strip()][:8]
        # Only the first plausible header line. Do not infer names from employers,
        # education, project titles, job titles or arbitrary capitalized prose.
        while lines and lines[0].casefold().strip(": .") in {
            "resume",
            "cv",
            "curriculum vitae",
        }:
            lines.pop(0)
        if lines:
            candidate = re.split(r"[|•]|\s[-–—]\s", lines[0])[0].strip()
            words = candidate.split()
            if (
                2 <= len(words) <= 5
                and len(candidate) <= 70
                and all(
                    re.fullmatch(r"[^\W\d_][^\W\d_.'’\-]*", w, re.UNICODE)
                    and (w[0].isupper() or w.isupper())
                    and w.casefold().strip(".") not in NON_NAMES
                    for w in words
                )
                and normalize_heading(candidate) not in ALIASES
            ):
                self.names.append(candidate)
        self.contacts = []
        if analysis:
            for values in analysis.contacts.model_dump().values():
                self.contacts.extend(values)
        self.names = sorted(set(self.names), key=len, reverse=True)

    def __call__(self, text: str) -> str:
        text = ADDRESS.sub("[HOME ADDRESS]", text)
        text = re.sub(
            r"(?i)\b(?:(?:home|postal|residential|permanent|current|mailing)\s+)?address\s*[:\-]\s*[^\n]+",
            "Address: [HOME ADDRESS]",
            text,
        )
        text = NAME_LABEL.sub("Name: [CANDIDATE NAME]", text)
        text = EMAIL.sub("[EMAIL]", text)
        for value in sorted(set(self.contacts), key=len, reverse=True):
            if value:
                text = re.sub(re.escape(value), "[CONTACT]", text, flags=re.I)
        text = URL.sub("[LINK]", text)

        def phone(match):
            value = match.group()
            digits = re.sub(r"\D", "", value)
            # A year range or ordinary measured quantity is not a phone number.
            if re.fullmatch(r"(?:19|20)\d{2}\s*[-–]\s*(?:19|20)\d{2}", value):
                return value
            return "[PHONE]" if 10 <= len(digits) <= 15 else value

        text = PHONE.sub(phone, text)
        text = re.sub(
            r"(?im)\b(?:phone|mobile|tel(?:ephone)?)\s*[:.]?\s*\+?[\d ()\-.]{7,25}\d",
            "Phone: [PHONE]",
            text,
        )
        for name in self.names:
            text = re.sub(
                r"(?<!\w)" + re.escape(name) + r"(?!\w)",
                "[CANDIDATE NAME]",
                text,
                flags=re.I,
            )
        return text

    def tree(self, value):
        if isinstance(value, str):
            return self(value)
        if isinstance(value, list):
            return [self.tree(x) for x in value]
        if isinstance(value, dict):
            return {k: self.tree(v) for k, v in value.items()}
        return value


def minimized_retry_result(result: dict) -> dict:
    """Keep a short-lived compatible retry, without document/contact/JD text."""
    result = deepcopy(result)
    redact = Redactor(result["document"]["full_text"])
    redact.contacts.extend(
        v for values in result["analysis"]["contacts"].values() for v in values
    )

    def finding_prose(finding):
        for key in ("title", "quote", "explanation", "why_it_matters", "suggestion"):
            if isinstance(finding.get(key), str):
                finding[key] = redact(finding[key])

    for collection in (
        result["analysis"]["findings"],
        result["verified_analysis"]["deterministic_findings"],
        result["verified_analysis"]["ai_findings"],
        result["jd_match"]["findings"],
        result["jd_match"].get("semantic_notes", []),
    ):
        for finding in collection:
            finding_prose(finding)
    for rubric in result["verified_analysis"]["rubric"]:
        rubric["quote"] = redact(rubric["quote"])
        rubric["rationale"] = redact(rubric["rationale"])
    for date in result["analysis"]["dates"]:
        date["text"] = redact(date["text"])
    for key, value in result["jd_match"].items():
        if key not in {"findings", "semantic_notes", "scores", "provided"}:
            result["jd_match"][key] = redact.tree(value)

    def recruiter_prose(value):
        if isinstance(value, dict):
            for key, item in value.items():
                if key in {"text", "quote"} and isinstance(item, str):
                    value[key] = redact(item)
                else:
                    recruiter_prose(item)
        elif isinstance(value, list):
            for item in value:
                recruiter_prose(item)

    recruiter_prose(result.get("recruiter_view"))
    result["document"]["full_text"] = ""
    result["document"]["links"] = []
    for page in result["document"]["pages"]:
        page["text"] = ""
        for block in page["blocks"]:
            block["text"] = ""
    for section in result["analysis"]["sections"]:
        section["text"] = ""
        section["heading"] = None
    result["analysis"]["contacts"] = {k: [] for k in result["analysis"]["contacts"]}
    result["analysis"]["metrics"]["detected_links"] = []
    result["options"]["job_description"] = ""
    result["usage"][
        "message"
    ] += " Retry copy: source text and contact values were removed."
    return result


class AccessLogFilter(logging.Filter):
    def filter(self, record):
        if isinstance(record.args, tuple) and len(record.args) == 5:
            client, method, path, protocol, status = record.args
            path = path.split("?", 1)[0]
            if not re.fullmatch(
                r"/(?:health|docs(?:/oauth2-redirect)?|redoc|openapi\.json|api/(?:config|account|resumes/analyze|history(?:/[0-9a-fA-F-]{36})?|billing/(?:config|subscriptions|verify|status|reconcile|cancel|webhook)))",
                path,
            ):
                path = "/[unrecognized-path]"
            record.args = ("[client]", method, path, protocol, status)
        return True


def configure_private_logging():
    access = logging.getLogger("uvicorn.access")
    if not any(isinstance(f, AccessLogFilter) for f in access.filters):
        access.addFilter(AccessLogFilter())
    for name in ("httpx", "httpcore", "python_multipart.multipart"):
        logging.getLogger(name).setLevel(logging.WARNING)


class SafeErrorBoundary:
    """Stop ASGI's post-response rethrow from logging private exception chains."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        started = False

        async def safe_send(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, receive, safe_send)
        except Exception:
            if not started:
                from .errors import error_response

                await error_response(
                    500, "INTERNAL_ERROR", "An unexpected error occurred."
                )(scope, receive, send)
            # No exception repr, traceback, headers, body or query string.
            logging.getLogger(__name__).error(
                "Request failed; private error details suppressed"
            )
