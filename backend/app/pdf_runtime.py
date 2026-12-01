"""Isolate the existing native parser/rules on hosted Linux; no PDF persistence."""

import json
import os
from pathlib import Path
import subprocess
import sys
from threading import BoundedSemaphore
from .config import get_settings
from .errors import ApplicationError
from .models import ResumeDocument, DeterministicAnalysis
from .pdf_parser import parse_pdf, PdfError, MAX_FILE_BYTES
from .analysis.rules import analyze_document

_SLOT = BoundedSemaphore(1)
MAX_WORKER_OUTPUT = 8 * 1024 * 1024


def analyze_pdf(data, filename, content_type, options, *, isolated=None):
    settings = get_settings()
    isolated = (
        settings.environment in {"staging", "production"}
        if isolated is None
        else isolated
    )
    if not isolated:
        doc = parse_pdf(data, filename, content_type)
        return doc, analyze_document(doc, options)
    if len(data) > MAX_FILE_BYTES:
        raise PdfError("FILE_TOO_LARGE", "The PDF must be 10 MB or smaller.", 413)
    if (
        not filename.lower().endswith(".pdf")
        or not data.lstrip().startswith(b"%PDF-")
        or content_type not in (None, "", "application/pdf", "application/octet-stream")
    ):
        raise PdfError("NOT_A_PDF", "Select a valid PDF file.", 415)
    if not _SLOT.acquire(timeout=1):
        raise ApplicationError(
            "PARSER_BUSY",
            "The PDF processor is busy. Retry shortly; no credit was used.",
            503,
        )
    process = None
    try:
        header = (
            json.dumps(
                options.model_dump(exclude={"job_description"}), separators=(",", ":")
            ).encode()
            + b"\n"
        )
        process = subprocess.Popen(
            [sys.executable, "-B", "-m", "app.pdf_worker"],
            cwd=str(Path(__file__).resolve().parents[1]),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env={
                **{
                    k: os.environ[k]
                    for k in ("PATH", "SYSTEMROOT", "WINDIR", "LANG", "LC_ALL")
                    if k in os.environ
                },
                "PDF_WORKER_MEMORY_MB": str(settings.pdf_worker_memory_mb),
            },
        )
        try:
            stdout, _ = process.communicate(
                header + data, timeout=settings.pdf_worker_timeout_seconds
            )
        except subprocess.TimeoutExpired:
            raise PdfError(
                "PDF_RESOURCE_LIMIT",
                "This PDF exceeded the processing time limit. Export a simpler PDF; no credit was used.",
                413,
            ) from None
        if process.returncode or len(stdout) > MAX_WORKER_OUTPUT:
            raise PdfError(
                "PDF_RESOURCE_LIMIT",
                "This PDF exceeded safe processing limits. Export a simpler PDF; no credit was used.",
                413,
            )
        result = json.loads(stdout)
        if "error" in result:
            raise PdfError(**result["error"])
        return ResumeDocument.model_validate(
            result["document"]
        ), DeterministicAnalysis.model_validate(result["analysis"])
    except ApplicationError:
        raise
    except Exception:
        raise PdfError(
            "PDF_PARSER_ERROR",
            "The PDF processor could not finish. Try a fresh PDF export.",
            500,
        ) from None
    finally:
        if process:
            if process.poll() is None:
                process.kill()
            process.wait()
            for pipe in (process.stdin, process.stdout):
                if pipe:
                    pipe.close()
        _SLOT.release()
