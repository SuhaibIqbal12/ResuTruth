import { ArrowUpRight, Check, ShieldCheck } from "lucide-react";

export function FeatureShowcase() {
  return <div className="feature-showcase">
    <article className="feature-editorial feature-wide">
      <p className="eyebrow">01 / TRUTH ROAST</p><h3>A sharp take.<br />With the receipts.</h3>
      <p>Feedback on the work you describe, with a clear path to a stronger bullet.</p>
      <div className="fragment-quote"><small>ILLUSTRATIVE FEEDBACK</small><blockquote>“Built REST APIs for the application.”</blockquote><p>Great. What changed because of them?</p><span>Impact · AI Interpretation</span></div>
    </article>
    <article className="feature-editorial"><p className="eyebrow">02 / TRUTH CHECK</p><h3>Show your working.</h3><p>Locate the quote. Separate the observation from the opinion.</p>
      <div className="fragment-check"><ShieldCheck size={20} /><div><b>Evidence located</b><span>Quote → original resume text</span></div><Check size={16} /></div>
      <div className="sample-badges"><span>Verified</span><span>AI Interpretation</span></div>
    </article>
    <article className="feature-editorial"><p className="eyebrow">03 / TRUTH SCORE</p><h3>A score you can inspect.</h3><p>Open every metric to see its formula and the evidence behind it.</p>
      <div className="fragment-metrics"><span>ATS <b>Structure & readability</b></span><span>Impact <b>Evidence & outcomes</b></span><span>Clarity <b>Language & detail</b></span></div>
    </article>
    <article className="feature-editorial"><p className="eyebrow">04 / JD MATCH</p><h3>Find the evidence gaps.</h3><p>Compare the role with what your resume actually shows.</p>
      <div className="fragment-skills"><span>Python <small>Evidenced</small></span><span>Docker <small>Not found in sample</small></span></div><small className="fragment-caption">Illustration · Missing text ≠ missing skill</small>
    </article>
    <article className="feature-editorial"><p className="eyebrow">05 / RECRUITER VIEW</p><h3>Make the first read count.</h3><p>A concise, evidence-grounded review of what is clear, what stands out, and what needs context.</p><div className="fragment-memo"><span>REVIEW MEMO</span><b>Positioning → Evidence → Questions</b><p>A simulation, not a hiring prediction.</p></div></article>
    <article className="feature-editorial feature-wide feature-fix"><p className="eyebrow">06 / TRUTH FIX</p><h3>Better words. Same reality.</h3><p>Improve your explanation without inventing your achievements.</p><div className="fragment-rewrite"><span>BEFORE</span><p>“Worked on backend APIs.”</p><ArrowUpRight size={18} /><span>YOUR NEXT DRAFT</span><p>Built [actual API] to support [real workflow], resulting in [verified outcome].</p></div></article>
  </div>;
}

export function EvidencePipeline() {
  return <div className="evidence-pipeline" aria-label="How feedback is checked">
    <ol>{["Resume", "Deterministic checks", "AI analysis", "Truth Check", "Grounded feedback"].map((step,i)=><li key={step}><span>0{i+1}</span><strong>{step}</strong></li>)}</ol>
    <div className="verification-guide"><p><b>Verified</b><span>Supported by deterministic checks.</span></p><p><b>AI Interpretation</b><span>Evidence exists; the judgment is subjective.</span></p><p><b>Needs Verification</b><span>Only you can confirm the wider context.</span></p></div>
  </div>;
}
