"use client";
import type { RecruiterView as View, RecruiterPoint } from "@/lib/analysis";
function Point({
  point,
  onFinding,
}: {
  point: RecruiterPoint;
  onFinding: (id: string) => void;
}) {
  return (
    <div className="recruiter-point">
      <p>{point.text}</p>
      {point.quote && (
        <blockquote>
          {point.quote}
          <small>Resume evidence · page {point.page_number}</small>
        </blockquote>
      )}
      {point.source === "user_selected_context" && (
        <small>Based on the role and experience level you selected.</small>
      )}
      {point.finding_id && (
        <button
          className="text-button"
          onClick={() => onFinding(point.finding_id!)}
        >
          Open finding →
        </button>
      )}
    </div>
  );
}
export function RecruiterView({
  report,
  onFinding,
}: {
  report: View;
  onFinding: (id: string) => void;
}) {
  const groups: [string, RecruiterPoint[]][] = [
    ["What is immediately clear?", report.immediately_clear],
    ["What is unclear?", report.unclear],
    ["What is memorable?", report.memorable],
    ["What may create doubt?", report.may_create_doubt],
    ["Strongest visible evidence", report.strongest_evidence],
    ["Top concerns", report.top_concerns],
    ["Missing evidence", report.missing_evidence],
    ["Potential interview questions", report.interview_questions],
  ];
  return (
    <section className="recruiter-section" aria-labelledby="recruiter-heading">
      <p className="eyebrow">RECRUITER VIEW / FAST REVIEW</p>
      <h2 id="recruiter-heading">{report.heading}</h2>
      <p>{report.disclaimer}</p>
      <h3>Likely candidate positioning</h3>
      <Point onFinding={onFinding} point={report.positioning} />
      <div className="recruiter-grid">
        {groups.slice(0, 4).map(([title, points]) => (
          <article key={title}>
            <h3>{title}</h3>
            {points.length ? (
              points.slice(0, 1).map((p, i) => (
                <Point onFinding={onFinding} key={i} point={p} />
              ))
            ) : (
              <p className="field-help">
                Not enough supported evidence to make a useful observation here.
              </p>
            )}
          </article>
        ))}
      </div>
      <details className="recruiter-support">
        <summary>Explore strongest evidence, concerns, projects and interview questions</summary>
        <div className="recruiter-grid">{groups.slice(4).map(([title, points]) => <article key={title}><h3>{title}</h3>{points.length ? points.map((point, index) => <Point key={index} point={point} onFinding={onFinding} />) : <p>Insufficient supported evidence for this observation.</p>}</article>)}</div>
      <div className="recruiter-grid">
        <article>
          <h3>Strongest visible project</h3>
          {report.strongest_project ? (
            <Point onFinding={onFinding} point={report.strongest_project} />
          ) : (
            <p>
              Not enough project evidence was detected. This does not establish
              that you have no projects.
            </p>
          )}
        </article>
        <article>
          <h3>Resume differentiation</h3>
          {report.differentiation ? (
            <Point onFinding={onFinding} point={report.differentiation} />
          ) : (
            <p>Insufficient evidence to identify a distinguishing example.</p>
          )}
        </article>
      </div>
      </details>
    </section>
  );
}
