"""One bounded, ephemeral extraction/rule job. Parent enforces wall time and cleanup."""

import json
import os
import sys


def main():
    try:
        if sys.platform == "linux":
            import resource

            memory = int(os.environ.get("PDF_WORKER_MEMORY_MB", "256")) * 1024 * 1024
            resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
            resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        from .models import AnalysisOptions
        from .pdf_parser import parse_pdf, MAX_FILE_BYTES
        from .analysis.rules import analyze_document
        from .errors import ApplicationError

        try:
            header = sys.stdin.buffer.readline(4096)
            options = AnalysisOptions.model_validate_json(header)
            data = sys.stdin.buffer.read(MAX_FILE_BYTES + 1)
            doc = parse_pdf(data, "resume.pdf", "application/pdf")
            result = {
                "document": doc.model_dump(mode="json"),
                "analysis": analyze_document(doc, options).model_dump(mode="json"),
            }
        except ApplicationError as error:
            result = {
                "error": {
                    "code": error.code,
                    "message": error.message,
                    "status": error.status,
                }
            }
        encoded = json.dumps(result, separators=(",", ":"), ensure_ascii=False).encode()
        if len(encoded) > 8 * 1024 * 1024:
            raise MemoryError()
        sys.stdout.buffer.write(encoded)
        return 0
    except Exception:
        # No private stdout/stderr diagnostics; parent returns a safe resource error.
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
