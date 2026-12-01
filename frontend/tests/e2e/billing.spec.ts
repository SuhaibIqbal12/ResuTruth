import { test, expect, type Page } from "@playwright/test";
const uid = "00000000-0000-4000-8000-000000000001",
  iid = "00000000-0000-4000-8000-000000000002";
const b64 = (value: unknown) =>
  Buffer.from(JSON.stringify(value)).toString("base64url");
const token = `${b64({ alg: "HS256", typ: "JWT" })}.${b64({ sub: uid, aud: "authenticated", exp: Math.floor(Date.now() / 1000) + 3600 })}.synthetic-signature`;
const script = `window.Razorpay=class{constructor(options){window.__testCheckout=options}open(){window.__testOpened=true}on(event,handler){window.__testPaymentFailed=handler}}`;
const headers = { "access-control-allow-origin": "*" };
const config = {
  enabled: true,
  mode: "test",
  price_monthly: 59,
  currency: "INR",
  monthly_analyses: 5,
  cycles: 12,
  message: "TEST MODE",
};
const intent = {
  intent_id: iid,
  subscription_id: "sub_mock",
  key_id: "rzp_test_mock",
  mode: "test",
  amount: 5900,
  currency: "INR",
  cycles: 12,
};
async function setup(page: Page, used = 0) {
  let paid = false,
    cancelled = false;
  const status = () => ({
    subscription: {
      id: iid,
      provider_subscription_id: "sub_mock",
      provider_status: paid ? "active" : "created",
      cancel_state: cancelled ? "scheduled" : "none",
      state: "ready",
      mode: "test",
      cycles: 12,
    },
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
  await page.route("**/api/config", (r) =>
    r.fulfill({ json: { auth_required: true }, headers }),
  );
  await page.route("**/api/account", (r) =>
    r.fulfill({
      json: {
        plan: paid ? "plus" : "free",
        used,
        limit: paid ? 5 : 2,
        in_progress: 0,
        period_end: "2026-12-01",
        timezone: "UTC",
      },
      headers,
    }),
  );
  await page.route("**/api/billing/config", (r) =>
    r.fulfill({ json: config, headers }),
  );
  await page.route("**/api/billing/status", (r) =>
    r.fulfill({ json: status(), headers }),
  );
  await page.route("**/api/billing/subscriptions", (r) => {
    expect(r.request().headers().authorization).toBe(`Bearer ${token}`);
    expect(r.request().postDataJSON().request_id).toMatch(/^[a-f0-9-]{36}$/);
    return r.fulfill({ json: intent, headers });
  });
  await page.route("https://checkout.razorpay.com/v1/checkout.js", (r) =>
    r.fulfill({ contentType: "application/javascript", body: script }),
  );
  return {
    status,
    setPaid: () => {
      paid = true;
    },
    setCancelled: () => {
      cancelled = true;
    },
  };
}
async function open(page: Page) {
  await page.goto("/checkout");
  await page
    .getByRole("button", { name: /Upgrade to Plus.*Test checkout/ })
    .click();
  await expect
    .poll(() =>
      page.evaluate(
        () => !!(window as unknown as { __testOpened?: boolean }).__testOpened,
      ),
    )
    .toBe(true);
}
async function success(page: Page) {
  await page.evaluate(() => {
    (
      window as unknown as { __testCheckout: { handler: (v: unknown) => void } }
    ).__testCheckout.handler({
      razorpay_payment_id: "pay_mock",
      razorpay_subscription_id: "sub_mock",
      razorpay_signature: "0".repeat(64),
    });
  });
}

for (const used of [0, 2])
  test(`verified test checkout upgrades with ${used} existing monthly analyses, without resetting usage`, async ({
    page,
  }) => {
    const state = await setup(page, used);
    let release: () => void = () => {};
    const gate = new Promise<void>((resolve) => {
      release = resolve;
    });
    await page.route("**/api/billing/verify", async (route) => {
      const body = route.request().postDataJSON();
      expect(body.intent_id).toBe(iid);
      expect(body.razorpay_subscription_id).toBe("sub_mock");
      await gate;
      state.setPaid();
      await route.fulfill({ json: state.status(), headers });
    });
    await open(page);
    await success(page);
    await expect(page.locator(".billing-account")).toHaveText(
      `FREE · ${used} / 2 analyses used`,
    );
    release();
    await expect(page.locator(".billing-account")).toHaveText(
      `PLUS · ${used} / 5 analyses used`,
    );
    await expect(page.locator(".billing-test-notice")).toContainText(
      "TEST MODE ONLY",
    );
  });
test("frontend success rejected by server never activates Plus", async ({
  page,
}) => {
  await setup(page);
  await page.route("**/api/billing/verify", (r) =>
    r.fulfill({
      status: 400,
      json: {
        error: {
          code: "INVALID_PAYMENT_SIGNATURE",
          message: "Payment signature verification failed.",
        },
      },
      headers,
    }),
  );
  await open(page);
  await success(page);
  await expect(page.locator(".upload-error")).toContainText(
    "signature verification failed",
  );
  await expect(page.locator(".billing-account")).toHaveText(
    "FREE · 0 / 2 analyses used",
  );
});
test("provider failure remains Free and retry reuses the same checkout request ID", async ({
  page,
}) => {
  await setup(page);
  const ids: string[] = [];
  await page.route("**/api/billing/subscriptions", (r) => {
    ids.push(r.request().postDataJSON().request_id);
    return r.fulfill({ json: intent, headers });
  });
  await open(page);
  await page.evaluate(() => {
    (
      window as unknown as { __testPaymentFailed: () => void }
    ).__testPaymentFailed();
  });
  await expect(page.locator(".upload-error")).toContainText(
    "test payment failed",
  );
  await page
    .getByRole("button", { name: /Upgrade to Plus.*Test checkout/ })
    .click();
  await expect.poll(() => ids.length).toBe(2);
  expect(ids[0]).toBe(ids[1]);
  await expect(page.locator(".billing-account")).toHaveText(
    "FREE · 0 / 2 analyses used",
  );
});
test("cancellation requires confirmation and preserves existing verified allowance", async ({
  page,
}) => {
  const state = await setup(page);
  state.setPaid();
  let calls = 0;
  await page.route("**/api/billing/cancel", (r) => {
    calls++;
    expect(r.request().postDataJSON().intent_id).toBe(iid);
    state.setCancelled();
    return r.fulfill({ json: state.status(), headers });
  });
  await page.goto("/checkout");
  await page
    .getByRole("button", { name: "Cancel future test renewals" })
    .click();
  expect(calls).toBe(0);
  await page.getByRole("button", { name: "Confirm test cancellation" }).click();
  await expect(page.locator(".billing-subscription")).toContainText(
    "Cancellation: scheduled",
  );
  await expect(page.locator(".billing-account")).toHaveText(
    "PLUS · 0 / 5 analyses used",
  );
  expect(calls).toBe(1);
});
test("a live key in a tampered checkout response is blocked before opening Razorpay", async ({
  page,
}) => {
  await setup(page);
  await page.route("**/api/billing/subscriptions", (r) =>
    r.fulfill({ json: { ...intent, key_id: "rzp_live_blocked" }, headers }),
  );
  await page.goto("/checkout");
  await page
    .getByRole("button", { name: /Upgrade to Plus.*Test checkout/ })
    .click();
  await expect(page.locator(".upload-error")).toContainText(
    "Unexpected billing configuration",
  );
  expect(
    await page.evaluate(
      () => !!(window as unknown as { __testOpened?: boolean }).__testOpened,
    ),
  ).toBe(false);
});
test("SDK loading failure shows an error and cannot start checkout", async ({
  page,
}) => {
  await setup(page);
  await page.route("https://checkout.razorpay.com/v1/checkout.js", (r) =>
    r.abort(),
  );
  await page.goto("/checkout");
  await expect(page.locator(".upload-error")).toContainText(
    "Razorpay Checkout could not load",
  );
  await expect(
    page.getByRole("button", { name: /Upgrade to Plus.*Test checkout/ }),
  ).toBeDisabled();
});
