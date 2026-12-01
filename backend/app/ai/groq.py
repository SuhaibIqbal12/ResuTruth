"""Groq-specific transport only; validation and Truth Check stay in service.py."""

import json
import math
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import httpx
from .providers import AIProviderError, SYSTEM_PROMPT
from .schemas import AIOutput

BASE_URL = "https://api.groq.com/openai/v1"
MAX_RESPONSE_BYTES = 256 * 1024


def strict_schema() -> dict:
    """Same canonical fields, adapted to the provider's strict schema subset.

    Length/range constraints are still enforced by the original Pydantic model.
    All properties, including defaulted finding_type, are required on the wire.
    """
    schema = AIOutput.model_json_schema()

    def visit(node):
        if isinstance(node, dict):
            for key in (
                "default",
                "title",
                "minLength",
                "maxLength",
                "minimum",
                "maximum",
                "minItems",
                "maxItems",
            ):
                node.pop(key, None)
            if "const" in node:
                node["enum"] = [node.pop("const")]
            if node.get("type") == "object":
                node["additionalProperties"] = False
                node["required"] = list(node.get("properties", {}))
            for key, value in node.items():
                if key in ("$defs", "properties", "definitions"):
                    for child in value.values():
                        visit(child)
                elif key in ("items", "anyOf", "oneOf", "allOf", "not"):
                    visit(value)
        elif isinstance(node, list):
            for value in node:
                visit(value)

    visit(schema)
    return schema


def retry_seconds(value: str | None) -> float | None:
    if not value or len(value) > 100:
        return None
    try:
        seconds = float(value)
    except ValueError:
        try:
            date = parsedate_to_datetime(value)
            if date.tzinfo is None:
                date = date.replace(tzinfo=timezone.utc)
            seconds = (date - datetime.now(timezone.utc)).total_seconds()
        except (ValueError, TypeError, OverflowError):
            # Groq reset headers are durations such as 2m59.56s.
            if not re.fullmatch(r"(?:\d+(?:\.\d+)?[hms])+", value):
                return None
            seconds = sum(
                float(n) * {"h": 3600, "m": 60, "s": 1}[unit]
                for n, unit in re.findall(r"(\d+(?:\.\d+)?)([hms])", value)
            )
    return max(0, seconds) if math.isfinite(seconds) else None


class GroqProviderError(AIProviderError):
    def __init__(
        self,
        code: str,
        *,
        retry_after_seconds=None,
        reset_requests_seconds=None,
        reset_tokens_seconds=None
    ):
        super().__init__("Groq AI interpretation is unavailable.")
        self.code = code
        self.retry_after_seconds = retry_after_seconds
        self.reset_requests_seconds = reset_requests_seconds
        self.reset_tokens_seconds = reset_tokens_seconds


class GroqProvider:
    def __init__(
        self,
        api_key: str,
        model: str = "openai/gpt-oss-120b",
        timeout: float = 20,
        max_output_tokens: int = 4096,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self._api_key = api_key
        self.model, self.timeout = model, timeout
        self.max_output_tokens, self.transport = max_output_tokens, transport

    async def analyze_resume(
        self, payload: dict, corrective_schema_prompt: str | None = None
    ) -> str:
        if not self._api_key.strip():
            raise GroqProviderError("missing_key")
        instructions = (
            SYSTEM_PROMPT
            + "\nReturn at most 6 prioritized findings and at most 5 concise rubric assessments. Keep each explanation, why_it_matters and suggestion concise. Return only the final JSON; no internal reasoning."
        )
        if corrective_schema_prompt:
            instructions += "\n" + corrective_schema_prompt
        body = {
            "model": self.model,
            "instructions": instructions,
            "input": [
                {
                    "role": "user",
                    "content": json.dumps(
                        payload, ensure_ascii=False, separators=(",", ":")
                    ),
                }
            ],
            "max_output_tokens": self.max_output_tokens,
            "stream": False,
            "text": {
                "format": {
                    "type": "json_schema",
                    "name": "resume_analysis",
                    "strict": True,
                    "schema": strict_schema(),
                }
            },
        }
        # Other configurable models may not support GPT-OSS reasoning controls.
        if self.model in {"openai/gpt-oss-120b", "openai/gpt-oss-20b"}:
            body["reasoning"] = {"effort": "medium"}
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout, transport=self.transport
            ) as client:
                async with client.stream(
                    "POST",
                    BASE_URL + "/responses",
                    headers={"Authorization": "Bearer " + self._api_key},
                    json=body,
                ) as response:
                    if response.status_code == 429:
                        raise GroqProviderError(
                            "rate_limit",
                            retry_after_seconds=retry_seconds(
                                response.headers.get("retry-after")
                            ),
                            reset_requests_seconds=retry_seconds(
                                response.headers.get("x-ratelimit-reset-requests")
                            ),
                            reset_tokens_seconds=retry_seconds(
                                response.headers.get("x-ratelimit-reset-tokens")
                            ),
                        )
                    if response.is_error:
                        code = (
                            "authentication"
                            if response.status_code in (401, 403)
                            else (
                                "model_or_request_unavailable"
                                if response.status_code in (400, 404, 422)
                                else "provider_outage"
                            )
                        )
                        raise GroqProviderError(code)
                    data = bytearray()
                    async for chunk in response.aiter_bytes():
                        if len(data) + len(chunk) > MAX_RESPONSE_BYTES:
                            raise GroqProviderError("response_too_large")
                        data.extend(chunk)
            try:
                envelope = json.loads(data)
            except (ValueError, UnicodeDecodeError) as exc:
                raise GroqProviderError("invalid_envelope") from exc
            if (
                not isinstance(envelope, dict)
                or envelope.get("status") != "completed"
                or envelope.get("error")
            ):
                raise GroqProviderError("incomplete_response")
            # Never consume top-level output_text or reasoning/tool items from a raw HTTP envelope.
            output = envelope.get("output", [])
            if not isinstance(output, list):
                raise GroqProviderError("invalid_envelope")
            parts = []
            for item in output:
                if (
                    not isinstance(item, dict)
                    or item.get("type") != "message"
                    or item.get("role") != "assistant"
                ):
                    continue
                if item.get("status", "completed") != "completed" or not isinstance(
                    item.get("content"), list
                ):
                    raise GroqProviderError("incomplete_response")
                for part in item["content"]:
                    if (
                        not isinstance(part, dict)
                        or part.get("type") != "output_text"
                        or not isinstance(part.get("text"), str)
                    ):
                        raise GroqProviderError("unusable_response")
                    parts.append(part["text"])
            if not parts:
                raise GroqProviderError("unusable_response")
            return "".join(parts)
        except GroqProviderError:
            raise
        except httpx.TimeoutException as exc:
            raise GroqProviderError("timeout") from exc
        except Exception as exc:
            # Keep keys, request bodies and private provider error responses out of user output.
            raise GroqProviderError("provider_outage") from exc
