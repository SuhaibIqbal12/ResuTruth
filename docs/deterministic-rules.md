# Deterministic rules — Stage 3

No AI provider, semantic-impact evaluation, JD match, arbitrary score, or tone transformation runs here. Every Finding is `DETERMINISTIC`. Role, experience, JD and roast-mode selections are retained without changing findings or metrics.

## Extracted evidence

`ResumeDocument` contains page count, normalized full text, per-page text, text blocks, PDF web-link annotations, and warnings for repaired documents or blank/image-only pages. Block IDs are stable within the input extraction. Each block carries its one-based page number, x0/y0/x1/y1, and matching unrotated page dimensions in points with a top-left origin. Page rotation is retained for future viewer-coordinate transforms. Quotes/rectangles refer to the source block, not exact phrase rectangles.

## Findings and verification

Findings carry id, category, title, severity, type, status, confidence, quote, page, bounding box, explanation, why it matters, suggestion and a user-verification flag. Missing-pattern rules have no fabricated quote or rectangle. Direct string/count/date observations can be `VERIFIED`; missing patterns, guessed section/layout boundaries and highly similar wording use `NEEDS_USER_VERIFICATION`. Verification means support in extracted evidence, not independently verified real-world achievements.

## Rules and thresholds

| Check | Method | Treatment |
| --- | --- | --- |
| Probable sections | Heading aliases, optional inline colon content, unknown short uppercase headings; initial header area treated as probable contact | Known heading confidence 0.85; unknown headings 0.4; inferred header 0.5. Not perfect parsing. |
| Email | Pattern in extracted text | Missing pattern: improvement, asks to inspect original PDF. No ownership verification. |
| Phone | 10–15 digits with supported formatting, checked per text line; obvious year ranges excluded | Missing pattern: improvement. Not country-specific validation. |
| LinkedIn / GitHub | URLs in text and PDF annotations; domain comparison | Missing links: optional informational findings. Domain lookalikes do not count. |
| Portfolio | Other HTTP(S) URLs | Candidate websites only; cannot identify ownership or prove a website is a portfolio. |
| Page count | Document pages | Review if >3; no automatic one- or two-page penalty. Long careers/research CVs may justify length. |
| Density | Extracted words per page | >800 words; page dimensions reported; requires visual review, no visual-readability claim. |
| Long bullet | Recognized bullet prefix and probable lowercase same-block continuation | >50 words; source quote and block rectangle. |
| Long paragraph | Non-bullet extraction block | >100 words; asks user to inspect because PDF layout can merge paragraphs. |
| Empty section | No text between detected headings | Requires review of heading/reading order. |
| Quantification | Supported number+unit/count patterns and currency values | Includes percentages, latency/time units, users, API/endpoints, transactions, tests and similar counts; allows selected modifiers such as REST/active. Plain years/versions excluded. No 'good impact' inference. |
| Repeated verb | First word of detected bullets; supported action-verb list | At least 4 occurrences and at least 50% of all detected bullets. Informational only. |
| Dates | Four-digit year, named month+year, numeric month/year and explicit ranges | Only reversed explicit ranges generate warnings. Unknown month precision never invents order within a year. Future dates, including expected graduation, are never penalized solely for being future. Other date formats may not be recognized. |
| Exact repeated bullet | At least 8 words, case/punctuation/whitespace normalized | Reports repeated wording, not necessarily duplicate achievements. |
| Highly similar bullets | SequenceMatcher character-sequence ratio ≥0.92, length ratios ≥0.85, at least 8 words | Needs review; no semantic-duplication claim. First 200 unique candidates, at most 10 pairs. |

## Metrics

- `page_count`: parsed PDF page count, including blank pages when at least one page contains text.
- `word_count`: regex tokens in normalized extracted text.
- `bullet_count`: recognized bullet lines (symbol or numbered prefix), not every sentence.
- `quantified_bullet_count`: bullets with at least one supported quantity pattern.
- `quantified_bullet_ratio`: count / bullet count, range 0–1; 0 if no bullets. Frontend displays percent.
- `project_count`, `experience_entry_count`: estimated non-bullet header groups within probable project/experience sections; a header following bullets starts a new group. Inline bullet-only descriptions, layout and multi-column order may under/overcount.
- `skill_count`: unique case-normalized comma/semicolon/pipe-separated items within probable skills sections; category labels are removed. This is an estimate, not a standardized skill taxonomy.
- `detected_sections`: unique probable section kinds in extraction order.
- `detected_links`: de-duplicated text/PDF HTTP(S) URLs. External sites are not visited.

## Upload lifetime and limits

Multipart bodies are bounded to 10 MiB plus 96 KiB for the four settings fields and framing, including chunked requests without Content-Length. The actual PDF cap is exactly 10 MiB. Only one file and four text settings are accepted; the optional JD is at most 20,000 characters. Temporary multipart spools are closed through context management even on validation failure. PyMuPDF reads byte buffers and closes documents on success or failure; no permanent PDF, database record, or browser storage entry is created by this flow. Extracted text is returned to the requesting browser, and responses use `Cache-Control: no-store`.

Image-only/blank documents are rejected with an OCR explanation. Partially text-based documents are accepted with blank-page warnings. Repairable PDFs are accepted with a repair warning; unreadable data produces a structured corruption error. Parser exceptions are sanitized. No resume/contact values are intentionally logged by application handlers.

Multi-column ordering, OCR and visual annotation UI remain later work. Deployments will need authentication, rate limits and deployment-level resource controls; this stage supplies a local development flow.
