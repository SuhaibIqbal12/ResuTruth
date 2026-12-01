"use client";
import Link from "next/link";
import { VerificationBadge } from "./verification-badge";
import { RecruiterView } from "./recruiter-view";
import dynamic from "next/dynamic";
import { useEffect, useState } from "react";
import {
  ArrowLeft,
  ArrowUpRight,
  Check,
  CheckCircle2,
  Flame,
  AlertTriangle,
  Info,
  Target,
  Printer,
  Eye,
  EyeOff,
  ChevronDown,
} from "lucide-react";
import type { AnalysisResponse, Finding } from "@/lib/analysis";
import { ROAST_MODES } from "@/lib/analysis";
import {
  FILTERS,
  matchesFilter,
  groupFor,
  colorFor,
  wording,
  type Tone,
  type Filter,
} from "@/lib/results";
const PdfViewer = dynamic(
  () => import("./pdf-viewer").then((m) => m.PdfViewer),
  {
    ssr: false,
    loading: () => (
      <div className="viewer-skeleton" aria-label="Loading PDF viewer" />
    ),
  },
);
export function ResultsDashboard({
  result,
  file,
  onReset,
}: {
  result: AnalysisResponse;
  file: File;
  onReset: () => void;
}) {
  const [mobileView, setMobileView] = useState<"resume" | "analysis">("resume");
  const [tone, setTone] = useState<Tone>(result.options.roast_mode);
  const [page, setPage] = useState(1);
  const [filter, setFilter] = useState<Filter>("All");
  const [selected, setSelected] = useState<string | null>(null);
  const [annotations, setAnnotations] = useState(true);
  const [announcement, setAnnouncement] = useState("");
  const findings = [
    ...result.verified_analysis.deterministic_findings,
    ...result.verified_analysis.ai_findings,
    ...result.jd_match.findings,
  ];
  const filtered = findings.filter((f) => matchesFilter(f, filter));
  const overall = result.scores.cards.find((c) => c.key === "overall");
  useEffect(() => {
    document.getElementById("result-title")?.focus({ preventScroll: true });
    window.scrollTo({ top: 0, behavior: "instant" });
  }, []);
  function focusFinding(id: string) {
    setMobileView("analysis");
    setFilter("All");
    setSelected(id);
    requestAnimationFrame(() => {
      const item = document.getElementById("finding-" + id);
      item?.scrollIntoView({ behavior: "auto", block: "nearest" });
      item?.focus({ preventScroll: true });
    });
    setAnnouncement("Finding selected in the analysis panel.");
  }
  function focusSource(f: Finding) {
    if (f.bounding_box) setMobileView("resume");
    setSelected(f.id);
    if (f.page_number && f.bounding_box) {
      setPage(f.page_number);
      setAnnotations(true);
      setAnnouncement(`Highlighted source on page ${f.page_number}.`);
      document
        .getElementById("resume-evidence")
        ?.scrollIntoView({ behavior: "auto", block: "start" });
    } else
      setAnnouncement(
        "This finding has no exact source location. Review it in the panel.",
      );
  }
  const groups = ["Critical", "Improve", "Strengths", "Job-specific"] as const;
  const state =
    result.ai_status.state === "complete"
      ? "Evidence checked"
      : result.ai_status.state === "filtered"
        ? "AI feedback filtered"
        : "Deterministic analysis ready";
  return (
    <section className="results-shell" aria-labelledby="result-title">
      <div className="result-topline">
        <button className="text-button" type="button" onClick={onReset}>
          <ArrowLeft size={15} /> New analysis / edit context
        </button>
        {result.usage?.analysis_id && <Link className="text-button" href={`/dashboard/${result.usage.analysis_id}`}>Open saved summary →</Link>}
        <span className="analysis-status">
          <span className="live-dot" />
          {state}
        </span>
      </div>
      <header className="dashboard-heading">
        <div>
          <p className="eyebrow">RESUTRUTH / THE RECEIPTS</p>
          <h1 id="result-title" tabIndex={-1}>
            The truth is
            <br />
            <em>in the details.</em>
          </h1>
          <p>
            {result.options.target_role}
            <span> / </span>
            {result.options.experience_level}
          </p>
        </div>
        <div className="overall-stamp">
          <span>TRUTH SCORE</span>
          <strong>
            {overall?.value ?? "—"}
            <small>/100</small>
          </strong>
          <span>
            {result.scores.provisional
              ? "PROVISIONAL ESTIMATE"
              : "EDITORIAL ESTIMATE"}
          </span>
        </div>
      </header>
      {result.ai_status.warning && (
        <div className="dashboard-notice" role="status">
          <Info size={16} />
          <span>{result.ai_status.warning}</span>
        </div>
      )}
      {result.ai_status.input_truncated && (
        <div className="dashboard-notice">
          <Info size={16} />
          <span>
            AI reviewed a limited portion of the text. Local resume and JD
            checks used the full extracted content.
          </span>
        </div>
      )}
      {result.document.warnings.map((w) => (
        <div key={w} className="dashboard-notice">
          <AlertTriangle size={16} />
          {w}
        </div>
      ))}
      <div className="score-strip" aria-label="Resume scores">
        {result.scores.cards.map((card) => (
          <details
            key={card.key}
            className={`score-cell ${card.key === "overall" ? "score-overall" : ""}`}
          >
            <summary>
              <span>{card.label}</span>
              <strong>{card.value ?? "—"}</strong>
              <span className="score-meter">
                <i style={{ width: (card.value ?? 0) + "%" }} />
              </span>
              <small>
                {card.value === null
                  ? "Not enough evidence"
                  : card.rubric_samples
                    ? "Includes AI rubric"
                    : "Local estimate"}{" "}
                <ChevronDown size={10} />
              </small>
            </summary>
            <div className="score-explanation">
              <b>How this is calculated</b>
              <p>{card.formula}</p>
              <p>{card.explanation}</p>
            </div>
          </details>
        ))}
      </div>
      <div className="score-footnote">
        <span>
          {result.scores.assessed_weight}% of scoring weight assessed · missing
          dimensions excluded.
        </span>
        <span>{result.scores.disclaimer}</span>
      </div>
      <div className="results-controls">
        <div className="tone-switch" role="group" aria-label="Roast style">
          <span>
            <Flame size={16} /> The delivery
          </span>
          {ROAST_MODES.map((mode) => (
            <button
              type="button"
              key={mode}
              aria-pressed={tone === mode}
              className={tone === mode ? "active" : ""}
              onClick={() => {
                setTone(mode);
                setAnnouncement(
                  "Roast wording changed. Scores, evidence and severity are unchanged.",
                );
              }}
            >
              {mode}
            </button>
          ))}
        </div>
        <div className="view-actions">
          <button
            type="button"
            aria-pressed={annotations}
            onClick={() => setAnnotations((v) => !v)}
          >
            {annotations ? <Eye size={15} /> : <EyeOff size={15} />}Annotations{" "}
            {annotations ? "ON" : "OFF"}
          </button>
          <button type="button" onClick={() => window.print()}>
            <Printer size={15} />
            Print view
          </button>
        </div>
      </div>
      <p className="tone-note">
        Change the heat, keep the facts. Tone only changes presentation. Print
        view includes the current PDF page.
      </p>
      <div className="workspace-tabs" role="tablist" aria-label="Results workspace">
        {(["resume", "analysis"] as const).map(view => <button key={view} id={`tab-${view}`} type="button" role="tab" aria-selected={mobileView === view} aria-controls={view === "resume" ? "resume-evidence" : "analysis-inspector"} onClick={() => setMobileView(view)} onKeyDown={event => { if (["ArrowLeft", "ArrowRight"].includes(event.key)) { event.preventDefault(); const next = view === "resume" ? "analysis" : "resume"; setMobileView(next); document.getElementById(`tab-${next}`)?.focus(); } }}>{view === "resume" ? "Resume" : "Analysis"}</button>)}
      </div>
      <div className="dashboard-columns" data-mobile-view={mobileView}>
        <div className="evidence-column" id="resume-evidence">
          <div className="column-title">
            <span>01 / THE EVIDENCE</span>
            <span>
              {result.document.page_count}{" "}
              {result.document.page_count === 1 ? "PAGE" : "PAGES"} ·{" "}
              {result.analysis.metrics.word_count} WORDS
            </span>
          </div>
          <PdfViewer
            file={file}
            result={result}
            findings={findings}
            selected={selected}
            page={page}
            onPageChange={setPage}
            onSelect={focusFinding}
            annotations={annotations}
            tone={tone}
          />
          <div className="annotation-legend">
            <span className="ink-red">● Serious</span>
            <span className="ink-orange">● Improve</span>
            <span className="ink-green">● Strength</span>
            <span className="ink-blue">● JD-specific</span>
          </div>
        </div>
        <aside id="analysis-inspector" className="analysis-column" aria-label="Resume analysis panel">
          <div className="column-title">
            <span>02 / THE VERDICT</span>
            <span>{findings.length} FINDINGS</span>
          </div>
          <div
            className="finding-filters"
            role="group"
            aria-label="Filter findings"
          >
            {FILTERS.map((value) => (
              <button
                type="button"
                key={value}
                aria-pressed={value === filter}
                onClick={() => setFilter(value)}
              >
                {value}
                {value === "All" && <small>{findings.length}</small>}
              </button>
            ))}
          </div>
          <div className="finding-scroll">
            {groups.map((group) => {
              const items = filtered.filter((f) => groupFor(f) === group);
              return items.length ? (
                <section
                  className="finding-group"
                  key={group}
                  aria-label={group}
                >
                  <h2>
                    {group}
                    <span>{items.length}</span>
                  </h2>
                  {items.map((f) => {
                    const text = wording(f, tone);
                    const Icon =
                      f.severity === "warning"
                        ? AlertTriangle
                        : f.severity === "strength"
                          ? CheckCircle2
                          : f.category === "jd_match"
                            ? Target
                            : Info;
                    return (
                      <article
                        key={f.id}
                        id={"finding-" + f.id}
                        tabIndex={-1}
                        data-testid="finding-card"
                        data-finding-id={f.id}
                        className={`dashboard-finding ink-${colorFor(f)} ${selected === f.id ? "selected" : ""}`}
                      >
                        <div className="finding-kicker">
                          <span>
                            <Icon size={14} />
                            {f.severity === "warning"
                              ? "Review carefully"
                              : f.severity === "strength"
                                ? "Strength"
                                : f.severity === "info"
                                  ? "Observation"
                                  : "Improvement"}
                          </span>
                          <VerificationBadge status={f.verification_status} />
                        </div>
                        <button
                          type="button"
                          className="finding-title"
                          onClick={() => focusSource(f)}
                        >
                          <h3>{text.title}</h3>
                          <ArrowUpRight size={17} />
                        </button>
                        <p className="roast-lead">{text.lead}</p>
                        {f.quote ? (
                          <blockquote>{f.quote}</blockquote>
                        ) : (
                          <p className="no-anchor">
                            Document-level finding · no exact resume location
                          </p>
                        )}
                        <p className="finding-explanation">
                          {text.explanation}
                        </p>
                        <details className="finding-why">
                          <summary>Why it matters</summary>
                          <p>{f.why_it_matters}</p>
                        </details>
                        <div className="truth-fix">
                          <span>
                            <ArrowUpRight size={12} /> TRUTH FIX
                          </span>
                          <p>{text.suggestion}</p>
                        </div>
                        <footer>
                          <span>
                            {Math.round(f.confidence * 100)}% finding confidence
                            {f.page_number ? ` · Page ${f.page_number}` : ""}
                          </span>
                          <button type="button" onClick={() => focusSource(f)}>
                            {f.bounding_box
                              ? "View evidence"
                              : "Review finding"}{" "}
                            <ArrowUpRight size={12} />
                          </button>
                        </footer>
                      </article>
                    );
                  })}
                </section>
              ) : null;
            })}
            {!filtered.length && (
              <div className="empty-findings">
                <Check size={22} />
                <h3>No findings in this view.</h3>
                <p>
                  That means no current findings match this filter; it does not
                  establish that the resume is perfect.
                </p>
                <button type="button" onClick={() => setFilter("All")}>
                  Show all findings
                </button>
              </div>
            )}
          </div>
        </aside>
      </div>
      {result.usage && (
        <p className="dashboard-notice" role="status">
          {result.usage.message}
        </p>
      )}
      <JDSection result={result} />
      {result.recruiter_view && (
        <RecruiterView
          report={result.recruiter_view}
          onFinding={focusFinding}
        />
      )}
      {!!result.verified_analysis.rubric.length && (
        <details className="rubric-details">
          <summary>AI rubric evidence · levels 0–4, normalized locally</summary>
          <p>
            These are interpretations of specific passages, not objective
            ratings of your entire career.
          </p>
          {result.verified_analysis.rubric.map((r) => (
            <div key={r.dimension}>
              <b>
                {r.dimension.replaceAll("_", " ")} · level {r.level}/4 · page{" "}
                {r.page_number}
              </b>
              <blockquote>{r.quote}</blockquote>
              <p>{r.rationale}</p>
            </div>
          ))}
        </details>
      )}
      <details className="rubric-details">
        <summary>Method, confidence & limitations</summary>
        <p>
          Finding confidence describes how certain a rule or model is about a
          finding; it is not the truth score. Matching text proves the quote
          exists, not that the judgment is correct. Credibility means internal
          consistency, not honesty.
        </p>
        <ul>
          {result.analysis.limitations.map((l) => (
            <li key={l}>{l}</li>
          ))}
        </ul>
      </details>
      <div className="results-signoff">
        <Flame size={20} />
        <span>ResuTruth.</span>
        <p>A little heat. A lot of evidence.</p>
      </div>
      <p className="sr-only" aria-live="polite">
        {announcement}
      </p>
    </section>
  );
}
function JDSection({ result }: { result: AnalysisResponse }) {
  const jd = result.jd_match;
  if (!jd.provided)
    return (
      <section className="jd-section no-jd">
        <Target size={25} />
        <div>
          <h2>Give your resume a target.</h2>
          <p>
            Add a job description in a new analysis to compare skills, keywords
            and experience against actual requirements.
          </p>
        </div>
      </section>
    );
  const labels = {
    present_evidenced: "Present and evidenced",
    present_weak: "Present but weakly evidenced",
    missing: "Not evidenced in resume",
    insufficient: "Not enough information",
  };
  return (
    <section className="jd-section" aria-labelledby="jd-title">
      <header>
        <div>
          <p className="eyebrow">03 / AIM WITH EVIDENCE</p>
          <h2 id="jd-title">The role. The fit. The gaps.</h2>
          <p>
            {jd.job_title || "Your pasted job description"} · text evidence
            coverage
          </p>
        </div>
        <Target size={34} />
      </header>
      <div className="jd-score-grid">
        {jd.scores.map((s) => (
          <details key={s.key}>
            <summary>
              <span>{s.label}</span>
              <strong>{s.value === null ? "—" : s.value + "%"}</strong>
            </summary>
            <p>{s.formula}</p>
            <p>{s.explanation}</p>
          </details>
        ))}
      </div>
      <div className="jd-matches">
        {jd.matches.map((m) => (
          <details key={m.skill}>
            <summary>
              <span>
                {m.skill}
                <small>{m.priority}</small>
              </span>
              <span className={`match-status status-${m.status}`}>
                {labels[m.status]}
              </span>
            </summary>
            <p>{m.explanation}</p>
            {m.quote && <blockquote>{m.quote}</blockquote>}
          </details>
        ))}
      </div>
      {!jd.matches.length && (
        <p>
          No supported technology terms were recognized. Scores stay unavailable
          instead of inventing a match percentage.
        </p>
      )}
      <details className="jd-extraction">
        <summary>What we extracted from the JD</summary>
        <dl>
          <dt>Required skills</dt>
          <dd>{jd.required_skills.join(", ") || "Not detected"}</dd>
          <dt>Preferred skills</dt>
          <dd>{jd.preferred_skills.join(", ") || "Not detected"}</dd>
          <dt>Experience expectations</dt>
          <dd>{jd.experience_expectations.join("; ") || "Not detected"}</dd>
          <dt>Responsibilities</dt>
          <dd>{jd.responsibilities.join("; ") || "Not detected"}</dd>
          <dt>Required technologies</dt>
          <dd>{jd.required_technologies?.join(", ") || "Not detected"}</dd>
          <dt>Preferred technologies</dt>
          <dd>{jd.preferred_technologies?.join(", ") || "Not detected"}</dd>
          <dt>Important phrases</dt>
          <dd>{jd.important_phrases?.join("; ") || "Not detected"}</dd>
          <dt>Keywords</dt>
          <dd>{jd.keywords.join(", ") || "Not detected"}</dd>
        </dl>
      </details>
      {!!jd.interview_questions.length && (
        <div className="interview-prep">
          <p className="eyebrow">PREPARE TO BACK IT UP</p>
          <h3>Questions worth practicing.</h3>
          <p>
            Practice prompts generated from the detected gaps and resume
            evidence; actual interviewers may ask different questions.
          </p>
          <ol>
            {jd.interview_questions.map((q) => (
              <li key={q}>{q}</li>
            ))}
          </ol>
        </div>
      )}
      <p className="jd-safety">
        Make real experience visible. Never add a skill solely because it
        appears in the JD.
      </p>
      <ul className="jd-limits">
        {jd.limitations.map((l) => (
          <li key={l}>{l}</li>
        ))}
      </ul>
    </section>
  );
}
export function DashboardSkeleton() {
  return (
    <section
      className="dashboard-skeleton"
      role="status"
      aria-label="Analyzing resume"
    >
      <div className="loading-route"><p>Reading the evidence. Checking the claims.</p><ul>{["Read resume", "Check structure", "Analyze content", "Verify evidence", "Calculate scores", "Prepare your roast"].map(stage => <li key={stage}>{stage}</li>)}</ul><small>Analysis workflow · live stage tracking is not available. This may take a moment.</small></div>
      <div className="skeleton-scores">
        {Array.from({ length: 7 }, (_, i) => (
          <i key={i} />
        ))}
      </div>
      <div className="skeleton-columns">
        <i />
        <div>
          {Array.from({ length: 3 }, (_, i) => (
            <i key={i} />
          ))}
        </div>
      </div>
      <span className="sr-only">Analysis is loading. Please wait.</span>
    </section>
  );
}
