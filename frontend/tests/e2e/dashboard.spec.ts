import { test, expect } from "@playwright/test";
import path from "node:path";
import fs from "node:fs";
const fixture = JSON.parse(
  fs.readFileSync(
    path.join(process.cwd(), "tests/fixtures/analysis.json"),
    "utf8",
  ),
);
const pdf = path.join(process.cwd(), "tests/fixtures/synthetic-resume.pdf");
async function analyze(page: import("@playwright/test").Page) {
  await page.route("**/api/resumes/analyze", (route) =>
    route.fulfill({
      json: fixture,
      headers: { "access-control-allow-origin": "*" },
    }),
  );
  await page.goto("/analyze");
  await page.locator("input[type=file]").setInputFiles(pdf);
  await page
    .getByLabel("Job Description", { exact: false })
    .fill("Required Python, AWS, SQL");
  await page
    .getByRole("button", { name: "🔥 Analyze & Roast My Resume" })
    .click();
  await expect(page.locator("#result-title")).toBeVisible();
  await expect(page.locator(".pdf-rendering")).toHaveCount(0, {
    timeout: 30000,
  });
  await expect(page.locator(".pdf-highlight").first()).toBeVisible({
    timeout: 30000,
  });
}
test("original PDF, scores, tone invariance, filters, page focus and annotations", async ({
  page,
}) => {
  const errors: string[] = [];
  let requests = 0;
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("request", (r) => {
    if (r.method() === "POST" && r.url().includes("/api/resumes/analyze"))
      requests++;
  });
  await analyze(page);
  const before = await page.locator(".score-strip").innerText();
  const quotes = await page
    .locator(".dashboard-finding blockquote")
    .allTextContents();
  const initialLead = await page.locator(".roast-lead").first().innerText();
  await page.getByRole("button", { name: "Brutal", exact: true }).click();
  await expect(page.locator(".roast-lead").first()).not.toHaveText(initialLead);
  await page.getByRole("button", { name: "Nuclear 💀", exact: true }).click();
  expect(requests).toBe(1);
  expect(await page.locator(".score-strip").innerText()).toBe(before);
  expect(
    await page.locator(".dashboard-finding blockquote").allTextContents(),
  ).toEqual(quotes);
  await expect(page.locator(".debug-preview")).toHaveCount(0);
  await page.getByRole("button", { name: "JD Match", exact: true }).click();
  await expect(page.locator(".finding-group")).toHaveCount(1);
  await page
    .getByRole("button", { name: /All\d*/ })
    .first()
    .click();
  const date = fixture.verified_analysis.deterministic_findings.find(
    (f: { category: string }) => f.category === "dates",
  );
  await page
    .locator('[id="finding-' + date.id + '"]')
    .getByRole("button", { name: "View evidence" })
    .click();
  await expect(page.locator(".viewer-pagination")).toContainText("Page 2 / 2");
  await expect(page.locator(".pdf-highlight.selected")).toBeVisible();
  await page.locator(".annotation-note").first().click();
  await expect(page.locator(".dashboard-finding.selected")).toHaveCount(1);
  await page
    .getByRole("button", { name: "Annotations ON", exact: true })
    .click();
  await expect(page.locator(".pdf-highlight")).toHaveCount(0);
  await page
    .getByRole("button", { name: "Annotations OFF", exact: true })
    .click();
  expect(await page.locator(".pdf-highlight").count()).toBeLessThanOrEqual(3);
  await page.getByRole("button", { name: "Zoom in", exact: true }).click();
  await expect(page.locator(".viewer-toolbar")).toContainText("120%");
  await expect(page.locator(".pdf-rendering")).toHaveCount(0);
  await page.getByRole("button", { name: "Zoom out", exact: true }).click();
  await expect(page.locator(".pdf-rendering")).toHaveCount(0);
  await page.evaluate(() => {
    (document.activeElement as HTMLElement)?.blur();
    window.scrollTo({ top: 0, behavior: "instant" });
  });
  await page.screenshot({
    path: "/tmp/resutruth-desktop.png",
    fullPage: false,
  });
  expect(errors).toEqual([]);
});
test("mobile stack and no body overflow", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await analyze(page);
  await expect(page.locator(".evidence-column")).toBeVisible();
  await page.getByRole("tab", { name: "Analysis", exact: true }).click();
  await expect(page.locator(".analysis-column")).toBeVisible();
  await expect(page.locator(".evidence-column")).toBeHidden();
  await page.getByRole("tab", { name: "Resume", exact: true }).click();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  await expect(page.locator(".pdf-rendering")).toHaveCount(0);
  await page.evaluate(() => {
    (document.activeElement as HTMLElement)?.blur();
    window.scrollTo({ top: 0, behavior: "instant" });
  });
  await page.screenshot({ path: "/tmp/resutruth-mobile.png", fullPage: false });
});
test("network error preserves file and retry succeeds", async ({ page }) => {
  await page.route("**/api/resumes/analyze", (route) => route.abort("failed"));
  await page.goto("/analyze");
  await page.locator("input[type=file]").setInputFiles(pdf);
  await page
    .getByRole("button", { name: "🔥 Analyze & Roast My Resume" })
    .click();
  await expect(page.locator(".upload-error[role=alert]")).toContainText(
    "Cannot reach the ResuTruth backend",
  );
  await expect(page.locator(".selected-file")).toContainText(
    "synthetic-resume.pdf",
  );
  await page.unroute("**/api/resumes/analyze");
  await page.route("**/api/resumes/analyze", (route) =>
    route.fulfill({
      json: fixture,
      headers: { "access-control-allow-origin": "*" },
    }),
  );
  await page
    .getByRole("button", { name: "🔥 Analyze & Roast My Resume" })
    .click();
  await expect(page.locator("#result-title")).toBeVisible();
});

