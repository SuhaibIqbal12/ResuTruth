import { test } from "node:test";
import assert from "node:assert/strict";
import { pendingAnalysis, clearPending } from "../src/lib/idempotency";
const opts = {
  target_role: "Software Engineer",
  experience_level: "Student / Fresher",
  job_description: "",
  roast_mode: "Constructive",
} as const;
function storage() {
  const values = new Map<string, string>();
  return {
    getItem: (k: string) => values.get(k) || null,
    setItem: (k: string, v: string) => void values.set(k, v),
    removeItem: (k: string) => void values.delete(k),
  } as Storage;
}
test("retry ID survives a component reload but is isolated by input and account", async () => {
  const store = storage(),
    file = new File(["synthetic PDF contents"], "resume.pdf");
  const first = await pendingAnalysis(file, opts, "user-a", store);
  assert.equal(await pendingAnalysis(file, opts, "user-a", store), first);
  assert.notEqual(await pendingAnalysis(file, opts, "user-b", store), first);
  assert.notEqual(
    await pendingAnalysis(
      file,
      { ...opts, job_description: "Python required" },
      "user-a",
      store,
    ),
    first,
  );
});
test("successful completion clears the pending key for an intentional new analysis", async () => {
  const store = storage(),
    file = new File(["test"], "resume.pdf");
  const first = await pendingAnalysis(file, opts, "user", store);
  clearPending("user", store);
  assert.notEqual(await pendingAnalysis(file, opts, "user", store), first);
});
