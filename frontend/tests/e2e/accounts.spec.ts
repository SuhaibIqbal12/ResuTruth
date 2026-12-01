import { test, expect } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
const fixture = JSON.parse(
  fs.readFileSync(
    path.join(process.cwd(), "tests/fixtures/analysis.json"),
    "utf8",
  ),
);
const pdf = path.join(process.cwd(), "tests/fixtures/synthetic-resume.pdf");
const fakeUrl = "https://resutruth-test.supabase.co";
const uid = "00000000-0000-4000-8000-000000000001";
const b64 = (o: unknown) =>
  Buffer.from(JSON.stringify(o)).toString("base64url");
const token = `${b64({ alg: "HS256", typ: "JWT" })}.${b64({ sub: uid, aud: "authenticated", exp: Math.floor(Date.now() / 1000) + 3600 })}.synthetic-signature`;
async function configure(page: import("@playwright/test").Page, used = 0) {
  await page.route("**/api/config", (route) =>
    route.fulfill({
      json: { auth_required: true },
      headers: { "access-control-allow-origin": "*" },
    }),
  );
  await page.route("**/api/account", (route) => {
    expect(route.request().headers().authorization).toBe(`Bearer ${token}`);
    return route.fulfill({
      json: {
        plan: "free",
        used,
        limit: 2,
        in_progress: 0,
        period_end: "2026-12-01",
        timezone: "UTC",
      },
      headers: { "access-control-allow-origin": "*" },
    });
  });
  await page.addInitScript(
    ({ uid, token }) =>
      localStorage.setItem(
        "sb-resutruth-test-auth-token",
        JSON.stringify({
          access_token: token,
          refresh_token: "synthetic-refresh",
          expires_at: Math.floor(Date.now() / 1000) + 3600,
          expires_in: 3600,
          token_type: "bearer",
          user: {
            id: uid,
            aud: "authenticated",
            email: "demo@example.test",
            app_metadata: { provider: "google" },
            user_metadata: {},
            created_at: "2026-01-01T00:00:00Z",
          },
        }),
      ),
    { uid, token },
  );
}
test("pricing and honest checkout use two plans and no fake payment", async ({
  page,
}) => {
  await page.goto("/pricing");
  await expect(page.locator(".plan")).toHaveCount(2);
  await expect(page.locator(".plan.plus")).toContainText("₹59");
  await expect(page.locator(".plan.plus")).toContainText("5 total");
  await page.getByRole("link", { name: "Plus coming soon" }).click();
  await expect(
    page.getByRole("heading", { name: "A little more room." }),
  ).toBeVisible();
  await expect(
    page.getByText("Payments and self-service upgrades are not available.", {
      exact: false,
    }),
  ).toBeVisible();
  await expect(page.locator('input[name*="card"]')).toHaveCount(0);
});
test("sign-in is required before a metered analysis; PDF selection remains usable", async ({
  page,
}) => {
  await page.route("**/api/config", (route) =>
    route.fulfill({
      json: { auth_required: true },
      headers: { "access-control-allow-origin": "*" },
    }),
  );
  await page.goto("/analyze");
  await page.locator("input[type=file]").setInputFiles(pdf);
  await expect(page.locator(".selected-file")).toContainText(
    "synthetic-resume.pdf",
  );
  await expect(page.locator(".usage-banner")).toContainText(
    "Sign in with Google",
  );
  await expect(
    page.getByRole("button", { name: "🔥 Analyze & Roast My Resume" }),
  ).toBeDisabled();
});
test("Google OAuth starts PKCE flow through Supabase", async ({ page }) => {
  await page.route("**/api/config", (route) =>
    route.fulfill({
      json: { auth_required: true },
      headers: { "access-control-allow-origin": "*" },
    }),
  );
  await page.route(`${fakeUrl}/auth/v1/authorize**`, (route) =>
    route.fulfill({
      contentType: "text/html",
      body: "<h1>Mock identity provider</h1>",
    }),
  );
  await page.goto("/sign-in");
  await page.getByRole("button", { name: "Continue with Google" }).click();
  await expect(page).toHaveURL(/\/auth\/v1\/authorize/);
  const url = new URL(page.url());
  expect(url.searchParams.get("provider")).toBe("google");
  expect(url.searchParams.get("code_challenge")).toBeTruthy();
  expect(url.searchParams.get("redirect_to")).toBe(
    "http://127.0.0.1:3001/auth/callback",
  );
});
test("authenticated usage, idempotency header and recruiter evidence appear", async ({
  page,
}) => {
  await configure(page, 1);
  await page.route("**/api/resumes/analyze", (route) => {
    expect(route.request().headers().authorization).toBe(`Bearer ${token}`);
    expect(route.request().headers()["idempotency-key"]).toMatch(
      /^[0-9a-f-]{36}$/,
    );
    return route.fulfill({
      json: fixture,
      headers: { "access-control-allow-origin": "*" },
    });
  });
  await page.goto("/analyze");
  await expect(page.locator(".account-menu")).toContainText("FREE · 1 / 2");
  await page.locator("input[type=file]").setInputFiles(pdf);
  await page
    .getByRole("button", { name: "🔥 Analyze & Roast My Resume" })
    .click();
  await expect(
    page.getByRole("heading", { name: "Likely first-impression signals" }),
  ).toBeVisible();
  await expect(page.locator(".recruiter-section")).toContainText(
    "Student / Fresher targeting Backend Engineer",
  );
  await expect(
    page.locator(".recruiter-point blockquote").first(),
  ).toContainText(/Built|Developed|Designed/);
  await page.getByRole("heading", { name: "Likely first-impression signals" }).scrollIntoViewIfNeeded();
  await page.screenshot({ path: "/tmp/resutruth-recruiter.png" });
});
test("monthly quota blocks submit and upgrade stays coming soon", async ({
  page,
}) => {
  await configure(page, 2);
  await page.goto("/analyze");
  await expect(page.locator(".usage-banner")).toContainText(
    "You've used your 2 free analyses this month.",
  );
  await expect(
    page.getByRole("button", { name: "🔥 Analyze & Roast My Resume" }),
  ).toBeDisabled();
  await page.getByRole("link", { name: /Upgrade to Plus/ }).click();
  await expect(
    page.getByRole("heading", { name: "A little more room." }),
  ).toBeVisible();
});

