"""Single pricing/allowance source shared with the Next.js frontend."""

import json
from pathlib import Path

PLANS = json.loads(
    (Path(__file__).resolve().parents[2] / "shared" / "plans.json").read_text()
)
FREE_LIMIT = PLANS["free"]["monthly_analyses"]
PLUS_LIMIT = PLANS["plus"]["monthly_analyses"]
