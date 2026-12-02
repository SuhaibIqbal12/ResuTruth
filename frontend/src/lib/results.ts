import type { Finding, AnalysisOptions, ResumeTextBlock } from "./analysis";
export type Tone = AnalysisOptions["roast_mode"];
export const FILTERS = [
  "All",
  "Problems",
  "Strengths",
  "ATS",
  "Projects",
  "Experience",
  "Skills",
  "JD Match",
] as const;
export type Filter = (typeof FILTERS)[number];
export function groupFor(
  f: Finding,
): "Critical" | "Improve" | "Strengths" | "Job-specific" {
  if (f.category === "jd_match" || f.category === "role_alignment")
    return "Job-specific";
  if (f.severity === "warning") return "Critical";
  if (f.severity === "strength") return "Strengths";
  return "Improve";
}
export function matchesFilter(f: Finding, filter: Filter) {
  switch (filter) {
    case "All":
      return true;
    case "Problems":
      return f.severity === "warning" || f.severity === "improvement";
    case "Strengths":
      return f.severity === "strength";
    case "ATS":
      return ["format", "contact", "dates"].includes(f.category);
    case "Projects":
      return f.section === "projects" || f.category === "project_quality";
    case "Experience":
      return (
        f.section === "experience" || f.category === "experience_descriptions"
      );
    case "Skills":
      return f.section === "skills" || f.category === "skill_evidence";
    case "JD Match":
      return groupFor(f) === "Job-specific";
  }
}
export function colorFor(f: Finding) {
  return groupFor(f) === "Job-specific"
    ? "blue"
    : f.severity === "warning"
      ? "red"
      : f.severity === "strength"
        ? "green"
        : "orange";
}
// Pure presentation. No mutation, calls, scores, severity or evidence changes.
export function wording(f: Finding, tone: Tone) {
  const positive = f.severity === "strength";
  const jabs: Record<string, [string, string]> = {
    repetition: ["This bullet is an encore nobody requested.", "Copy. Paste. Déjà résumé."],
    project_quality: ["Tools got top billing. What did you design?", "Your stack has a starring role. Your decisions are an extra."],
    technical_depth: ["Open the hood. Which choice was yours?", "A shopping list of parts never built an engine."],
    quantification: ["How big was the win?", "Big impact, apparently. The measuring tape is still in its wrapper."],
    impact: ["And then what changed?", "The bullet ends exactly where the interesting part should start."],
    skill_evidence: ["Put this skill to work on the page.", "This keyword showed up dressed for a job it never interviewed for."],
    experience_descriptions: ["Which part did you own?", "Somewhere inside this team photo is your contribution. Circle it."],
    clarity: ["Say it in one clean sentence.", "This sentence has a smoke machine where its point should be."],
    format: ["Give the reader a way through.", "The layout just assigned the reader homework."],
    dates: ["Untangle the timeline.", "The reader came for a résumé and got a calendar puzzle."],
    jd_match: ["Connect this to the role.", "The job description called. It wants a concrete example."],
  };
  const punch = jabs[f.category]?.[tone === "Brutal" ? 0 : 1];
  const lead = tone === "Constructive" ? positive ? "Keep this detail." : "Try this edit."
    : positive ? tone === "Brutal" ? "This line earns the ink." : "Finally, a line that can defend itself."
    : f.severity === "info" ? f.title
    : punch ?? (tone === "Brutal" ? "Make this line earn its space." : "Red pen out. What can this line actually prove?");
  const callout = tone === "Constructive" || f.severity === "info" ? f.title : lead;
  return { title: f.title, lead, explanation: f.explanation, suggestion: f.suggestion, callout };
}
export function visualFindings(
  findings: Finding[],
  page: number,
  selected: string | null,
  capacity = 3,
) {
  const limit = Math.max(1,Math.min(12,capacity));
  const anchored = findings.filter(
    (f) => f.page_number === page && !!f.bounding_box && !!f.quote,
  );
  const weight = (f: Finding) =>
    f.severity === "warning"
      ? 4
      : f.severity === "improvement"
        ? 3
        : f.severity === "strength"
          ? 2
          : 1;
  const sorted = [...anchored].sort(
    (a, b) =>
      weight(b) - weight(a) ||
      b.confidence - a.confidence ||
      a.id.localeCompare(b.id),
  );
  const picked: Finding[] = [];
  for (const f of sorted) {
    // Avoid multiple visual marks on the same source block.
    if (
      !picked.some(
        (p) =>
          JSON.stringify(p.bounding_box) === JSON.stringify(f.bounding_box),
      )
    )
      picked.push(f);
    if (picked.length === limit) break;
  }
  const active = anchored.find((f) => f.id === selected);
  if (active && !picked.some((f) => f.id === selected)) {
    const duplicate = picked.findIndex(
      (f) =>
        JSON.stringify(f.bounding_box) === JSON.stringify(active.bounding_box),
    );
    if (duplicate >= 0) picked.splice(duplicate, 1);
    if (picked.length === limit) picked.pop();
    picked.push(active);
  }
  return picked;
}
export function rotatedBox(
  box: Omit<ResumeTextBlock, "id" | "text" | "page_number">,
  rotation: number,
) {
  const { x0, y0, x1, y1, page_width: w, page_height: h } = box;
  const angle = ((rotation % 360) + 360) % 360;
  const corners = [
    [x0, y0],
    [x1, y0],
    [x0, y1],
    [x1, y1],
  ].map(([x, y]) =>
    angle === 90
      ? [h - y, x]
      : angle === 180
        ? [w - x, h - y]
        : angle === 270
          ? [y, w - x]
          : [x, y],
  );
  const width = angle === 90 || angle === 270 ? h : w;
  const height = angle === 90 || angle === 270 ? w : h;
  const xs = corners.map((p) => p[0]),
    ys = corners.map((p) => p[1]);
  return {
    x: Math.max(0, Math.min(...xs) / width),
    y: Math.max(0, Math.min(...ys) / height),
    w: Math.min(1, (Math.max(...xs) - Math.min(...xs)) / width),
    h: Math.min(1, (Math.max(...ys) - Math.min(...ys)) / height),
  };
}
export function calloutPositions(ys: number[], height: number) {
  const gap = 80;
  const placed = ys.map((y) =>
    Math.min(Math.max(8, y), Math.max(8, height - gap)),
  );
  for (let i = 1; i < placed.length; i++)
    placed[i] = Math.max(placed[i], placed[i - 1] + gap);
  if (placed.length && placed[placed.length - 1] > height - gap) {
    placed[placed.length - 1] = Math.max(8, height - gap);
    for (let i = placed.length - 2; i >= 0; i--)
      placed[i] = Math.min(placed[i], placed[i + 1] - gap);
  }
  return placed.map((y) => Math.max(8, y));
}


// Bound raster allocation independently of untrusted PDF geometry and device DPR.
export function boundedCanvasDpr(width: number, height: number, deviceDpr: number) {
  if (!Number.isFinite(width) || !Number.isFinite(height) || width <= 0 || height <= 0 || Math.max(width, height) > 16000)
    throw new Error("Unsupported PDF preview dimensions");
  return Math.min(Math.max(Number.isFinite(deviceDpr) ? deviceDpr : 1, 0.1), 2, Math.sqrt(7_900_000 / (width * height)), 8192 / Math.max(width, height));
}
