import { test } from "node:test";
import assert from "node:assert/strict";
import { withTimeout } from "../src/lib/timeout";

test("a stalled SDK call fails with an actionable deadline", async () => {
  await assert.rejects(withTimeout(new Promise(() => {}), 10, "Retry sign-in"), /Retry sign-in/);
});
test("SDK errors and successful values are preserved", async () => {
  assert.equal(await withTimeout(Promise.resolve(7), 1000, "timeout"), 7);
  await assert.rejects(withTimeout(Promise.reject(new Error("provider error")), 1000, "timeout"), /provider error/);
});
