"use client";
import { useState } from "react";
import { Check, ArrowUpRight, FileText, ShieldCheck } from "lucide-react";
export const modes = ["Constructive", "Brutal", "Nuclear 💀"] as const;
type Mode = (typeof modes)[number];
const wording: Record<Mode, string> = {
  Constructive:
    "Show what changed because of your work. Add a result only if you can verify it.",
  Brutal:
    "You built APIs. Great. Now tell us what they actually accomplished—with evidence.",
  "Nuclear 💀":
    "This bullet is a job description wearing a fake achievement moustache. Show a real result.",
};
export function RoastPreview({ compact = false }: { compact?: boolean }) {
  const [mode, setMode] = useState<Mode>("Brutal");
  return (
    <div className={compact ? "roast-preview compact" : "roast-preview"}>
      <div className="preview-toolbar">
        <span>
          <FileText size={14} /> sample_resume.pdf
        </span>
        <span className="demo-label">ILLUSTRATIVE DEMO</span>
      </div>
      <div className="preview-body">
        <div className="resume-paper">
          <p className="paper-kicker">SOFTWARE ENGINEER</p>
          <h3>Alex Morgan</h3>
          <p className="paper-meta">alex@example.com · Portfolio · GitHub</p>
          <div className="paper-rule" />
          <h4>EXPERIENCE</h4>
          <p className="paper-job">
            Backend Developer <span>2024 — Present</span>
          </p>
          <p className="highlight">Built REST APIs for the application.</p>
          <p>Implemented authentication and input validation.</p>
          <h4>PROJECTS</h4>
          <p className="paper-job">Customer Support API</p>
          <p>Python · FastAPI · PostgreSQL</p>
          <p className="strength">Documented endpoints with OpenAPI.</p>
          <h4>EDUCATION</h4>
          <p>B.Tech, Computer Science</p>
          <p>Expected graduation: May 2027</p>
          <div className="annotation">
            Where’s the impact? <span>↖</span>
          </div>
          <div className="annotation green">Specific. Keep this. ✓</div>
        </div>
        <div className="finding">
          <div className="finding-heading">
            <span className="issue-number">01</span>
            <span>TRUTH ROAST</span>
            <ArrowUpRight size={17} />
          </div>
          <h3>Activity ≠ impact.</h3>
          <div className="mode-tabs" aria-label="Roast tone">
            {modes.map((m) => (
              <button
                key={m}
                aria-pressed={mode === m}
                onClick={() => setMode(m)}
              >
                {m}
              </button>
            ))}
          </div>
          <p className="roast-copy" aria-live="polite">
            {wording[mode]}
          </p>
          <div className="evidence">
            <span>
              <ShieldCheck size={14} /> RESUME EVIDENCE
            </span>
            <blockquote>“Built REST APIs for the application.”</blockquote>
            <p>Page 1 · Improvement · Interpretation</p>
          </div>
          <div className="finding-fix">
            <Check size={16} />
            <p>Describe a real outcome. Use only metrics you can verify.</p>
          </div>
        </div>
      </div>
      <div className="preview-bottom">
        <span className="green-dot" />
        Same evidence. Same finding. Different heat.
        <span className="preview-page">01 / 01</span>
      </div>
    </div>
  );
}