test("real PDF upload to deterministic backend with JD; no live AI calls", async ({
  page,
}) => {
  // Only the isolated AI-disabled backend may receive a real test request.
  await page.route("**/api/resumes/analyze", async (route) => {
    if (route.request().url() !== "http://127.0.0.1:8001/api/resumes/analyze") {
      await route.abort();
      throw new Error(
        "Build E2E assets with NEXT_PUBLIC_API_URL=http://127.0.0.1:8001",
      );
    }
    await route.continue();
  });
  await page.goto("/analyze");
  const chooserPromise = page.waitForEvent("filechooser");
  await page.getByRole("button", { name: "Choose Resume PDF", exact: true }).click();
  const chooser = await chooserPromise;
  await chooser.setFiles(pdf);
  await expect(page.locator(".selected-file")).toContainText(
    "synthetic-resume.pdf",
  );
  await page
    .getByLabel("Job Description", { exact: false })
    .fill("Backend Engineer\nRequired: Python, AWS, SQL");
  await page
    .getByRole("button", { name: "🔥 Analyze & Roast My Resume" })
    .click();
  await expect(page.locator("#result-title")).toBeVisible();
  await expect(
    page.locator(".dashboard-notice").filter({ hasText: "not configured" }),
  ).toContainText("not configured");
  await expect(page.locator(".jd-matches")).toContainText("AWS");
  await expect(page.locator(".score-cell").nth(2)).toContainText(
    "Not enough evidence",
  );
  await expect(page.locator(".pdf-highlight").first()).toBeVisible({
    timeout: 30000,
  });
});

for (const variant of ["rotated", "cropped"]) {
  test(`original ${variant} PDF retains aligned evidence boxes`, async ({
    page,
  }) => {
    const data = JSON.parse(
      fs.readFileSync(
        path.join(process.cwd(), `tests/fixtures/${variant}.json`),
        "utf8",
      ),
    );
    await page.route("**/api/resumes/analyze", (route) =>
      route.fulfill({
        json: data,
        headers: { "access-control-allow-origin": "*" },
      }),
    );
    await page.goto("/analyze");
    await page
      .locator("input[type=file]")
      .setInputFiles(path.join(process.cwd(), `tests/fixtures/${variant}.pdf`));
    await page
      .getByRole("button", { name: "🔥 Analyze & Roast My Resume" })
      .click();
    await expect(page.locator(".pdf-highlight").first()).toBeVisible({
      timeout: 30000,
    });
    const dimensions = await page.locator("canvas").evaluate((c) => ({
      w: (c as HTMLCanvasElement).width,
      h: (c as HTMLCanvasElement).height,
    }));
    if (variant === "rotated")
      expect(dimensions.w).toBeGreaterThan(dimensions.h);
    else expect(dimensions.h).toBeGreaterThan(dimensions.w);
    const mark = await page.locator(".pdf-highlight").first().boundingBox();
    const canvas = await page.locator("canvas").boundingBox();
    expect(mark!.x).toBeGreaterThanOrEqual(canvas!.x - 2);
    expect(mark!.y).toBeGreaterThanOrEqual(canvas!.y - 2);
    expect(mark!.x + mark!.width).toBeLessThanOrEqual(
      canvas!.x + canvas!.width + 2,
    );
    expect(mark!.y + mark!.height).toBeLessThanOrEqual(
      canvas!.y + canvas!.height + 2,
    );
  });
}