test("mock Google return exchanges PKCE code and restores the authenticated account", async ({
  page,
}) => {
  await page.route("**/api/config", (route) =>
    route.fulfill({
      json: { auth_required: true },
      headers: { "access-control-allow-origin": "*" },
    }),
  );
  await page.route("**/api/account", (route) =>
    route.fulfill({
      json: {
        plan: "free",
        used: 0,
        limit: 2,
        in_progress: 0,
        period_end: "2026-12-01",
        timezone: "UTC",
      },
      headers: { "access-control-allow-origin": "*" },
    }),
  );
  await page.route(`${fakeUrl}/auth/v1/authorize**`, (route) =>
    route.fulfill({
      status: 302,
      headers: {
        location:
          "http://127.0.0.1:3001/auth/callback?code=synthetic-oauth-code",
      },
    }),
  );
  let exchanges = 0;
  await page.route(`${fakeUrl}/auth/v1/token**`, (route) => {
    expect(new URL(route.request().url()).searchParams.get("grant_type")).toBe(
      "pkce",
    );
    const body = route.request().postDataJSON();
    expect(body.auth_code).toBe("synthetic-oauth-code");
    expect(body.code_verifier).toBeTruthy();
    exchanges++;
    return route.fulfill({
      json: {
        access_token: token,
        refresh_token: "synthetic-refresh",
        expires_in: 3600,
        token_type: "bearer",
        user: {
          id: uid,
          aud: "authenticated",
          email: "demo@example.test",
          app_metadata: { provider: "google" },
          user_metadata: {},
          created_at: "2026-01-01T00:00:00Z",
        },
      },
      headers: { "access-control-allow-origin": "*" },
    });
  });
  await page.goto("/sign-in");
  await page.getByRole("button", { name: "Continue with Google" }).click();
  await expect(page).toHaveURL("http://127.0.0.1:3001/analyze");
  await expect(page.locator(".account-menu")).toContainText("FREE · 0 / 2");
  expect(exchanges).toBe(1);
});
