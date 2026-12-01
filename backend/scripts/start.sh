#!/usr/bin/env sh
set -eu
# Run from the repository root so sibling shared/ remains available.
cd "$(dirname "$0")/.."
exec python -m uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8001}" --workers 1 --limit-concurrency 8 --timeout-keep-alive 5 --timeout-graceful-shutdown 20 --no-server-header
