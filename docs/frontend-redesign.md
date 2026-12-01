# ResuTruth visual redesign — 0.15.0

Presentation update to the existing application. No new packages. Existing Next.js, TypeScript, Tailwind, Lucide icons and PDF.js remain in use.

## Screens

Landing page: compact split hero, annotated illustrative resume, evidence-led feature fragments, editorial five-step process and verification pipeline. Upload: styled drop target and native chooser, compact selected-file controls, contextual form and explained roast modes. Results: compact score hierarchy, dark document workspace, evidence inspector, verification badges and mobile Resume/Analysis tabs. JD and Recruiter View use restrained comparison and evaluation-memo treatments. Pricing, sign-in, billing/test checkout, history, privacy, loading/error and empty states share the new visual system.

## Components

Created FeatureShowcase, EvidencePipeline, UsageMeter and VerificationBadge. Modified Navigation, UploadForm and ResultsDashboard presentation, landing structure, sign-in page, pricing page and root stylesheet imports. Existing shared components receive the new visual treatment without changing their API/state logic. Original PDF rendering and annotation coordinate calculations are unchanged.

## Design system

`frontend/src/app/design.css` centralizes neutral charcoal surfaces, off-white text, ember accents, severity colors, compact radii and 180ms interaction transitions. It is imported after the existing structural stylesheet; existing PDF geometry and print behavior are retained. Typography uses a modern system sans stack with Inter when installed; there is no external font request. Primary controls use 10px radii, quiet borders and visible focus outlines. Orange is reserved for important actions and brand emphasis. No image-generation assets or large animation/UI framework were added.

## Responsive and accessibility

Checked product routes at 375, 430, 768, 1024, 1440 and 1920px. Mobile results switch between Resume and Analysis rather than narrowing two columns. Selecting evidence or an annotation changes the mobile view appropriately. Controls preserve keyboard/native file chooser operation, radio semantics, accessible names and verification text alongside color. Workspace tabs support left/right arrows. Reduced-motion preferences disable animation/transitions. Loading describes the workflow without pretending to know server stages or percentages.

## Verification and limitations

Final checks: frontend lint, TypeScript, production build and 15 unit tests passed. Three development-mode browser tests also passed. The production browser suite passed 45 tests, including six viewport checks across seven routes. Early chooser-label ambiguity was fixed before the final full rerun. The browser suite covers real local PDF uploads/rendering, mock Google sign-in, quotas, history, test billing, tone invariance and recovery paths. Tests never require a live paid AI request. Supabase/Google configuration and live Groq behavior still need the user's real configuration; this UI update does not activate them.

The existing structural CSS remains alongside the new design layer to reduce risk to working PDF/results behavior; a future cleanup could consolidate them. Fonts depend on the user's OS. The illustrative landing resume is intentionally marked as a demo. Mobile results use tabs; original annotations remain limited to priority findings. No claim of a formal WCAG audit or production deployment is made.
