import {
  ArrowRight,
  ArrowUpRight,
  Flame,
  ShieldCheck,
  Upload,
  ScanText,
  BadgeCheck,
  WandSparkles,
} from "lucide-react";
import { ButtonLink, Eyebrow } from "@/components/ui";
import { Pricing } from "@/components/pricing";
import { pricing } from "@/lib/plans";
import { RoastPreview } from "@/components/roast-preview";
import { FeatureShowcase, EvidencePipeline } from "@/components/product-fragments";
const steps = [
  [Upload, "Upload", "Start with your original PDF."],
  [ScanText, "Analyze", "Find strengths and weak spots."],
  [BadgeCheck, "Verify", "Ground feedback in evidence."],
  [Flame, "Roast", "Choose your level of heat."],
  [WandSparkles, "Improve", "Turn the truth into action."],
] as const;
export default function Home() {
  return (
    <main id="main">
      <section className="container hero">
        <div className="hero-copy">
          <Eyebrow><span className="orange-dot" /> YOUR EXPERIENCE. UNDER A BETTER LENS.</Eyebrow>
          <h1>Your resume tells a story.<br /><span>We tell you the truth.</span></h1>
          <p className="hero-description">Evidence-backed AI resume analysis that roasts what&apos;s weak, highlights what&apos;s strong, and proves why.</p>
          <div className="hero-actions"><ButtonLink href="/analyze">🔥 Roast My Resume <ArrowUpRight size={17} /></ButtonLink><ButtonLink href="#how-it-works" secondary>See How It Works <ArrowRight size={16}/></ButtonLink></div>
          <p className="hero-note"><ShieldCheck size={16}/> No fake metrics. No mystery scores.<br />Just feedback you can verify.</p>
        </div>
        <div className="hero-product"><div className="preview-caption"><span>THE ORIGINAL. THE OBSERVATION. THE EVIDENCE.</span></div><RoastPreview /></div>
      </section>
      <div className="principle-strip">
        <div className="container">
          <span>BUILT ON EVIDENCE</span>
          <p>
            We don&apos;t just roast your resume. <strong>We prove why.</strong>
          </p>
          <ShieldCheck size={25} />
        </div>
      </div>
      <section id="how-it-works" className="container section">
        <div className="section-heading">
          <div>
            <Eyebrow>01 / THE PROCESS</Eyebrow>
            <h2>
              From “looks fine”
              <br />
              to <em>actually better.</em>
            </h2>
          </div>
          <p>
            Five steps. One honest look at your resume.
            <br />
            Every insight should give you a way forward.
          </p>
        </div>
        <div className="steps">
          {steps.map(([Icon, title, desc], i) => (
            <div className="step" key={title}>
              <div className="step-top">
                <span>0{i + 1}</span>
                <Icon size={21} />
              </div>
              <h3>{title}</h3>
              <p>{desc}</p>
            </div>
          ))}
        </div>
      </section>
      <section id="features" className="container section">
        <div className="section-heading">
          <div>
            <Eyebrow>02 / THE TOOLKIT</Eyebrow>
            <h2>
              More than a roast.
              <br />
              <em>A reality check.</em>
            </h2>
          </div>
          <p>
            Six ways to see your resume clearly.
            <br />
            One rule: the evidence comes first.
          </p>
        </div>
        <FeatureShowcase />
      </section>
      <section className="accuracy">
        <div className="container accuracy-inner">
          <div>
            <Eyebrow>THE TRUTH STANDARD</Eyebrow>
            <p className="trust-intro">AI opinions aren’t enough.</p>
            <h2>
              No fake metrics.
              <br />
              No mystery scores.
              <br />
              <span>No unsupported advice.</span>
            </h2>
          </div>
          <div className="accuracy-copy">
            <ShieldCheck size={36} />
            <p>Better wording shouldn&apos;t mean a different reality.</p>
            <p className="muted">
              Our approach separates observations from interpretations, shows
              the resume evidence, and asks you to verify what cannot be
              confirmed.
            </p>
            <span className="small-label">HONESTY IS THE FEATURE.</span>
          </div>
        </div>
        <div className="container"><EvidencePipeline /></div>
      </section>
      <section id="roast-modes" className="container section">
        <div className="section-heading">
          <div>
            <Eyebrow>03 / CHOOSE YOUR HEAT</Eyebrow>
            <h2>
              Same truth.
              <br />
              <em>Different delivery.</em>
            </h2>
          </div>
          <p>
            Constructive. Brutal. Nuclear 💀.
            <br />
            Tone changes. Evidence, severity, and scores don&apos;t.
          </p>
        </div>
        <RoastPreview compact />
      </section>
      <section id="pricing" className="container section">
        <div className="section-heading">
          <div>
            <Eyebrow>04 / SIMPLE PRICING</Eyebrow>
            <h2>
              Big clarity.
              <br />
              <em>Small price.</em>
            </h2>
          </div>
          <p>
            Planned launch pricing. Both plans put
            <br />
            evidence-backed feedback first.
          </p>
        </div>
        <Pricing />
      </section>
      <section className="container section faq">
        <div>
          <Eyebrow>05 / GOOD QUESTIONS</Eyebrow>
          <h2>
            Before you
            <br />
            <em>feel the heat.</em>
          </h2>
        </div>
        <div className="faq-items">
          {[
            [
              "Is this a working resume analyzer yet?",
              "PDF upload, text extraction, and deterministic checks are available now. The landing-page resume is an illustrative sample. AI feedback is available when configured and is checked against extracted evidence. The results dashboard includes documented score estimates, original-PDF annotations, local JD matching, and tone switching that preserves the facts.",
            ],
            [
              "Does Nuclear mode change my score?",
              "No. Roast mode changes wording only. Findings, evidence, severity, confidence, verification status, and scores must stay the same.",
            ],
            [
              "Will you invent numbers to improve my resume?",
              "No. Suggestions should use your actual experience. When a metric is missing, you will be asked to supply a real, verifiable value—not a fabricated percentage.",
            ],
            [
              "Is an expected graduation date a red flag?",
              "No. Future graduation dates can be valid. Dates should only be flagged when there is evidence of a contradiction.",
            ],
            [
              "What happens to my resume?",
              "Uploaded PDFs are processed temporarily. Selected text may be sent to configured AI providers with best-effort identifier redaction. Signed-in accounts save scores and category summaries, without resume text. A minimized retry copy is available for up to 15 minutes. See Privacy & retention before analysis.",
            ],
            [
              "Do I need to pay to get useful feedback?",
              `Free includes ${pricing.free.monthly_analyses} successful full analyses per calendar month, evidence-backed findings, ATS checks, Truth Roast, Truth Score, and basic JD Match. Planned Plus includes ${pricing.plus.monthly_analyses} total monthly analyses. Payments are not enabled yet.`,
            ],
          ].map(([q, a]) => (
            <details key={q}>
              <summary>
                {q}
                <span>+</span>
              </summary>
              <p>{a}</p>
            </details>
          ))}
        </div>
      </section>
      <section className="container final-cta">
        <Eyebrow>LESS GUESSWORK. MORE TRUTH.</Eyebrow>
        <h2>
          Your next chapter
          <br />
          starts with <em>an honest edit.</em>
        </h2>
        <ButtonLink href="/analyze">
          🔥 Roast My Resume <ArrowUpRight size={18} />
        </ButtonLink>
        <p>Evidence-grounded analysis · AI available when configured</p>
      </section>
    </main>
  );
}
