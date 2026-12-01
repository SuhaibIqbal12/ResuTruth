import { test } from "node:test";
import assert from "node:assert/strict";
import {
  rotatedBox,
  wording,
  visualFindings,
  matchesFilter,
  groupFor,
  calloutPositions,
} from "../src/lib/results";
import type { Finding } from "../src/lib/analysis";
const base: Finding = {
  id: "a",
  section: "projects",
  category: "project_quality",
  title: "Explain the design trade-off",
  severity: "improvement",
  finding_type: "AI_INTERPRETATION",
  verification_status: "INTERPRETATION",
  confidence: 0.87,
  quote: "Built Python APIs.",
  page_number: 1,
  bounding_box: {
    x0: 10,
    y0: 20,
    x1: 50,
    y1: 40,
    page_width: 100,
    page_height: 200,
  },
  explanation: "This passage describes delivery without the design rationale.",
  why_it_matters: "Context makes the contribution easier to assess.",
  suggestion: "Explain a real trade-off.",
  requires_user_verification: false,
  evidence_matched: true,
  evidence_match_score: 1,
  evidence_match_method: "exact_block",
  evidence_block_ids: ["p1-b1"],
};
test("tone changes presentation without touching any canonical fact", () => {
  const original = structuredClone(base);
  const outputs = ["Constructive", "Brutal", "Nuclear 💀"].map((t) =>
    wording(Object.freeze(base), t as Parameters<typeof wording>[1]),
  );
  assert.equal(new Set(outputs.map((o) => o.lead)).size, 3);
  for (const output of outputs) {
    assert.equal(output.explanation, base.explanation);
    assert.equal(output.suggestion, base.suggestion);
    assert.equal(output.title, base.title);
  }
  assert.deepEqual(base, original);
});
test("all four page rotations map unrotated top-left coordinates", () => {
  assert.deepEqual(rotatedBox(base.bounding_box!, 0), {
    x: 0.1,
    y: 0.1,
    w: 0.4,
    h: 0.1,
  });
  assert.deepEqual(rotatedBox(base.bounding_box!, 90), {
    x: 0.8,
    y: 0.1,
    w: 0.1,
    h: 0.4,
  });
  assert.deepEqual(rotatedBox(base.bounding_box!, 180), {
    x: 0.5,
    y: 0.8,
    w: 0.4,
    h: 0.1,
  });
  assert.deepEqual(rotatedBox(base.bounding_box!, 270), {
    x: 0.1,
    y: 0.5,
    w: 0.1,
    h: 0.4,
  });
});
test("only highest priority marks are shown, selected lower priority replaces one", () => {
  const items = Array.from({ length: 8 }, (_, i) => ({
    ...base,
    id: String(i),
    severity: i === 0 ? ("warning" as const) : ("info" as const),
    bounding_box: { ...base.bounding_box!, y0: i * 12, y1: i * 12 + 8 },
  }));
  assert.equal(visualFindings(items, 1, null).length, 3);
  assert.equal(visualFindings(items, 1, null)[0].id, "0");
  assert.ok(visualFindings(items, 1, "7").some((f) => f.id === "7"));
  assert.equal(visualFindings(items, 2, null).length, 0);
});
test("duplicate boxes are consolidated but any selected finding can be shown", () => {
  const items = [base, { ...base, id: "b" }];
  assert.equal(visualFindings(items, 1, null).length, 1);
  assert.deepEqual(
    visualFindings(items, 1, "b").map((f) => f.id),
    ["b"],
  );
});
test("document-level findings get no invented annotation", () =>
  assert.equal(
    visualFindings([{ ...base, bounding_box: null }], 1, null).length,
    0,
  ));
test("JD feedback is job-specific even when a strength; filters cover sections", () => {
  assert.equal(
    groupFor({ ...base, category: "jd_match", severity: "strength" }),
    "Job-specific",
  );
  assert.ok(matchesFilter(base, "Projects"));
  assert.ok(matchesFilter(base, "Problems"));
  assert.ok(!matchesFilter(base, "Experience"));
  assert.ok(matchesFilter({ ...base, category: "format" }, "ATS"));
  assert.ok(matchesFilter({ ...base, section: "skills" }, "Skills"));
});
test("callout layout separates clustered notes and stays within page", () => {
  const ys = calloutPositions([450, 451, 452], 600);
  assert.ok(ys.every((y) => y >= 0 && y <= 520));
  assert.ok(ys[1] - ys[0] >= 80 && ys[2] - ys[1] >= 80);
});
