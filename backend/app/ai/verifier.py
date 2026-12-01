"""Truth Check rejects known false claims and constrains every displayed AI finding.
This deterministic guard is deliberately cautious; it cannot prove semantic truth.
"""

import re
from ..models import (
    ResumeDocument,
    DeterministicAnalysis,
    AnalysisOptions,
    Finding,
    BoundingBox,
)
from .schemas import AIOutput, VerifiedAnalysis, DiscardedFinding
from .evidence import match_evidence, normalize, numbers


def claims_absent(text: str, subject: str) -> bool:
    subject = re.escape(subject)
    return bool(
        re.search(
            rf"\b(?:no|missing|absent|lacks?|without|does not (?:include|provide|show)|not (?:include|provide|show))\s+(?:(?:a|an|any|your|the|visible|valid|public|working)\s+){{0,3}}{subject}\b|"
            rf"\b{subject}(?:\s+(?:profile|link|url|account|address|number|details|skill)){{0,2}}\s+(?:(?:is|was|are)\s+)?(?:missing|absent|not\s+(?:listed|detected|provided|included|present|shown))\b",
            text,
            re.I,
        )
    )


def skill_terms(analysis: DeterministicAnalysis) -> set[str]:
    result = set()
    for section in analysis.sections:
        if section.kind != "skills":
            continue
        for line in section.text.splitlines():
            if ":" in line:
                line = line.split(":", 1)[1]
            for value in re.split(r"[,;|•]", line):
                value = normalize(value).strip(" -*")
                if value:
                    result.add(value)
    return result


PROHIBITED = re.compile(
    r"\b(?:fake|fabricated|fraud(?:ulent)?|dishonest|lying|liar|lies?|lied|deceiv(?:e|es|ed|ing)|misrepresent(?:ed|ing|s)?|counterfeit|bogus|untruthful|made[- ]up)\b|"
    r"\b(?:projects?|certifications?|certificates?|achievements?)\b.{0,35}\b(?:not real|not genuine|invented|forged)\b|"
    r"\b(?:recruiters?|hiring managers?|employers?)\s+(?:will|always|never)\b|"
    r"\b(?:guaranteed|guarantees?)\b",
    re.I,
)


WORD_QUANTITY = re.compile(
    r"\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million)(?:[ -](?:one|two|three|four|five|six|seven|eight|nine|hundred|thousand|million))*\s+(?:percent|percentage points?|users?|customers?|requests?|milliseconds?|seconds?|engineers?|dollars?)\b",
    re.I,
)
EMPLOYER = re.compile(
    r"\b(?i:(?:worked|working|employed|interned|experience|role|position)\s+(?:at|for)|employed by|joined|employer is|employer:)\s+([A-Z][A-Za-z0-9&.'-]*(?:\s+[A-Z][A-Za-z0-9&.'-]*){0,3})"
)


