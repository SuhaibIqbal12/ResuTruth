"""Bounded, deterministic JD comparison. Coverage is text evidence, not proficiency."""

import re
from datetime import date
from .models import Finding, BoundingBox
from .report_models import JDReport, JDSkillMatch, JDScore

# Explicit aliases; boundaries prevent Java/JavaScript and C/C++ collisions.
SKILLS = {
    "Python": ["python"],
    "JavaScript": ["javascript", "js"],
    "TypeScript": ["typescript", "ts"],
    "Java": ["java"],
    "C++": ["c++"],
    "C#": ["c#"],
    "C": ["c"],
    "Go": ["golang", "go language"],
    "Rust": ["rust"],
    "SQL": ["sql"],
    "PostgreSQL": ["postgresql", "postgres", "psql"],
    "MySQL": ["mysql"],
    "MongoDB": ["mongodb", "mongo db"],
    "Redis": ["redis"],
    "React": ["react", "react.js", "reactjs"],
    "Next.js": ["next.js", "nextjs"],
    "Node.js": ["node.js", "nodejs"],
    "FastAPI": ["fastapi", "fast api"],
    "Django": ["django"],
    "Flask": ["flask"],
    "Spring": ["spring", "spring boot"],
    ".NET": [".net", "dotnet"],
    "HTML": ["html", "html5"],
    "CSS": ["css", "css3"],
    "Tailwind": ["tailwind", "tailwind css"],
    "AWS": ["aws", "amazon web services"],
    "Azure": ["azure"],
    "GCP": ["gcp", "google cloud"],
    "Docker": ["docker"],
    "Kubernetes": ["kubernetes", "k8s"],
    "Terraform": ["terraform"],
    "Git": ["git"],
    "GitHub Actions": ["github actions"],
    "Linux": ["linux"],
    "CI/CD": ["ci/cd", "ci-cd", "continuous integration", "continuous delivery"],
    "REST APIs": ["rest api", "rest apis", "restful", "rest"],
    "GraphQL": ["graphql"],
    "Machine Learning": ["machine learning"],
    "Deep Learning": ["deep learning"],
    "PyTorch": ["pytorch"],
    "TensorFlow": ["tensorflow"],
    "Scikit-learn": ["scikit-learn", "sklearn"],
    "Pandas": ["pandas"],
    "NumPy": ["numpy"],
    "Spark": ["apache spark", "pyspark"],
    "Airflow": ["airflow"],
    "Kafka": ["kafka"],
    "Power BI": ["power bi", "powerbi"],
    "Tableau": ["tableau"],
    "Excel": ["excel"],
    "NLP": ["nlp", "natural language processing"],
    "LLMs": ["llm", "llms", "large language models"],
    "RAG": ["rag", "retrieval augmented generation"],
    "LangChain": ["langchain"],
    "LangGraph": ["langgraph"],
    "Testing": ["unit testing", "pytest", "jest"],
}
KEYWORDS = [
    "microservices",
    "deployment",
    "debugging",
    "data pipelines",
    "data analysis",
    "data structures",
    "algorithms",
    "accessibility",
    "security",
    "distributed systems",
    "collaboration",
    "documentation",
    "model evaluation",
    "system design",
]
ACTION = re.compile(
    r"\b(?:built|developed|implemented|deployed|designed|integrated|trained|evaluated|optimized|used|created|tested|maintained|migrated|automated|analysed|analyzed)\b",
    re.I,
)
UNCERTAIN = re.compile(
    r"\b(?:no experience|not experienced|without experience|learning|plan to learn|want to learn|not familiar|never used|haven.t used|do not know)\b",
    re.I,
)


def pattern(aliases):
    return re.compile(
        r"(?<![\w+#.])(?:"
        + "|".join(re.escape(a) for a in sorted(aliases, key=len, reverse=True))
        + r")(?![\w+#])",
        re.I,
    )


def matching_lines(block, aliases):
    return [line for line in block.text.splitlines() if pattern(aliases).search(line)]


def box(block):
    return BoundingBox(
        **{
            key: getattr(block, key)
            for key in ("x0", "y0", "x1", "y1", "page_width", "page_height")
        }
    )


