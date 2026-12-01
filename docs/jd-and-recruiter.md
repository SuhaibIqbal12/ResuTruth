# JD Match and Recruiter View

JD Match keeps the existing lower-case `status` fields for compatibility and adds canonical `classification`: PRESENT_AND_EVIDENCED, PRESENT_WEAK_EVIDENCE, NOT_FOUND or INSUFFICIENT_INFORMATION.

The local parser extracts title, required/preferred technologies and skills, responsibilities, experience expectations and important phrases. A finite alias vocabulary uses word boundaries to avoid Java/JavaScript collisions. Explicit `Required skills:` / `Preferred technologies:` lists also preserve unknown terms such as RabbitMQ, with bounded phrase sizes. It cannot perfectly parse arbitrary prose or infer everything in an unfamiliar role.

Project/work action context is a heuristic evidence signal, skill-list mentions are weak evidence, and uncertain/negated/learning mentions remain insufficient. NOT_FOUND describes the resume, never the person's actual ability. No missing term gets an invented resume quote or bounding box.

Optional semantic relationships use the existing primary AI call, not another request. The model must supply an actual JD quote and resume quote with a constrained relationship label. Both sources must match; every resume relationship additionally goes through the existing Truth Check. Only accepted notes appear as AI interpretations and blue JD findings. They never alter lexical coverage percentages. The same safe placeholders and student/future-graduation protections remain in the shared AI prompt and verifier.

## Local score formulas

- Required Skills Coverage = 100 × (evidenced required count + 0.5 × weak required count) / recognized required count.
- Keyword Coverage = 100 × non-negated matched recognized keywords / recognized JD keywords.
- Project Relevance = 100 × JD skill requirements evidenced in project sections / recognized JD skill requirements. No project section means insufficient information rather than proof of no experience.
- Experience Alignment = min(100, 100 × merged non-overlapping professional work months / requested months). Education is excluded; future expected graduation is not an inconsistency. No recognized dates means unavailable.
- Overall JD Match = weighted mean of available dimensions: required 50, keywords 25, projects 15, experience 10. Available weights are renormalized; missing dimensions are not silently zero.

These percentages describe text evidence coverage, not proficiency or hiring probability. Templates generate questions from actual JD requests and resume examples. They ask the candidate to explain a real technology choice/contribution, never invent project architecture, retrieval benchmarks or results.

## Recruiter View

The dashboard labels it “Likely first-impression signals” and explicitly describes a simulation. Positioning comes from the user's selected role/experience context, labeled as such. Visible applied examples, matched findings, and JD evidence gaps supply strengths, concerns, missing evidence, and interview practice questions. All supplied quotes come from the parsed resume and retain page references. Finding links focus their canonical panel entry.

The most detailed visible project is selected heuristically from bounded project text; this is not a claim about an objective strongest project or a real recruiter's preference. Differentiation prefers a verified-in-context AI strength, otherwise uses a visible applied example. Where evidence is absent, the UI says there is insufficient supported evidence. Students are not criticized for their status, institution, or limited full-time employment. Tone does not change these professional observations.

The default view shows one concise signal for each of the four first-impression questions. An expandable supporting-evidence section contains the full strengths/concerns/gaps, strongest project, differentiation and grounded interview questions.
