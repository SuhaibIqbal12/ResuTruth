"""Transparent text/geometry checks; never infer semantic impact or arbitrary scores."""

from collections import Counter
from difflib import SequenceMatcher
from itertools import combinations
import re
from urllib.parse import urlsplit
from ..models import (
    ResumeDocument,
    AnalysisOptions,
    Finding,
    BoundingBox,
    ContactDetails,
    SummaryMetrics,
    DeterministicAnalysis,
    DateEvidence,
    ResumeLink,
)
from .sections import parse_sections, SourceLine, Section

BULLET_RE = re.compile(r"^\s*(?:[•●▪◦‣∙·*\-–—]|\d+[.)])\s+(.+)")
URL_RE = re.compile(
    r"(?:https?://|www\.)[^\s<>\[\]{}]+|(?:linkedin\.com|github\.com)/[^\s<>\[\]{}]+",
    re.I,
)
EMAIL_RE = re.compile(r"\b[A-Z0-9._%+\-]+@[A-Z0-9.\-]+\.[A-Z]{2,}\b", re.I)
PHONE_RE = re.compile(
    r"(?<![\w.])(?:\+\d{1,3}[\s.\-]?)?(?:\(?\d{2,5}\)?[\s.\-])?\d[\d\s().\-]{7,}\d(?![\w.])"
)
VERBS = {
    "developed",
    "built",
    "created",
    "implemented",
    "designed",
    "led",
    "managed",
    "delivered",
    "improved",
    "analyzed",
    "automated",
    "optimized",
}
# Numbers must have an explicit unit or count context, not just a year or version.
QUANTITY_RE = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*(?:(?:REST|active|daily|monthly|concurrent|automated|unit|integration)\s+){0,2}(?:%|percent\b|milliseconds?\b|ms\b|seconds?\b|minutes?\b|hours?\b|days?\b|users?\b|customers?\b|requests?\b|records?\b|endpoints?\b|APIs?\b|tests?\b|services?\b|teams?\b|projects?\b|students?\b|transactions?\b|GB\b|MB\b|times\b|x\b)|(?:₹|\$|€|£)\s*\d+(?:[.,]\d+)?",
    re.I,
)
MONTHS = {
    m.lower(): i
    for i, m in enumerate(
        [
            "January",
            "February",
            "March",
            "April",
            "May",
            "June",
            "July",
            "August",
            "September",
            "October",
            "November",
            "December",
        ],
        1,
    )
}
MONTHS.update({m[:3]: value for m, value in list(MONTHS.items())})
MONTHS["sept"] = 9
MONTH_PATTERN = "(?:" + "|".join(sorted(MONTHS, key=len, reverse=True)) + ")"
DATE_PATTERN = (
    rf"(?:(?:{MONTH_PATTERN})\.?\s+|(?:0?[1-9]|1[0-2])[/\-])?(?:19|20)\d{{2}}"
)
DATE_RE = re.compile(
    rf"\b(?P<start>{DATE_PATTERN})(?:\s*(?:[-–—]|to)\s*(?P<end>{DATE_PATTERN}|present|current|now))?\b",
    re.I,
)


def words(text: str) -> list[str]:
    return re.findall(r"\b[\w+#]+(?:[.\-][\w+#]+)*\b", text)


def make_finding(
    rule: str,
    category: str,
    title: str,
    severity: str,
    explanation: str,
    why: str,
    suggestion: str,
    source: SourceLine | None = None,
    confidence: float = 1.0,
    needs_verification: bool = False,
) -> Finding:
    block = source.block if source else None
    return Finding(
        id=f"{rule}:{block.id if block else 'document'}",
        category=category,
        title=title,
        severity=severity,
        confidence=confidence,
        verification_status=(
            "NEEDS_USER_VERIFICATION" if needs_verification else "VERIFIED"
        ),
        quote=source.text if source else None,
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
        explanation=explanation,
        why_it_matters=why,
        suggestion=suggestion,
        requires_user_verification=needs_verification,
    )


def extract_links(document: ResumeDocument) -> list[ResumeLink]:
    links = list(document.links)
    for page in document.pages:
        for block in page.blocks:
            for match in URL_RE.finditer(block.text):
                url = match.group().rstrip(".,;:!?)'\"")
                if not url.lower().startswith(("http://", "https://")):
                    url = "https://" + url
                links.append(
                    ResumeLink(
                        url=url,
                        page_number=page.page_number,
                        source="text",
                        block_id=block.id,
                    )
                )
    result, seen = [], set()
    for link in links:
        key = link.url.rstrip("/").casefold()
        if key not in seen:
            result.append(link)
            seen.add(key)
    return result


