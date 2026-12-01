import { test, expect } from "@playwright/test";
import path from "node:path";

test("default development command resolves shared pricing and hydrates controls", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", error => errors.push(error.message));
  await page.goto("/");
  await expect(page.locator(".plan")).toHaveCount(2);
  await page.goto("/sign-in");
  await page.getByRole("button", { name: "Continue with Google" }).click();
  await expect(page.locator(".auth-form .upload-error")).toContainText("Google sign-in needs your Supabase project");
  await expect(page.getByRole("button", { name: "Continue with Google" })).toBeEnabled();
  await page.getByRole("link", { name: "Continue to local analysis" }).click();
  await expect(page.getByRole("button", { name: "🔥 Analyze & Roast My Resume" })).toBeEnabled();
  expect(errors).toEqual([]);
});

test("local laptop flow selects original PDF, submits to FastAPI and renders evidence", async ({ page }) => {
  await page.goto("/analyze");
  await expect(page.locator(".usage-banner")).toContainText("Local development mode");
  await page.locator("input[type=file]").setInputFiles(path.join(process.cwd(), "tests/fixtures/synthetic-resume.pdf"));
  await page.getByRole("button", { name: "🔥 Analyze & Roast My Resume" }).click();
  await expect(page.locator("#result-title")).toBeVisible({ timeout: 30000 });
  await expect(page.locator(".analysis-status")).toContainText("Deterministic analysis ready");
  await expect(page.locator("canvas")).toBeVisible({ timeout: 30000 });
  // The synthetic resume's located date finding belongs to page 2.
  await page.getByRole("button", { name: "View evidence", exact: true }).first().click();
  await expect(page.locator(".pdf-highlight").first()).toBeVisible({ timeout: 30000 });
});

test("required auth without Supabase explains the setup and never bypasses account checks", async ({ page }) => {
  await page.route("**/api/config", route => route.fulfill({ json: { auth_required: true }, headers: { "access-control-allow-origin": "*" } }));
  await page.goto("/analyze");
  await expect(page.locator(".usage-banner")).toContainText("Google sign-in is not configured");
  await expect(page.getByRole("button", { name: "🔥 Analyze & Roast My Resume" })).toBeDisabled();
});