def unsupported_entity_reason(prose, document, options):
    # Explicit vocabulary guard, not a claim of general semantic understanding.
    from ..jd import SKILLS, pattern

    normalized_document = normalize(document.full_text)
    normalized_jd = normalize(options.job_description)
    for skill, aliases in SKILLS.items():
        matcher = pattern(aliases)
        if not matcher.search(prose):
            continue
        if matcher.search(normalized_document):
            if any(claims_absent(prose, alias) for alias in aliases):
                return "contradicts_skill_detection"
            continue
        # A JD can justify identifying an evidence gap, never inventing proficiency.
        mentions = [
            sentence
            for sentence in re.split(r"[!?;\n]|(?<=\.)\s+", prose)
            if matcher.search(sentence)
        ]
        for sentence in mentions:
            safe_gap = bool(
                re.search(
                    r"(?:JD|job description)\s+(?:asks|requests|requires)|\b(?:if you (?:have|used)|only if|not (?:currently )?evidenced|no (?:resume )?evidence|does not (?:currently )?(?:provide|show|contain) evidence|evidence (?:is |of .{1,40} is )?(?:missing|insufficient|limited)|not enough evidence)",
                    sentence,
                    re.I,
                )
            ) or claims_absent(sentence, skill)
            if not (matcher.search(normalized_jd) and safe_gap):
                return "unsupported_technology_claim"
    # Catch explicit claims about technologies outside the small JD vocabulary too.
    novel_tools = re.findall(
        r"\b(?i:used|using|written in|implemented in|deployed on|built with|expertise in|proficiency in)\s+([A-Z][A-Za-z0-9+#./-]*(?:\s+[A-Z][A-Za-z0-9+#./-]*){0,2})",
        prose,
    )
    for tool in novel_tools:
        if not re.search(
            r"(?<!\w)" + re.escape(normalize(tool.rstrip("."))) + r"(?!\w)",
            normalized_document,
            re.I,
        ):
            return "unsupported_technology_claim"
    for entity in EMPLOYER.findall(prose):
        # Exclude ordinary capitalized rubric/template terms, not arbitrary employers.
        if entity in {"Truth Check", "AI Interpretation", "JD", "ATS"}:
            continue
        if not re.search(
            r"(?<!\w)" + re.escape(normalize(entity)) + r"(?!\w)",
            normalized_document,
            re.I,
        ):
            return "unsupported_employer_claim"
    return None


def contradiction_reason(
    item,
    source: str,
    document: ResumeDocument,
    analysis: DeterministicAnalysis,
    options: AnalysisOptions,
) -> str | None:
    prose = " ".join(
        [item.title, item.explanation, item.why_it_matters, item.suggestion]
    )
    lower = normalize(prose)
    if PROHIBITED.search(prose):
        return "prohibited_or_unsupported_claim"
    for field in (item.title, item.explanation, item.why_it_matters, item.suggestion):
        entity_reason = unsupported_entity_reason(field, document, options)
        if entity_reason:
            return entity_reason
    for subject, values in [
        ("github", analysis.contacts.github),
        ("linkedin", analysis.contacts.linkedin),
        ("email", analysis.contacts.emails),
        ("phone", analysis.contacts.phones),
        ("portfolio", analysis.contacts.portfolio_urls),
    ]:
        if values and claims_absent(prose, subject):
            return "contradicts_contact_detection"
    for skill in skill_terms(analysis):
        if claims_absent(prose, skill):
            return "contradicts_skill_detection"
    if analysis.metrics.quantified_bullet_count and re.search(
        r"\b(?:no|without|lacks?|missing)\s+(?:(?:any|measurable|quantified|numeric|performance)\s+){0,2}(?:metrics|quantification|numbers|quantified bullets|measurable quantities)\b|\b(?:metrics|quantification|numbers)\s+(?:are\s+)?(?:missing|absent)\b",
        lower,
    ):
        return "contradicts_quantification"
    for match in re.finditer(r"\b(\d+)\s+pages?\b", lower):
        if int(match.group(1)) != document.page_count:
            return "contradicts_page_count"
    if (
        re.search(r"graduat|education", lower + " " + normalize(source))
        and re.search(
            r"future|time.?travel|impossible|invalid|suspicious|red flag|incorrect|unacceptable|wrong",
            lower,
        )
        and (any(d.expected for d in analysis.dates) or "future" in lower)
    ):
        return "future_graduation_not_an_error"
    if options.experience_level == "Student / Fresher":
        if re.search(
            r"\b(?:being|because|merely|only)\b.{0,20}\bstudent\b.{0,60}\b(?:weak|inferior|bad|poor|problem)\b",
            lower,
        ):
            return "inappropriate_student_expectation"
        if re.search(
            r"\b(?:no|lacks?|lack of|without|missing|insufficient)\s+(?:(?:any|real|professional|work|industry)\s+){1,3}experience\b|\bstudent\b.{0,50}\b(?:red flag|unqualified|unemployable|problem|flaw|weakness|disadvantage)\b",
            lower,
        ):
            return "inappropriate_student_expectation"
    # Novel assertions containing numbers must be supported by the actual matched passage.
    # Suggestions are separately sanitized; known metrics elsewhere cannot legitimize a new result.
    assertions = " ".join([item.title, item.explanation, item.why_it_matters])
    if any(
        normalize(m.group()) not in normalize(source)
        for m in WORD_QUANTITY.finditer(assertions)
    ):
        return "unsupported_numeric_assertion"
    source_numbers = {n.strip() for n in numbers(source)}
    if any(n.strip() not in source_numbers for n in numbers(assertions)):
        return "unsupported_numeric_assertion"
    return None


