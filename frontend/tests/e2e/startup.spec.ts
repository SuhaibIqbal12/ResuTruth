import { test, expect } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const headers = { "access-control-allow-origin": "*" };
const pdf = path.join(process.cwd(), "tests/fixtures/synthetic-resume.pdf");
const fixture = JSON.parse(fs.readFileSync(path.join(process.cwd(), "tests/fixtures/analysis.json"), "utf8"));

test("expired Supabase session cannot block local config, PDF upload or roast", async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem("sb-resutruth-test-auth-token", JSON.stringify({
      access_token: "expired-synthetic-token", refresh_token: "synthetic-refresh",
      expires_at: 1, expires_in: 1, token_type: "bearer",
      user: { id: "00000000-0000-4000-8000-000000000001", app_metadata: { provider: "google" }, user_metadata: {} },
    }));
  });
  // Reproduce an unreachable/misconfigured auth service. Never call a real one.
  await page.route("https://resutruth-test.supabase.co/**", async (route) => {
    await new Promise(resolve => setTimeout(resolve, 20000));
    await route.abort().catch(() => {});
  });
  await page.route("**/api/config", route => {
    expect(route.request().headers().authorization).toBeUndefined();
    return route.fulfill({ json: { auth_required: false }, headers });
  });
  await page.route("**/api/resumes/analyze", route => {
    expect(route.request().headers().authorization).toBeUndefined();
    return route.fulfill({ json: fixture, headers });
  });
  await page.goto("/analyze");
  await expect(page.locator(".usage-banner")).toContainText("Local development mode");
  await page.locator("input[type=file]").setInputFiles(pdf);
  await page.getByRole("button", { name: "🔥 Analyze & Roast My Resume" }).click({ timeout: 5000 });
  await expect(page.locator(".analysis-status")).toContainText("Evidence checked");
  await expect(page.locator(".pdf-highlight").first()).toBeVisible({ timeout: 30000 });
});

test("local sign-in page offers a usable path to analysis", async ({ page }) => {
  await page.route("**/api/config", route => route.fulfill({ json: { auth_required: false }, headers }));
  await page.goto("/sign-in");
  await page.getByRole("link", { name: "Continue to local analysis" }).click();
  await expect(page).toHaveURL(/\/analyze$/);
  await expect(page.getByRole("button", { name: "🔥 Analyze & Roast My Resume" })).toBeEnabled();
});

test("unreachable backend leaves a retry action and recovers without a reload", async ({ page }) => {
  let unavailable = true;
  await page.route("**/api/config", route => unavailable
    ? route.abort("failed")
    : route.fulfill({ json: { auth_required: false }, headers }));
  await page.goto("/analyze");
  await expect(page.locator(".usage-banner")).toContainText("Cannot reach the ResuTruth backend");
  await expect(page.getByRole("button", { name: "🔥 Analyze & Roast My Resume" })).toBeDisabled();
  unavailable = false;
  await page.getByRole("button", { name: "Retry account check" }).click();
  await expect(page.getByRole("button", { name: "🔥 Analyze & Roast My Resume" })).toBeEnabled();
});

test("wrong backend configuration fails closed instead of enabling anonymous analysis", async ({ page }) => {
  await page.route("**/api/config", route => route.fulfill({ json: { unexpected: true }, headers }));
  await page.goto("/analyze");
  await expect(page.locator(".usage-banner")).toContainText("invalid configuration");
  await expect(page.getByRole("button", { name: "🔥 Analyze & Roast My Resume" })).toBeDisabled();
});

test("stalled backend configuration times out instead of spinning forever", async ({ page }) => {
  await page.route("**/api/config", async route => {
    await new Promise(resolve => setTimeout(resolve, 18000));
    await route.fulfill({ json: { auth_required: false }, headers }).catch(() => {});
  });
  await page.goto("/analyze");
  await expect(page.locator(".usage-banner")).toContainText("did not respond in time", { timeout: 20000 });
  await expect(page.getByRole("button", { name: "Retry account check" })).toBeEnabled();
});

test("an older auth-required response cannot overwrite a newer local-mode check", async ({ page }) => {
  let release: () => void = () => {};
  const held = new Promise<void>(resolve => { release = resolve; });
  let requests = 0;
  await page.route("**/api/config", async route => {
    requests++;
    if (requests === 1) {
      await held;
      await route.fulfill({ json: { auth_required: true }, headers }).catch(() => {});
    } else await route.fulfill({ json: { auth_required: false }, headers });
  });
  await page.goto("/analyze");
  // Supabase INITIAL_SESSION may legitimately trigger another public check.
  await expect.poll(() => requests).toBeGreaterThanOrEqual(1);
  await page.evaluate(() => window.dispatchEvent(new Event("focus")));
  await expect(page.locator(".usage-banner")).toContainText("Local development mode");
  const oldResponse = page.waitForResponse(async response =>
    response.url().endsWith("/api/config") && (await response.json()).auth_required === true);
  release();
  await oldResponse;
  await page.evaluate(() => new Promise<void>(resolve => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))));
  await expect(page.locator(".usage-banner")).toContainText("Local development mode");
  await expect(page.getByRole("button", { name: "🔥 Analyze & Roast My Resume" })).toBeEnabled();
});
