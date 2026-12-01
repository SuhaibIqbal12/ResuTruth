# Score and JD methods — version 1.0

These are documented editorial estimates. They are not commercial ATS scores, hiring probabilities or independent checks of a candidate's honesty. No AI-generated percentage is accepted.

## AI evidence rubric

The same primary AI request returns findings and an optional rubric array. Each rubric entry has dimension, integer level 0–4, confidence, an exact quote and rationale. At most ten entries are accepted by Pydantic, with one usable entry per dimension retained. Confidence must be at least 0.6. Every entry is converted to a neutral finding and checked by the existing Truth Check matcher/contradiction verifier before it can influence scores. Fabricated quotes, contradictory claims, unsupported numeric assertions, outside-world verification requirements and duplicate dimensions cannot increase scoring weight.

Levels are normalized locally as `R = 25 × level`. Anchors: 0=no clear detail in this passage; 1=limited specificity; 2=partial/mixed support; 3=specific supported description; 4=specific description with relevant context, method and outcome. These are judgments about matched passages, not exhaustive whole-document assessments.

Dimensions emphasize:

- Clarity: specificity and understandable contribution.
- Impact: explained outcomes, including qualitative outcomes; numbers alone earn no credit.
- Technical depth: methods and trade-offs, not a technology list.
- Role alignment: supplied target role/JD, without invented requirements.
- Credibility: internal consistency/attribution only. The existing Truth Check conservatively marks credibility judgments as requiring user verification; those samples are excluded from numerical scoring. The current credibility estimate therefore uses local consistency checks.

AI can omit an unsupported dimension. Missing or rejected rubric entries do not become zero. They remain unavailable or use the explicitly defined local component below. No extra AI request is made for scoring, JD metrics or tone changes.

## Resume scores

All values are rounded to the nearest integer and bounded 0–100.

| Dimension | Formula | Interpretation |
|---|---|---|
| ATS | Selectable-text pages fraction ×25 + email15 + phone10 + detected heading coverage×25 + length allowance | Structural text compatibility only. Heading coverage checks education, skills, and projects-or-experience (one point each, divided by3). Length allowance is25 for ≤2 pages and ≥120 words;15 for other ≤3-page documents;5 otherwise. No deduction for missing optional links. |
| Clarity | Local=100−min(24,8×long bullets)−min(24,8×long blocks)−min(24,8×repetition findings)−min(20,10×empty sections). If rubric exists: 70% local +30% R. | Uses the existing >50-word bullet and >100-word block rules. Fewer than30 words makes clarity unavailable. PDF extraction can merge paragraphs; inspect original evidence. |
| Impact | Accepted impact rubric R | Unavailable without accepted rubric. Quantified-bullet percentage is not treated as impact quality. |
| Technical Depth | Accepted depth rubric R | Unavailable without accepted rubric. |
| Job Relevance | With JD and role rubric: 70% JD overall +30% role R. Otherwise available JD or role-rubric value. | A target-role rubric without a JD is not a JD match score. Unavailable if neither source exists. |
| Credibility | Consistency=100−min(60,20×meaningful date inconsistencies)−min(20,5×repetition findings). Requires recognized dates or a usable rubric. | Internal document consistency only; future expected graduation has no automatic deduction. Outside-world credibility judgments are excluded. |
| Overall | Available weighted mean: ATS20, Impact20, Clarity20, Depth20, Relevance15, Credibility5 | Unavailable dimensions are excluded and weights renormalized. Assessed weight is disclosed. A high partial score is not a complete review. |

The code retains a 70/30 blend hook for a usable internal-consistency rubric, but the current conservative verifier excludes credibility-category rubric judgments. No truthfulness score is inferred from missing AI data.

## Deterministic JD extraction

Local vocabulary and explicit aliases recognize common languages, frameworks, cloud/data/AI tools and technical keywords. Word boundaries prevent Java/JavaScript, SQL/PostgreSQL and C/C++ false equivalence. Aliases normalize spelling, such as PostgreSQL/Postgres, AWS/Amazon Web Services and Kubernetes/k8s. Explicit required/preferred skill-list labels also preserve bounded unknown terms. Other unfamiliar prose can be missed; optional evidence-checked semantic notes supplement the local parser without changing percentages.

Heading patterns classify required/preferred terms. Terms in responsibilities or otherwise unqualified sections default to required, while preferred/nice-to-have/bonus/optional wording marks preferred. Repeated required mentions take priority. First-line role patterns and explicit Job Title/Role/Position labels identify a probable job title; otherwise it remains unavailable. Responsibility-section lines and recognizable year expectations are preserved. The dashboard exposes extraction so the user can compare it with the actual JD.

## JD evidence statuses

| Status | Rule |
|---|---|
| Present and evidenced | Recognized term appears alongside an action verb in a probable project/work source block, without a detected negation/learning cue. This is a heuristic resume evidence signal, not proof of proficiency. |
| Present but weakly evidenced | Non-negated mention exists, but no supported application pattern was found. |
| Missing from resume | No recognized term/alias was found in the extracted resume blocks. It does not establish that the person lacks the skill. |
| Not enough information | Mentions are restricted to recognized negation, uncertainty or learning context. |

Positive JD findings are deterministic observations labeled Verified for the matched text pattern. Gaps/weak evidence require user verification and never recommend claiming an unearned skill. Missing items have no resume quote or PDF box. Blue annotations exist only for findings anchored in actual resume text.

## JD coverage metrics

| Metric | Formula |
|---|---|
| Required Skills Coverage | 100×(evidenced +0.5×weak) / recognized required terms. Missing/insufficient contribute0. No recognized required terms → unavailable. |
| Keyword Coverage | 100×non-negated recognized matched keywords / recognized JD keywords. Lexical presence is not proficiency. |
| Project Relevance | 100×recognized JD skill requirements evidenced with an action in projects / recognized JD skill requirements. No project section or recognized terms → unavailable. |
| Experience Alignment | min(100,100×merged professional work months / requested months). Overlapping work ranges are merged, explicit Present endpoints use the current month, future endpoints are capped at today, single dates and unusable/reversed intervals are excluded. Year-only endpoints use January/December estimates. Education dates are excluded. Missing reliable ranges/requested years → unavailable. |
| Overall JD Match | Available weighted mean of rounded metrics: required50, keywords25, projects15, experience10. Missing metrics are excluded, not zero. |

Multiple numeric experience requirements use the minimum recognized requested years; this can miss role-specific nuances and must be reviewed against the original JD. A missing professional date range never automatically becomes zero for a student. Projects can provide practical technology evidence for students/freshers.

Interview practice prompts are templates grounded in detected gaps and matched resume claims. They do not claim actual recruiters will ask those questions.

## Tone and visual presentation

Tone transformations are pure functions returning new presentation strings. Canonical titles, explanations, suggestions, evidence, page/box, severity, confidence, verification status and scores remain intact; playful prefaces and margin callouts change. No extra provider calls occur.

The original local File is rendered by PDF.js. Parser boxes use top-left unrotated coordinates; rotation-aware ratios map them to displayed pages, including viewport scaling, crop dimensions and device pixel ratio. Priority selection shows at most three nonduplicate anchored blocks per page; selecting another finding replaces a mark so it remains reachable. No anchor is invented for missing facts or document-level findings. Text stays in the analysis panel when a PDF cannot render.

Printing includes the visible page and dashboard. It is not persistent sharing or an annotated-PDF export.