def extract_contacts(
    document: ResumeDocument, links: list[ResumeLink]
) -> ContactDetails:
    contact = ContactDetails(
        emails=list(dict.fromkeys(EMAIL_RE.findall(document.full_text)))
    )
    for line in document.full_text.splitlines():
        # Work on one line at a time to avoid merging independent dates/phone lines.
        for match in PHONE_RE.finditer(line):
            candidate = match.group().strip()
            digits = re.sub(r"\D", "", candidate)
            # Reject common year ranges; matching a phone pattern never verifies ownership.
            if 10 <= len(digits) <= 15 and not re.fullmatch(
                r"(?:19|20)\d{2}\s*[-–—]\s*(?:19|20)\d{2}", candidate
            ):
                contact.phones.append(candidate)
    contact.phones = list(dict.fromkeys(contact.phones))
    for link in links:
        try:
            parsed = urlsplit(link.url)
            host = (parsed.hostname or "").lower().removeprefix("www.")
        except ValueError:
            continue
        if host == "linkedin.com" or host.endswith(".linkedin.com"):
            contact.linkedin.append(link.url)
        elif host == "github.com" or host.endswith(".github.com"):
            contact.github.append(link.url)
        elif host and (parsed.scheme in {"https", "http"}):
            # A website is a candidate portfolio, not proof that it belongs to the user.
            contact.portfolio_urls.append(link.url)
    return contact


def bullets_from_sections(sections: list[Section]) -> list[SourceLine]:
    bullets = []
    for section in sections:
        current = None
        for line in section.lines:
            match = BULLET_RE.match(line.text)
            if match:
                current = SourceLine(line.text, line.block)
                bullets.append(current)
            elif (
                current
                and line.text
                and line.text[0].islower()
                and line.block.id == current.block.id
            ):
                # A lowercase continuation in the same block is a probable wrapped line.
                current.text += " " + line.text
            else:
                current = None
    return bullets


def entry_count(sections: list[Section], kind: str) -> int:
    count = 0
    for section in sections:
        if section.kind != kind:
            continue
        in_header_group, had_bullet = False, False
        for line in section.lines:
            if not line.text:
                in_header_group = False
                continue
            if BULLET_RE.match(line.text):
                had_bullet = True
                continue
            if re.match(
                r"^(?:tech(?:nologies| stack)?|stack|tools|languages)\s*:",
                line.text,
                re.I,
            ):
                continue
            if not in_header_group or had_bullet:
                count += 1
            in_header_group, had_bullet = True, False
    return count


def skill_count(sections: list[Section]) -> int:
    skills = set()
    for section in sections:
        if section.kind != "skills":
            continue
        for line in section.lines:
            text = BULLET_RE.sub(r"\1", line.text)
            text = text.partition(":")[2] if ":" in text else text
            for token in re.split(r"[,;|•]", text):
                token = token.strip().casefold()
                if token:
                    skills.add(token)
    return len(skills)


def date_parts(text: str) -> tuple[int, int | None]:
    year = int(re.search(r"(?:19|20)\d{2}", text).group())
    month_match = re.match(rf"({MONTH_PATTERN})\.?", text, re.I)
    numeric = re.match(r"(\d{1,2})[/\-]", text)
    month = (
        MONTHS[month_match.group().rstrip(".").lower()]
        if month_match
        else int(numeric.group(1)) if numeric else None
    )
    return year, month


def extract_dates(sections: list[Section]) -> tuple[list[DateEvidence], list[Finding]]:
    dates, findings = [], []
    for section in sections:
        for line in section.lines:
            for index, match in enumerate(DATE_RE.finditer(line.text)):
                sy, sm = date_parts(match.group("start"))
                end = match.group("end")
                ey, em = (
                    date_parts(end) if end and re.search(r"\d", end) else (None, None)
                )
                expected = section.kind == "education" and bool(
                    re.search(r"expected|anticipated|graduat|pursuing", line.text, re.I)
                )
                dates.append(
                    DateEvidence(
                        text=match.group(),
                        section=section.kind,
                        page_number=line.block.page_number,
                        block_id=line.block.id,
                        start_year=sy,
                        start_month=sm,
                        end_year=ey,
                        end_month=em,
                        expected=expected,
                    )
                )
                # Only compare explicit endpoints. No future-date penalty, including education.
                reversed_range = ey is not None and (
                    ey < sy
                    or (ey == sy and sm is not None and em is not None and em < sm)
                )
                if reversed_range:
                    findings.append(
                        make_finding(
                            f"dates.reversed.{index}",
                            "dates",
                            "Date range ends before it starts",
                            "warning",
                            f"The explicit range {match.group()} has an end earlier than its start.",
                            "A reversed range can make your timeline harder to understand.",
                            "Check these dates against your records and correct the range if needed.",
                            line,
                        )
                    )
    return dates, findings


