"""Documented scoring v1. No model-generated percentages or invented missing scores."""

from .report_models import ScoreCard, ScoreReport

WEIGHTS = {
    "ats": 20,
    "impact": 20,
    "clarity": 20,
    "technical_depth": 20,
    "job_relevance": 15,
    "credibility": 5,
}


def build_scores(document, analysis, verified, jd):
    metrics = analysis.metrics
    # Verified rubric grades are normalized locally. Raw AI never reaches this function.
    rubric = {r.dimension: r.level * 25 for r in verified.rubric}
    samples = {r.dimension: 1 for r in verified.rubric}
    detected = set(metrics.detected_sections)
    text = 25 * sum(bool(p.text.strip()) for p in document.pages) / document.page_count
    contacts = 15 * bool(analysis.contacts.emails) + 10 * bool(analysis.contacts.phones)
    headings = (
        25
        * (
            int("education" in detected)
            + int("skills" in detected)
            + int(bool(detected & {"projects", "experience"}))
        )
        / 3
    )
    length = (
        25
        if document.page_count <= 2 and metrics.word_count >= 120
        else 15 if document.page_count <= 3 else 5
    )
    ats = round(text + contacts + headings + length)

    def count(prefix):
        return sum(f.id.startswith(prefix) for f in analysis.findings)

    local_clarity = max(
        0,
        100
        - min(24, 8 * count("format.long_bullet"))
        - min(24, 8 * count("format.paragraph"))
        - min(24, 8 * count("repetition."))
        - min(20, 10 * count("format.empty_section")),
    )
    clarity = (
        (0.7 * local_clarity + 0.3 * rubric["clarity"])
        if "clarity" in rubric
        else local_clarity
    )
    if metrics.word_count < 30:
        clarity = None
    # Credibility is deliberately not a truthfulness score. External credibility judgments are excluded.
    consistency = max(
        0, 100 - min(60, 20 * count("dates.")) - min(20, 5 * count("repetition."))
    )
    credibility = (
        0.7 * consistency + 0.3 * rubric["credibility"]
        if "credibility" in rubric
        else consistency if analysis.dates else None
    )
    jd_overall = next((s.value for s in jd.scores if s.key == "overall"), None)
    relevance = (
        (0.7 * jd_overall + 0.3 * rubric["role_alignment"])
        if jd_overall is not None and "role_alignment" in rubric
        else jd_overall if jd_overall is not None else rubric.get("role_alignment")
    )

    def card(key, label, value, source, formula, explanation, dimension=None):
        return ScoreCard(
            key=key,
            label=label,
            value=round(value) if value is not None else None,
            source=source,
            formula=formula,
            explanation=explanation,
            rubric_samples=samples.get(dimension or key, 0),
        )

    cards = [
        card(
            "ats",
            "ATS",
            ats,
            "deterministic",
            "Text 25 + contacts 25 + headings 25 + length 25",
            "Structural text compatibility estimate; not a commercial ATS simulation. Optional links do not affect this score.",
        ),
        card(
            "impact",
            "Impact",
            rubric.get("impact"),
            "verified_ai_rubric",
            "25 × evidence rubric level (0–4)",
            "Subjective assessment of the quoted passage; numbers alone do not earn credit. Unavailable when no rubric passes Truth Check.",
        ),
        card(
            "clarity",
            "Clarity",
            clarity,
            "mixed" if "clarity" in rubric else "deterministic",
            "Local: 100 − capped length/repetition/empty-section deductions; with rubric: 70% local + 30% rubric",
            "A local readability signal; extraction blocks may merge paragraphs. Review the original PDF.",
        ),
        card(
            "technical_depth",
            "Technical Depth",
            rubric.get("technical_depth"),
            "verified_ai_rubric",
            "25 × evidence rubric level (0–4)",
            "Subjective evidence of methods and trade-offs in the quoted passage; a skill list alone is not technical depth.",
        ),
        card(
            "job_relevance",
            "Job Relevance",
            relevance,
            (
                "mixed"
                if jd_overall is not None and "role_alignment" in rubric
                else "jd_coverage" if jd_overall is not None else "verified_ai_rubric"
            ),
            "With JD and rubric: 70% JD coverage + 30% rubric; otherwise available source",
            "JD text coverage or evidence-based target-role interpretation; unavailable without either.",
            "role_alignment",
        ),
        card(
            "credibility",
            "Credibility",
            credibility,
            "mixed" if "credibility" in rubric else "deterministic",
            "Consistency: 100 − capped date/repetition deductions; with rubric: 70% consistency + 30% rubric",
            "Internal document consistency only. This does not verify honesty, certificates or real-world results.",
        ),
    ]
    available = [c for c in cards if c.value is not None]
    assessed = sum(WEIGHTS[c.key] for c in available)
    overall = (
        round(sum(c.value * WEIGHTS[c.key] for c in available) / assessed)
        if assessed
        else None
    )
    cards.insert(
        0,
        card(
            "overall",
            "Overall",
            overall,
            "weighted_available",
            "Weighted mean of available dimensions: ATS 20, impact 20, clarity 20, depth 20, relevance 15, consistency 5",
            f"{assessed}% of the scoring weight was assessable. Missing dimensions are excluded, not scored as zero.",
        ),
    )
    return ScoreReport(
        cards=cards, assessed_weight=assessed, provisional=assessed < 100
    )