def sanitize_suggestion(text: str) -> str:
    # Conservative rewrite templates: even a reused source number can be attached to a
    # different invented outcome. Use placeholders for every suggested numeric value.
    text = re.sub(
        r"\b\d+(?:[.,]\d+)?\s*(?:%|percent\b)",
        "[verified percentage]",
        text,
        flags=re.I,
    )
    text = re.sub(r"(?:₹|\$|€|£)\s*\d+(?:[.,]\d+)?", "[verified amount]", text)
    text = re.sub(r"\b\d+(?:[.,]\d+)?\b", "[verified value]", text)
    text = re.sub(
        r"\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred)(?:[ -](?:one|two|three|four|five|six|seven|eight|nine|hundred))?\s+(?:percent|percentage points?)\b",
        "[verified percentage]",
        text,
        flags=re.I,
    )
    text = WORD_QUANTITY.sub("[verified quantity]", text)
    return text


def verify_ai_findings(
    output: AIOutput,
    document: ResumeDocument,
    analysis: DeterministicAnalysis,
    options: AnalysisOptions,
) -> VerifiedAnalysis:
    result = VerifiedAnalysis(deterministic_findings=list(analysis.findings))
    seen = set()
    for index, item in enumerate(output.findings):
        identifier = f"ai-{index + 1}"
        evidence = match_evidence(item.quote, document)
        reason = (
            "quote_not_found"
            if not evidence.matched
            else contradiction_reason(
                item, evidence.quote or "", document, analysis, options
            )
        )
        if reason:
            result.discarded_findings.append(
                DiscardedFinding(
                    id=identifier,
                    category=item.category,
                    reason=reason,
                    match_score=evidence.score,
                )
            )
            continue
        key = (item.category, normalize(item.title), normalize(evidence.quote or ""))
        if key in seen:
            result.discarded_findings.append(
                DiscardedFinding(
                    id=identifier,
                    category=item.category,
                    reason="duplicate",
                    match_score=evidence.score,
                )
            )
            continue
        seen.add(key)
        block = evidence.block
        needs_check = (
            item.requires_user_verification
            or item.category == "credibility"
            or bool(
                re.search(
                    r"independent(?:ly)?|cannot (?:be )?verif|unable to verif|verify.{0,25}(?:claim|metric|result|achievement)",
                    item.explanation + " " + item.suggestion,
                    re.I,
                )
            )
        )
        result.ai_findings.append(
            Finding(
                id=identifier,
                category=item.category,
                title=item.title,
                severity=item.severity,
                finding_type="AI_INTERPRETATION",
                verification_status=(
                    "NEEDS_USER_VERIFICATION" if needs_check else "INTERPRETATION"
                ),
                confidence=min(item.confidence, evidence.score),
                quote=evidence.quote,
                page_number=block.page_number if block else None,
                bounding_box=(
                    BoundingBox(
                        x0=block.x0,
                        y0=block.y0,
                        x1=block.x1,
                        y1=block.y1,
                        page_width=block.page_width,
                        page_height=block.page_height,
                    )
                    if block
                    else None
                ),
                explanation=item.explanation,
                why_it_matters=item.why_it_matters,
                suggestion=sanitize_suggestion(item.suggestion),
                requires_user_verification=needs_check,
                evidence_matched=True,
                evidence_match_score=evidence.score,
                evidence_match_method=evidence.method,
                evidence_block_ids=evidence.block_ids or [],
            )
        )
    return result
