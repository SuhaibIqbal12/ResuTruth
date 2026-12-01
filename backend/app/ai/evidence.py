"""Conservative quote matching. Match evidence, never label AI judgment as fact."""

from dataclasses import dataclass
from difflib import SequenceMatcher
import re
import unicodedata
from ..models import ResumeDocument, ResumeTextBlock

BULLETS = set("•●▪◦‣∙·")
NEGATIONS = {
    "no",
    "not",
    "never",
    "without",
    "cannot",
    "cant",
    "don't",
    "doesn't",
    "didn't",
}


def normalize_with_map(text: str) -> tuple[str, list[int]]:
    # Preserve positions in the original string while normalizing extraction artifacts.
    removed = set()
    for match in re.finditer(r"(?<=[^\W\d_])-[ \t]*\r?\n[ \t]*(?=[^\W\d_])", text):
        removed.update(range(match.start(), match.end()))
    for match in re.finditer(r"(?m)^\s*[-*]\s+", text):
        removed.update(range(match.start(), match.end()))
    chars, offsets = [], []
    translation = str.maketrans(
        {"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-"}
    )
    for i, char in enumerate(text):
        if i in removed:
            continue
        for ch in unicodedata.normalize("NFKC", char).casefold().translate(translation):
            ch = " " if ch.isspace() or ch in BULLETS else ch
            if ch == " " and (not chars or chars[-1] == " "):
                continue
            chars.append(ch)
            offsets.append(i)
    if chars and chars[-1] == " ":
        chars.pop()
        offsets.pop()
    return "".join(chars), offsets


def normalize(text: str) -> str:
    return normalize_with_map(text)[0]


def numbers(text: str) -> list[str]:
    return re.findall(r"\b\d+(?:[.,]\d+)?\s*%?", normalize(text))


@dataclass
class EvidenceMatch:
    matched: bool = False
    score: float = 0.0
    method: str | None = None
    quote: str | None = None
    block: ResumeTextBlock | None = None
    block_ids: list[str] | None = None


def original_span(raw: str, mapping: list[int], start: int, end: int) -> str:
    return raw[mapping[start] : mapping[end - 1] + 1]


def safe_fuzzy_tokens(a: str, b: str) -> bool:
    ta = re.findall(r"[\w'+#%]+", a)
    tb = re.findall(r"[\w'+#%]+", b)
    if len(ta) != len(tb) or numbers(a) != numbers(b):
        return False
    if {t for t in ta if t in NEGATIONS} != {t for t in tb if t in NEGATIONS}:
        return False
    changed = [(x, y) for x, y in zip(ta, tb) if x != y]
    # Only one long-word typo; never accept altered skills/acronyms/numbers/negation.
    return len(changed) <= 1 and all(
        min(len(x), len(y)) >= 6 and SequenceMatcher(None, x, y).ratio() >= 0.85
        for x, y in changed
    )


def match_evidence(quote: str, document: ResumeDocument) -> EvidenceMatch:
    needle = normalize(quote)
    if len(needle) < 4:
        return EvidenceMatch()
    blocks = [b for p in document.pages for b in p.blocks]
    exact = []
    for block in blocks:
        haystack, mapping = normalize_with_map(block.text)
        start = haystack.find(needle)
        if start >= 0:
            exact.append(
                (
                    len(haystack),
                    block,
                    original_span(block.text, mapping, start, start + len(needle)),
                )
            )
    if exact:
        _, block, source = min(exact, key=lambda item: item[0])
        return EvidenceMatch(True, 1.0, "exact_block", source, block, [block.id])
    # Match across adjacent blocks in extraction order, attach the block with most overlap.
    parts, ranges, position = [], [], 0
    for block in blocks:
        parts.append(block.text)
        ranges.append((position, position + len(block.text), block))
        position += len(block.text) + 2
    raw = "\n\n".join(parts)
    haystack, mapping = normalize_with_map(raw)
    start = haystack.find(needle)
    if start >= 0:
        first, last = mapping[start], mapping[start + len(needle) - 1] + 1
        overlaps = [
            (min(last, end) - max(first, begin), block)
            for begin, end, block in ranges
            if begin < last and end > first
        ]
        if overlaps:
            block = max(overlaps, key=lambda item: item[0])[1]
            return EvidenceMatch(
                True,
                1.0,
                "exact_document",
                raw[first:last],
                block,
                [b.id for _, b in overlaps],
            )
    if len(needle) < 30 or len(needle.split()) < 5 or len(needle.split()) > 100:
        return EvidenceMatch()
    # A bounded fuzzy search allows extraction spacing and a single long-word typo only.
    count = len(needle.split())
    best, visited = EvidenceMatch(), 0
    for block in blocks[:1000]:
        text, offsets = normalize_with_map(block.text)
        tokens = list(re.finditer(r"\S+", text))
        for i in range(len(tokens)):
            visited += 1
            if visited > 12000:
                return best
            for size in range(max(1, count - 3), count + 4):
                if i + size > len(tokens):
                    continue
                begin, end = tokens[i].start(), tokens[i + size - 1].end()
                candidate = text[begin:end]
                # Compact equality is restricted to identical characters apart from spacing.
                spacing = re.sub(r"\s", "", candidate) == re.sub(r"\s", "", needle)
                if spacing:
                    score = 0.99
                elif safe_fuzzy_tokens(needle, candidate):
                    score = SequenceMatcher(
                        None, needle, candidate, autojunk=False
                    ).ratio()
                else:
                    continue
                if score >= 0.94 and score > best.score:
                    best = EvidenceMatch(
                        True,
                        score,
                        "spacing_block" if spacing else "fuzzy_block",
                        original_span(block.text, offsets, begin, end),
                        block,
                        [block.id],
                    )
    return best