test("an older backend response produces a helpful update error", async ({
  page,
}) => {
  const old = { ...fixture };
  delete old.scores;
  delete old.jd_match;
  await page.route("**/api/resumes/analyze", (route) =>
    route.fulfill({
      json: old,
      headers: { "access-control-allow-origin": "*" },
    }),
  );
  await page.goto("/analyze");
  await page.locator("input[type=file]").setInputFiles(pdf);
  await page
    .getByRole("button", { name: "🔥 Analyze & Roast My Resume" })
    .click();
  await expect(page.locator(".upload-error")).toContainText(
    "older results format",
  );
  await expect(page.locator(".selected-file")).toContainText(
    "synthetic-resume.pdf",
  );
});

test("upload area, native chooser, change, remove, and choosing the same PDF again", async ({
  page,
}) => {
  await page.goto("/analyze");
  await expect(page.getByRole("button", { name: "Choose Resume PDF", exact: true })).toBeVisible();
  for (const selector of [
    ".drop-zone",
    ".selected-file button:text('Change')",
  ]) {
    const chooserPromise = page.waitForEvent("filechooser");
    await page.locator(selector).click();
    await (await chooserPromise).setFiles(pdf);
    await expect(page.locator(".selected-file")).toContainText(
      "synthetic-resume.pdf",
    );
  }
  await page.getByRole("button", { name: "Remove selected file" }).click();
  await expect(page.locator(".selected-file")).toHaveCount(0);
  const chooserPromise = page.waitForEvent("filechooser");
  await page.getByRole("button", { name: "Choose Resume PDF", exact: true }).click();
  await (await chooserPromise).setFiles(pdf);
  await expect(page.locator(".selected-file")).toContainText(
    "synthetic-resume.pdf",
  );
  await expect(page.locator("input[type=file]")).toHaveValue(
    /synthetic-resume\.pdf$/,
  );
});

test("drag and drop accepts an actual PDF and rejects multiple files", async ({
  page,
}) => {
  await page.goto("/analyze");
  const bytes = Array.from(fs.readFileSync(pdf));
  async function drop(count: number) {
    await page.locator(".drop-zone").evaluate(
      (element, args) => {
        const transfer = new DataTransfer();
        for (let i = 0; i < args.count; i++)
          transfer.items.add(
            new File([new Uint8Array(args.bytes)], `resume-${i}.pdf`, {
              type: "application/pdf",
            }),
          );
        element.dispatchEvent(
          new DragEvent("drop", {
            bubbles: true,
            cancelable: true,
            dataTransfer: transfer,
          }),
        );
      },
      { bytes, count },
    );
  }
  await drop(2);
  await expect(page.locator(".upload-error")).toContainText(
    "one PDF at a time",
  );
  await drop(1);
  await expect(page.locator(".selected-file")).toContainText("resume-0.pdf");
  await expect(page.locator(".upload-error")).toHaveCount(0);
});

test("wrong file type, empty PDF, and over-limit PDF show validation errors", async ({
  page,
}) => {
  await page.goto("/analyze");
  for (const item of [
    {
      name: "resume.docx",
      mimeType: "application/octet-stream",
      buffer: Buffer.from("doc"),
      error: "Only PDF",
    },
    {
      name: "empty.pdf",
      mimeType: "application/pdf",
      buffer: Buffer.alloc(0),
      error: "empty",
    },
    {
      name: "large.pdf",
      mimeType: "application/pdf",
      buffer: Buffer.alloc(10 * 1024 * 1024 + 1),
      error: "10 MB",
    },
  ]) {
    await page.locator("input[type=file]").setInputFiles(item);
    await expect(page.locator(".upload-error")).toContainText(item.error);
    await expect(page.locator(".selected-file")).toHaveCount(0);
  }
});

test("corrupted PDF error comes from the real backend and preserves the selected file", async ({
  page,
}) => {
  await page.route("**/api/resumes/analyze", async (route) => {
    expect(route.request().url()).toBe(
      "http://127.0.0.1:8001/api/resumes/analyze",
    );
    await route.continue();
  });
  await page.goto("/analyze");
  await page
    .locator("input[type=file]")
    .setInputFiles({
      name: "broken.pdf",
      mimeType: "application/pdf",
      buffer: Buffer.from("%PDF-1.7 broken"),
    });
  await page
    .getByRole("button", { name: "🔥 Analyze & Roast My Resume" })
    .click();
  await expect(page.locator(".upload-error")).toContainText(
    /corrupt|damaged|read/i,
  );
  await expect(page.locator(".selected-file")).toContainText("broken.pdf");
});