def analyze_document(
    document: ResumeDocument, options: AnalysisOptions | None = None
) -> DeterministicAnalysis:
    # Target role, JD and roast tone are retained but do not change these factual checks.
    sections = parse_sections(document)
    bullets = bullets_from_sections(sections)
    links = extract_links(document)
    contact = extract_contacts(document, links)
    dates, findings = extract_dates(sections)
    models = [s.to_model(i) for i, s in enumerate(sections)]
    all_lines = [
        SourceLine(line, block)
        for page in document.pages
        for block in page.blocks
        for line in block.text.splitlines()
    ]
    for label, values, optional in [
        ("email", contact.emails, False),
        ("phone", contact.phones, False),
        ("LinkedIn", contact.linkedin, True),
        ("GitHub", contact.github, True),
        ("portfolio", contact.portfolio_urls, True),
    ]:
        if not values:
            findings.append(
                make_finding(
                    f"contact.missing.{label.lower()}",
                    "contact",
                    f"No {label} {'URL' if optional else 'pattern'} detected",
                    "info" if optional else "improvement",
                    f"No supported {label} pattern was found in the extracted text or web-link annotations.",
                    (
                        "Contact details can help a recruiter reach you."
                        if not optional
                        else "A relevant professional link can provide additional context; it is optional."
                    ),
                    f"Check the original PDF. {'Add a relevant link only if you have one.' if optional else 'Make this contact detail visible as selectable text if you want to share it.'}",
                    needs_verification=True,
                )
            )
    if document.page_count > 3:
        findings.append(
            make_finding(
                "format.pages",
                "format",
                f"Resume spans {document.page_count} pages",
                "improvement",
                f"The PDF has {document.page_count} pages; this rule triggers above 3 pages.",
                "Length affects how much material a reader needs to scan, but appropriate length depends on your background.",
                "Review whether each page contributes relevant evidence. Research CVs and extensive careers may need more space.",
            )
        )
    for page in document.pages:
        count = len(words(page.text))
        if count > 800:
            source = (
                SourceLine(page.blocks[0].text, page.blocks[0]) if page.blocks else None
            )
            findings.append(
                make_finding(
                    f"format.density.p{page.page_number}",
                    "format",
                    f"High word density on page {page.page_number}",
                    "improvement",
                    f"This page contains {count} extracted words, above the 800-word review threshold on a {page.width:.0f} × {page.height:.0f} point page.",
                    "A high word count may make a page harder to scan; this is a text-density signal, not a visual readability verdict.",
                    "Check the original page and consider shortening material where clarity would improve.",
                    source,
                    needs_verification=True,
                )
            )
    for index, bullet in enumerate(bullets):
        count = len(words(bullet.text))
        if count > 50:
            findings.append(
                make_finding(
                    f"format.long_bullet.{index}",
                    "format",
                    "Long detected bullet",
                    "improvement",
                    f"This detected bullet contains {count} words, above the 50-word review threshold.",
                    "Lengthy bullets can be harder to scan.",
                    "Consider splitting this into shorter factual points while preserving the meaning.",
                    bullet,
                )
            )
    for page in document.pages:
        for block in page.blocks:
            if any(BULLET_RE.match(line) for line in block.text.splitlines()):
                continue
            if len(words(block.text)) > 100:
                findings.append(
                    make_finding(
                        f"format.paragraph.{block.id}",
                        "format",
                        "Long text block",
                        "improvement",
                        f"This extraction block contains {len(words(block.text))} words, above the 100-word paragraph-review threshold.",
                        "A large text block may need shorter paragraphs, though PDF layout can merge separate content.",
                        "Inspect this block in the original PDF before changing the layout.",
                        SourceLine(block.text, block),
                        needs_verification=True,
                    )
                )
    for index, section in enumerate(sections):
        if section.heading_line and not any(line.text for line in section.lines):
            findings.append(
                make_finding(
                    f"format.empty_section.{index}",
                    "format",
                    "Detected heading has no extracted content",
                    "improvement",
                    f"No content was found between the '{section.heading_line.text}' heading and the next detected heading.",
                    "An empty section may be unfinished, or the heading/reading order may have been misidentified.",
                    "Check the original PDF and remove or complete the heading if it is actually empty.",
                    section.heading_line,
                    confidence=section.confidence,
                    needs_verification=True,
                )
            )
    quantified = [b for b in bullets if QUANTITY_RE.search(b.text)]
    if bullets and not quantified:
        findings.append(
            make_finding(
                "quantification.none",
                "quantification",
                "No unit-bearing quantities detected in bullets",
                "info",
                f"None of {len(bullets)} detected bullets matched the supported quantity patterns; plain years and version numbers are excluded.",
                "Quantities can give context, but impact can be qualitative and numbers are not automatically useful.",
                "If a real quantity helps explain the work, include it. Do not invent numbers.",
                needs_verification=True,
            )
        )
    starters = Counter()
    sources = {}
    for bullet in bullets:
        clean = BULLET_RE.sub(r"\1", bullet.text)
        starter = clean.split()[0].lower().strip(".,:;") if clean.split() else ""
        if starter in VERBS:
            starters[starter] += 1
            sources.setdefault(starter, bullet)
    for verb, count in starters.items():
        if count >= 4 and count / max(len(bullets), 1) >= 0.5:
            findings.append(
                make_finding(
                    f"verbs.repeated.{verb}",
                    "action_verbs",
                    f"'{verb.capitalize()}' starts {count} bullets",
                    "info",
                    f"'{verb}' starts {count} of {len(bullets)} detected bullets. This rule requires at least 4 uses and 50% of bullets.",
                    "Concentrated repetition can make different contributions sound similar; normal repetition is fine.",
                    "Vary wording only when another verb accurately describes the work.",
                    sources[verb],
                )
            )
    # Compare substantive bullet lines only; names, dates and short headings are excluded.
    # Group exact duplicates first, then compare at most 200 unique bullets to bound work.
    grouped: dict[str, list[SourceLine]] = {}
    for bullet in bullets:
        clean = re.sub(r"[^\w ]", "", BULLET_RE.sub(r"\1", bullet.text).casefold())
        clean = " ".join(clean.split())
        if len(words(clean)) >= 8:
            grouped.setdefault(clean, []).append(bullet)
    for index, group in enumerate(grouped.values()):
        if len(group) > 1:
            findings.append(
                make_finding(
                    f"repetition.exact.{index}",
                    "repetition",
                    "Repeated bullet wording",
                    "improvement",
                    f"The same normalized wording occurs {len(group)} times. Case, punctuation and spacing are ignored.",
                    "Repeated content may use space without adding new evidence; repeated headers can also be a layout artifact.",
                    "Check whether each occurrence describes a distinct contribution before consolidating it.",
                    group[0],
                )
            )
    unique = list(grouped.items())[:200]
    pairs_reported = 0
    for (a, ga), (b, gb) in combinations(unique, 2):
        if pairs_reported >= 10:
            break
        if len(a) / len(b) < 0.85 or len(b) / len(a) < 0.85:
            continue
        similarity = SequenceMatcher(None, a, b, autojunk=False).ratio()
        if similarity >= 0.92:
            findings.append(
                make_finding(
                    f"repetition.similar.{pairs_reported}",
                    "repetition",
                    "Highly similar bullet wording",
                    "info",
                    f"Two substantive bullet strings have {similarity:.0%} character-sequence similarity. Comparison: {gb[0].text}",
                    "Similar wording can hide distinct contributions, but text similarity does not establish semantic duplication.",
                    "Check these two bullets and clarify their distinct factual contributions if needed.",
                    ga[0],
                    needs_verification=True,
                )
            )
            pairs_reported += 1
    metrics = SummaryMetrics(
        page_count=document.page_count,
        word_count=len(words(document.full_text)),
        bullet_count=len(bullets),
        quantified_bullet_count=len(quantified),
        quantified_bullet_ratio=len(quantified) / len(bullets) if bullets else 0.0,
        project_count=entry_count(sections, "projects"),
        experience_entry_count=entry_count(sections, "experience"),
        skill_count=skill_count(sections),
        detected_sections=list(dict.fromkeys(s.kind for s in sections)),
        detected_links=[link.url for link in links],
    )
    return DeterministicAnalysis(
        metrics=metrics,
        sections=models,
        contacts=contact,
        dates=dates,
        findings=findings,
        limitations=[
            "Section boundaries and reading order are heuristic, especially in multi-column PDFs.",
            "Project, experience-entry and skill counts are estimates from headings, header groups and delimiters.",
            "Phone and website detection finds patterns, not ownership, validity, or whether a website is a portfolio.",
            "Quantification detects supported units/counts; it does not judge usefulness or semantic impact.",
            "Dates are checked only for reversed explicit ranges; future dates are not penalized.",
            "Evidence rectangles cover the source text block, not an exact phrase highlight.",
            "Similar-bullet comparison is limited to the first 200 unique substantive bullets and 10 reported pairs.",
            "No AI, OCR, JD match, resume score, or roast transformation has run.",
        ],
    )