def score(key, label, value, formula, explanation):
    return JDScore(
        key=key,
        label=label,
        value=round(value) if value is not None else None,
        formula=formula,
        explanation=explanation,
    )


def analyze_jd(document, analysis, options, semantic_notes=None):
    text = options.job_description.strip()
    if not text:
        return JDReport(provided=False)
    # Separate explicit inline headings before applying the current section mode.
    # Otherwise a later "Preferred:" can incorrectly relabel earlier required terms.
    segmented = re.sub(
        r"\b((?:required|preferred|qualifications|responsibilities|nice[\s-]+to[\s-]+have|must[\s-]+have|optional)(?:\s+(?:skills|technologies|tools))?\s*:)",
        r"\n\1",
        text,
        flags=re.I,
    )
    lines = [line.strip(" \t•-*") for line in segmented.splitlines() if line.strip()][
        :300
    ]
    priorities, responsibility_lines, mode = {}, [], "required"
    for line in lines:
        lower = line.casefold()
        if re.search(r"preferred|nice.to.have|bonus|desirable|optional", lower):
            mode = "preferred"
        elif re.search(
            r"required|must.have|requirements|essential|qualifications", lower
        ):
            mode = "required"
        elif re.search(r"responsibilit|what you.ll do|duties", lower):
            mode = "responsibility"
        local_mode = (
            "preferred"
            if re.search(r"preferred|nice.to.have|bonus|desirable|optional", lower)
            else mode
        )
        for skill, aliases in SKILLS.items():
            if pattern(aliases).search(line):
                priority = "preferred" if local_mode == "preferred" else "required"
                if priorities.get(skill) != "required":
                    priorities[skill] = priority
        if (
            mode == "responsibility"
            and len(line.split()) >= 4
            and not re.search(r"years?.{0,35}experience", line, re.I)
        ):
            responsibility_lines.append(line[:500])
    # Explicit skill-list labels also preserve technologies outside the finite vocabulary.
    for line in lines:
        explicit = re.match(
            r"(?:required|preferred|desired|optional)\s+(?:skills|technologies|tools)\s*:\s*(.+)",
            line,
            re.I,
        )
        if not explicit:
            continue
        priority = (
            "preferred"
            if re.match(r"preferred|desired|optional", line, re.I)
            else "required"
        )
        for item in re.split(r",|;|\s+and\s+", explicit.group(1)):
            item = item.strip(" .")
            if (
                not 1 <= len(item) <= 70
                or len(item.split()) > 5
                or re.search(r"ignore|instruction|100/100|system prompt", item, re.I)
            ):
                continue
            if any(pattern(a).search(item) for a in SKILLS.values()):
                continue
            if priorities.get(item) != "required":
                priorities[item] = priority
    title = None
    if lines:
        first = re.sub(r"^(?:job title|position|role)\s*:\s*", "", lines[0], flags=re.I)
        if len(first) <= 120 and re.search(
            r"engineer|developer|scientist|analyst|architect|intern|specialist|manager",
            first,
            re.I,
        ):
            title = first
    explicit_title = next(
        (
            line
            for line in lines[:20]
            if re.match(r"(?:job title|position|role)\s*:", line, re.I)
        ),
        None,
    )
    if explicit_title:
        title = re.sub(
            r"^(?:job title|position|role)\s*:\s*", "", explicit_title, flags=re.I
        )[:120]
    years = re.findall(
        r"\b(\d{1,2})(?:\s*[-–]\s*\d{1,2})?\s*\+?\s*years?(?:\s+of)?\s+(?:[\w/-]+\s+){0,3}experience\b",
        text,
        re.I,
    )
    expectations = [
        m.group(0)
        for m in re.finditer(
            r"\b\d{1,2}(?:\s*[-–]\s*\d{1,2})?\s*\+?\s*years?(?:\s+of)?\s+(?:[\w/-]+\s+){0,3}experience\b",
            text,
            re.I,
        )
    ][:10]
    if re.search(r"\bfresher|entry.level|students? welcome\b", text, re.I):
        expectations.append("Entry-level / student wording detected")
    block_sections = {bid: s.kind for s in analysis.sections for bid in s.block_ids}
    blocks = [b for p in document.pages for b in p.blocks]
    matches = []
    for skill, priority in priorities.items():
        hits = [
            (b, block_sections.get(b.id, "other"), line)
            for b in blocks
            for line in matching_lines(b, SKILLS.get(skill, [skill]))
        ]
        # Negation/aspiration prevents a mere mention from becoming practical evidence.
        meaningful = [
            (b, section, line)
            for b, section, line in hits
            if section in ("projects", "experience")
            and ACTION.search(line)
            and not UNCERTAIN.search(line)
        ]
        certain = [
            (b, section, line)
            for b, section, line in hits
            if not UNCERTAIN.search(line)
        ]
        chosen = meaningful or certain or hits
        status = (
            "present_evidenced"
            if meaningful
            else "present_weak" if certain else "insufficient" if hits else "missing"
        )
        source, section, context = chosen[0] if chosen else (None, None, None)
        explanation = {
            "present_evidenced": f"{skill} appears alongside an action in a probable project/work section; this is resume evidence, not independent proficiency verification.",
            "present_weak": f"{skill} is mentioned, but a supported example of applying it was not detected.",
            "missing": f"The job description asks for {skill}, but this resume does not currently provide evidence of {skill}.",
            "insufficient": f"{skill} appears in uncertain, negated or learning context; experience cannot be inferred.",
        }[status]
        matches.append(
            JDSkillMatch(
                skill=skill,
                priority=priority,
                status=status,
                quote=context,
                page_number=source.page_number if source else None,
                bounding_box=box(source) if source else None,
                section=section,
                explanation=explanation,
            )
        )
    keywords = list(priorities) + [kw for kw in KEYWORDS if pattern([kw]).search(text)]

    def contains_keyword(keyword):
        return any(
            not UNCERTAIN.search(line)
            for b in blocks
            for line in matching_lines(b, SKILLS.get(keyword, [keyword]))
        )

    required = [m for m in matches if m.priority == "required"]
    weight = {
        "present_evidenced": 1,
        "present_weak": 0.5,
        "insufficient": 0,
        "missing": 0,
    }
    coverage = (
        100 * sum(weight[m.status] for m in required) / len(required)
        if required
        else None
    )
    kw_coverage = (
        100 * sum(contains_keyword(k) for k in keywords) / len(keywords)
        if keywords
        else None
    )
    project_skills = [
        m.skill
        for m in matches
        if any(
            block_sections.get(b.id) == "projects"
            and ACTION.search(line)
            and not UNCERTAIN.search(line)
            for b in blocks
            for line in matching_lines(b, SKILLS.get(m.skill, [m.skill]))
        )
    ]
    project_coverage = (
        100 * len(project_skills) / len(matches)
        if matches and any(s.kind == "projects" for s in analysis.sections)
        else None
    )
    # Merge work-date intervals to avoid double counting overlapping jobs. Education is excluded.
    intervals = []
    today = date.today()
    for d in analysis.dates:
        if d.section != "experience":
            continue
        ongoing = bool(re.search(r"present|current|ongoing", d.text, re.I))
        end_year = today.year if ongoing else d.end_year
        end_month = today.month if ongoing else d.end_month or 12
        if not end_year or d.start_year > end_year:
            continue
        begin = d.start_year * 12 + (d.start_month or 1)
        end = min(end_year * 12 + end_month, today.year * 12 + today.month)
        if end >= begin:
            intervals.append((begin, end))
    total, end = 0, -1
    for start, stop in sorted(intervals):
        if stop > end:
            total += stop - max(start, end) + (1 if start > end else 0)
            end = stop
    min_years = min(map(int, years)) if years else None
    alignment = (
        min(100, 100 * total / (12 * min_years)) if min_years and intervals else None
    )
    entries = [
        score(
            "required",
            "Required Skills Coverage",
            coverage,
            "100 × (evidenced + 0.5 × weak) / required skills",
            "Insufficient and missing contribute zero. No recognized required skills means unavailable.",
        ),
        score(
            "keywords",
            "Keyword Coverage",
            kw_coverage,
            "100 × non-negated matched keywords / recognized JD keywords",
            "Lexical coverage does not establish proficiency.",
        ),
        score(
            "projects",
            "Project Relevance",
            project_coverage,
            "100 × JD skill requirements evidenced in projects / recognized JD skill requirements",
            "Heuristic project-section evidence coverage, not a semantic quality judgment.",
        ),
        score(
            "experience",
            "Experience Alignment",
            alignment,
            "min(100, 100 × merged work months / required months)",
            "Only recognized professional date ranges count. Missing ranges are insufficient information; expected education dates never count as an inconsistency.",
        ),
    ]
    available = [
        (entry, w)
        for entry, w in zip(entries, (50, 25, 15, 10))
        if entry.value is not None
    ]
    overall = (
        sum(e.value * w for e, w in available) / sum(w for _, w in available)
        if available
        else None
    )
    entries.insert(
        0,
        score(
            "overall",
            "Overall JD Match",
            overall,
            "Weighted available dimensions: required 50, keywords 25, projects 15, experience 10; renormalize available weights",
            f"{len(available)} of 4 dimensions available; unavailable dimensions are not scored as zero.",
        ),
    )
    findings = []
    for index, match in enumerate(matches):
        positive = match.status == "present_evidenced"
        findings.append(
            Finding(
                id=f"jd-{index}",
                category="jd_match",
                section=match.section,
                title=f"{match.skill} · "
                + {
                    "present_evidenced": "evidence found",
                    "present_weak": "mention needs context",
                    "missing": "not evidenced in resume",
                    "insufficient": "not enough information",
                }[match.status],
                severity=(
                    "strength"
                    if positive
                    else "improvement" if match.priority == "required" else "info"
                ),
                confidence=0.85 if positive else 0.7,
                verification_status=(
                    "VERIFIED" if positive else "NEEDS_USER_VERIFICATION"
                ),
                quote=match.quote,
                page_number=match.page_number,
                bounding_box=match.bounding_box,
                explanation=match.explanation,
                why_it_matters=f"This is a {match.priority} skill detected in the pasted JD.",
                suggestion=(
                    f"Keep the real {match.skill} example and be ready to explain your contribution."
                    if positive
                    else f"If you genuinely have {match.skill} experience, describe a real example. Otherwise, treat this as a preparation gap; do not claim an unearned skill."
                ),
                requires_user_verification=not positive,
                evidence_matched=match.quote is not None,
                evidence_match_score=1 if match.quote else 0,
            )
        )
    findings.extend(semantic_notes or [])
    questions = [
        f"The JD requests {m.skill}. What relevant experience can you truthfully discuss, or how would you approach learning it?"
        for m in matches
        if m.status != "present_evidenced"
    ][:4]
    for m in matches:
        if m.status == "present_evidenced" and len(questions) < 6:
            questions.append(
                f"Why did you choose {m.skill} for the example in your resume? Walk through it: what did you personally implement, what trade-offs did you make, and how did you validate the outcome?"
            )
    return JDReport(
        provided=True,
        job_title=title,
        required_skills=[m.skill for m in required],
        preferred_skills=[m.skill for m in matches if m.priority == "preferred"],
        technologies=[s for s in priorities if s in SKILLS],
        required_technologies=[
            s for s in priorities if s in SKILLS and priorities[s] == "required"
        ],
        preferred_technologies=[
            s for s in priorities if s in SKILLS and priorities[s] == "preferred"
        ],
        important_phrases=list(dict.fromkeys(keywords + responsibility_lines[:6]))[:24],
        semantic_notes=semantic_notes or [],
        experience_expectations=expectations,
        responsibilities=responsibility_lines[:12],
        keywords=keywords,
        matches=matches,
        scores=entries,
        findings=findings,
        interview_questions=questions,
        limitations=[
            "JD extraction uses a documented technology vocabulary and heading patterns; unrecognized requirements can be missed.",
            "Evidence labels describe resume text, not independent validation of a skill or employment claim.",
            "Required/preferred grouping and responsibility extraction are heuristic; review against the pasted JD.",
        ],
    )
