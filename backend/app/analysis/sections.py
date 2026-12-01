"""Heading-driven section parsing. Reading order and entry detection are heuristic."""

from dataclasses import dataclass, field
import re
from ..models import ResumeDocument, ResumeTextBlock, DetectedSection, SectionKind

ALIASES: dict[str, SectionKind] = {}
for kind, headings in {
    "contact": [
        "contact",
        "contact information",
        "contact details",
        "personal information",
    ],
    "summary": [
        "summary",
        "profile",
        "professional summary",
        "professional profile",
        "career objective",
        "objective",
        "about me",
    ],
    "education": [
        "education",
        "academic background",
        "academic qualifications",
        "educational qualifications",
        "qualifications",
    ],
    "experience": [
        "experience",
        "work experience",
        "professional experience",
        "employment",
        "employment history",
        "work history",
        "internships",
        "internship experience",
        "relevant experience",
    ],
    "projects": [
        "projects",
        "personal projects",
        "academic projects",
        "selected projects",
        "technical projects",
        "key projects",
    ],
    "skills": [
        "skills",
        "technical skills",
        "key skills",
        "core competencies",
        "technologies",
        "skills and technologies",
        "technical expertise",
    ],
    "certifications": [
        "certifications",
        "certificates",
        "licenses and certifications",
        "certifications and training",
    ],
    "achievements": [
        "achievements",
        "awards",
        "honors",
        "honours",
        "awards and achievements",
        "honors and awards",
        "accomplishments",
    ],
    "publications": ["publications", "research", "research publications", "papers"],
    "other": [
        "interests",
        "hobbies",
        "languages",
        "volunteering",
        "extracurricular activities",
        "references",
    ],
}.items():
    for heading in headings:
        ALIASES[heading] = kind


def normalize_heading(text: str) -> str:
    return re.sub(
        r"\s+",
        " ",
        text.lower().replace("&", "and").replace("/", " ").strip(" :.-–—\t"),
    )


@dataclass
class SourceLine:
    text: str
    block: ResumeTextBlock


@dataclass
class Section:
    kind: SectionKind
    heading_line: SourceLine | None
    lines: list[SourceLine] = field(default_factory=list)
    confidence: float = 0.85

    def to_model(self, index: int) -> DetectedSection:
        sources = ([self.heading_line] if self.heading_line else []) + self.lines
        return DetectedSection(
            id=f"section-{index + 1}",
            kind=self.kind,
            heading=self.heading_line.text if self.heading_line else None,
            page_number=sources[0].block.page_number if sources else 1,
            confidence=self.confidence,
            text="\n".join(line.text for line in self.lines).strip(),
            block_ids=list(dict.fromkeys(line.block.id for line in sources)),
        )


def parse_sections(document: ResumeDocument) -> list[Section]:
    sections = [Section("contact", None, confidence=0.5)]
    for page in document.pages:
        for block in page.blocks:
            for text in block.text.splitlines():
                line = SourceLine(text.strip(), block)
                heading_part, sep, remainder = text.partition(":")
                kind = ALIASES.get(normalize_heading(text))
                inline = False
                if kind is None and sep:
                    kind = ALIASES.get(normalize_heading(heading_part))
                    inline = kind is not None
                if (
                    sep
                    and sections[-1].kind == "skills"
                    and normalize_heading(heading_part) in {"languages", "technologies"}
                ):
                    # Skills sublabels such as 'Languages: Python' are content, not new sections.
                    kind, inline = None, False
                if (
                    kind is None
                    and len(sections) > 1
                    and text.isupper()
                    and re.fullmatch(r"[A-Z &]{3,40}", text)
                    and len(text.split()) <= 4
                ):
                    kind = "other"
                if kind is not None:
                    sections.append(
                        Section(
                            kind,
                            line,
                            confidence=(
                                0.85
                                if normalize_heading(heading_part) in ALIASES
                                else 0.4
                            ),
                        )
                    )
                    if inline and remainder.strip():
                        sections[-1].lines.append(SourceLine(remainder.strip(), block))
                else:
                    sections[-1].lines.append(line)
    return [s for s in sections if s.heading_line or any(line.text for line in s.lines)]
