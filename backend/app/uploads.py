"""Bound the raw multipart body before spooling files, then clean form resources."""

import asyncio
from contextlib import asynccontextmanager
from starlette.formparsers import MultiPartParser, MultiPartException
from fastapi import Request
from pydantic import ValidationError
from starlette.datastructures import UploadFile
from .errors import ApplicationError
from .config import get_settings
from .models import AnalysisOptions
from .pdf_parser import MAX_FILE_BYTES

# Room for the optional 20k-character JD (up to 4 UTF-8 bytes per character)
# and multipart framing. The PDF itself still has an exact 10 MiB limit.
MAX_REQUEST_BYTES = MAX_FILE_BYTES + 96 * 1024


@asynccontextmanager
async def temporary_form(request):
    parser = MultiPartParser(
        request.headers,
        request.stream(),
        max_files=1,
        max_fields=4,
        max_part_size=80 * 1024,
    )
    form = None
    try:
        form = await parser.parse()
        yield form
    except MultiPartException:
        raise ApplicationError(
            "INVALID_FORM", "Invalid multipart upload.", 400
        ) from None
    finally:
        try:
            if form is not None:
                await form.close()
        finally:
            # Starlette's pinned parser tracks every spool, including unfinished
            # parts absent from FormData. Synchronous close also survives cancellation.
            for spool in parser._files_to_close_on_error:
                spool.close()


async def read_upload(
    request: Request,
) -> tuple[bytes, str, str | None, AnalysisOptions]:
    if (
        not request.headers.get("content-type", "")
        .lower()
        .startswith("multipart/form-data")
    ):
        raise ApplicationError(
            "INVALID_FORM", "Send the PDF and settings as multipart/form-data.", 415
        )
    length = request.headers.get("content-length")
    if length is not None:
        try:
            claimed_length = int(length)
        except ValueError:
            raise ApplicationError("INVALID_FORM", "Invalid request length.", 400)
        if claimed_length < 0:
            raise ApplicationError("INVALID_FORM", "Invalid request length.", 400)
        if claimed_length > MAX_REQUEST_BYTES:
            raise ApplicationError(
                "FILE_TOO_LARGE", "The PDF must be 10 MB or smaller.", 413
            )
    body = bytearray()
    try:
        async with asyncio.timeout(get_settings().upload_timeout_seconds):
            async for chunk in request.stream():
                if len(body) + len(chunk) > MAX_REQUEST_BYTES:
                    raise ApplicationError(
                        "FILE_TOO_LARGE", "The PDF must be 10 MB or smaller.", 413
                    )
                body.extend(chunk)
    except TimeoutError:
        body.clear()
        raise ApplicationError(
            "UPLOAD_TIMEOUT",
            "The upload took too long. Retry on a stable connection; no analysis credit was used.",
            408,
        ) from None
    except BaseException:
        body.clear()
        raise
    sent = False

    async def receive():
        nonlocal sent
        if sent:
            return {"type": "http.request", "body": b"", "more_body": False}
        sent = True
        return {"type": "http.request", "body": bytes(body), "more_body": False}

    buffered = Request(request.scope, receive=receive)
    # Context management closes every SpooledTemporaryFile even on validation errors.
    try:
        async with temporary_form(buffered) as form:
            known = {
                "file",
                "target_role",
                "experience_level",
                "job_description",
                "roast_mode",
            }
            if any(key not in known or len(form.getlist(key)) != 1 for key in form):
                raise ApplicationError(
                    "INVALID_FORM", "Unexpected or repeated form fields.", 422
                )
            file = form.get("file")
            if not isinstance(file, UploadFile):
                raise ApplicationError(
                    "FILE_REQUIRED", "Select one PDF file to analyze.", 422
                )
            if file.size is not None and file.size > MAX_FILE_BYTES:
                raise ApplicationError(
                    "FILE_TOO_LARGE", "The PDF must be 10 MB or smaller.", 413
                )
            raw_options = {key: value for key, value in form.items() if key != "file"}
            try:
                options = AnalysisOptions.model_validate(raw_options)
            except ValidationError:
                raise ApplicationError(
                    "INVALID_OPTIONS",
                    "Check the target role, experience level, roast mode, and job description (maximum 20,000 characters).",
                    422,
                )
            data = await file.read(MAX_FILE_BYTES + 1)
            if len(data) > MAX_FILE_BYTES:
                raise ApplicationError(
                    "FILE_TOO_LARGE", "The PDF must be 10 MB or smaller.", 413
                )
            return data, file.filename or "", file.content_type, options
    finally:
        body.clear()
