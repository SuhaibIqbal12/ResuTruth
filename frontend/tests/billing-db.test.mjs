import { PGlite } from "@electric-sql/pglite";
import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { randomUUID } from "node:crypto";
const db = new PGlite();
await db.exec(`create role anon;create role authenticated;create role service_role;
create schema auth;create table auth.users(id uuid primary key);
create function auth.uid() returns uuid language sql stable as $$select nullif(current_setting('request.jwt.claim.sub',true),'')::uuid$$;
grant usage on schema auth to authenticated;grant execute on function auth.uid() to authenticated;`);
for (const name of ["001_auth_and_usage.sql", "002_razorpay_test_billing.sql"])
  await db.exec(
    fs.readFileSync(
      new URL("../../supabase/migrations/" + name, import.meta.url),
      "utf8",
    ),
  );
const plans = JSON.parse(
  fs.readFileSync(new URL("../../shared/plans.json", import.meta.url), "utf8"),
);
const amount = plans.plus.price_monthly * 100;
const rpc = async (name, args) =>
  (
    await db.query(
      `select public.${name}(${args.map((_, i) => "$" + (i + 1)).join(",")}) result`,
      args,
    )
  ).rows[0].result;
const account = (u) =>
  rpc("resutruth_account", [
    u,
    "synthetic@example.test",
    plans.free.monthly_analyses,
    plans.plus.monthly_analyses,
  ]);
async function user() {
  const id = randomUUID();
  await db.query("insert into auth.users values($1)", [id]);
  return id;
}
const begin = (u, k = randomUUID()) =>
  rpc("billing_begin", [u, k, "plan_demo", "rzp_test_demo", amount, "INR", 12]);
async function intent(u) {
  const b = await begin(u);
  assert.equal(b.action, "create");
  return await rpc("billing_bind", [
    b.intent.id,
    "sub_" + randomUUID().replaceAll("-", ""),
    "plan_demo",
    "rzp_test_demo",
  ]);
}
const version = (i) => rpc("billing_sync_begin", [i.id]);
const iso = (offset) => new Date(Date.now() + offset * 1000).toISOString();
function proof(label = "one", extra = {}) {
  return {
    payment_id: "pay_" + label,
    invoice_id: "inv_" + label,
    amount,
    currency: "INR",
    start: iso(-60),
    end: iso(86400 * 30 - 60),
    ...extra,
  };
}
async function apply(i, state = "active", proofs = [], revoked = [], v) {
  return rpc("billing_apply", [
    i.id,
    v ?? (await version(i)),
    state,
    iso(-60),
    iso(86400 * 30 - 60),
    proofs,
    revoked,
  ]);
}

test("new account only becomes Plus 0/5 after verified paid evidence; duplicate payment is idempotent", async () => {
  const u = await user(),
    i = await intent(u);
  assert.equal((await account(u)).plan, "free");
  await apply(i, "authenticated");
  assert.equal((await account(u)).limit, 2);
  const p = proof("newaccount");
  await apply(i, "active", [p]);
  let a = await account(u);
  assert.equal(a.plan, "plus");
  assert.equal(a.used, 0);
  assert.equal(a.limit, 5);
  await apply(i, "active", [p]);
  assert.equal(
    (
      await db.query(
        "select count(*)::int n from public.billing_payments where intent_id=$1",
        [i.id],
      )
    ).rows[0].n,
    1,
  );
  assert.equal((await begin(u)).action, "already_plus");
});
test("upgrade preserves Free usage; five TOTAL analyses, no 2+5 reset", async () => {
  const u = await user();
  for (let j = 0; j < 2; j++) {
    const k = randomUUID(),
      r = await rpc("resutruth_reserve", [u, k, "a".repeat(64), 2, 5]);
    await rpc("resutruth_finish", [u, k, r.lease, true, { synthetic: true }]);
  }
  const i = await intent(u);
  await apply(i, "active", [proof("usedaccount")]);
  assert.equal((await account(u)).used, 2);
  assert.equal((await account(u)).limit, 5);
});
test("failed renewal does not grant or extend paid access, and expiry restores Free automatically", async () => {
  const u = await user(),
    i = await intent(u);
  await apply(i, "pending");
  assert.equal((await account(u)).plan, "free");
  const p = proof("failure");
  await apply(i, "active", [p]);
  await apply(i, "halted");
  assert.equal(
    (
      await db.query(
        "select period_end::text e from public.subscriptions where user_id=$1",
        [u],
      )
    ).rows[0].e.slice(0, 10),
    p.end.slice(0, 10),
  );
  await db.query(
    "update public.subscriptions set period_end=now()-interval '1 second' where user_id=$1",
    [u],
  );
  assert.equal((await account(u)).plan, "free");
});
test("renewal extends entitlement; delayed older payment cannot shorten the latest paid period", async () => {
  const u = await user(),
    i = await intent(u),
    old = proof("oldrenew", { start: iso(-29 * 86400), end: iso(60) }),
    fresh = proof("newrenew");
  await apply(i, "active", [old]);
  await apply(i, "active", [fresh]);
  await apply(i, "active", [old]);
  const row = (
    await db.query(
      "select period_end::text e from public.subscriptions where user_id=$1",
      [u],
    )
  ).rows[0];
  assert.equal(row.e.slice(0, 10), fresh.end.slice(0, 10));
});
test("cancellation and terminal state survive out-of-order updates without removing already-paid time", async () => {
  const u = await user(),
    i = await intent(u);
  await apply(i, "active", [proof("cancel")]);
  const old = await version(i),
    newer = await version(i);
  await apply(i, "cancelled", [], [], newer);
  await apply(i, "pending", [], [], old);
  await apply(i, "active");
  const row = await rpc("billing_lookup", [u, i.id, null]);
  assert.equal(row.provider_status, "cancelled");
  assert.equal(row.cancel_state, "confirmed");
  assert.equal((await account(u)).plan, "plus");
});
test("completed or expired subscriptions do not create a paid entitlement", async () => {
  for (const state of ["completed", "expired"]) {
    const u = await user(),
      i = await intent(u);
    await apply(i, state);
    assert.equal((await account(u)).plan, "free");
  }
});
test("refund tombstone arriving before captured evidence prevents stale reactivation", async () => {
  const u = await user(),
    i = await intent(u),
    p = proof("refunded");
  await apply(i, "active", [], [p.payment_id]);
  await apply(i, "active", [p]);
  assert.equal((await account(u)).plan, "free");
  assert.equal(
    (
      await db.query(
        "select status from public.billing_payments where provider_payment_id=$1",
        [p.payment_id],
      )
    ).rows[0].status,
    "revoked",
  );
});
test("parallel checkout intents and bindings are idempotent; price mismatch is rejected", async () => {
  const u = await user(),
    [a, b] = await Promise.all([begin(u), begin(u)]);
  assert.deepEqual([a.action, b.action].sort(), ["create", "reuse"]);
  assert.equal(a.intent.id, b.intent.id);
  await rpc("billing_bind", [
    a.intent.id,
    "sub_bind",
    "plan_demo",
    "rzp_test_demo",
  ]);
  await rpc("billing_bind", [
    a.intent.id,
    "sub_bind",
    "plan_demo",
    "rzp_test_demo",
  ]);
  await assert.rejects(
    rpc("billing_bind", [
      a.intent.id,
      "sub_wrong",
      "plan_demo",
      "rzp_test_demo",
    ]),
    /mismatch/,
  );
  await assert.rejects(
    apply(a.intent, "active", [proof("badprice", { amount: 1 })]),
    /Price mismatch/,
  );
  assert.equal((await account(u)).plan, "free");
});
test("webhook inbox deduplicates IDs and hashes, fences workers and retries durably", async () => {
  const hash = "b".repeat(64),
    key = "evt_queue";
  await rpc("billing_enqueue", [
    key,
    hash,
    "subscription.charged",
    "sub_demo",
    "pay_demo",
    100,
  ]);
  await rpc("billing_enqueue", [
    key,
    hash,
    "subscription.charged",
    "sub_demo",
    "pay_demo",
    100,
  ]);
  await rpc("billing_enqueue", [
    "evt_samebody",
    hash,
    "subscription.charged",
    "sub_demo",
    "pay_demo",
    100,
  ]);
  assert.equal(
    (await db.query("select count(*)::int n from public.billing_events"))
      .rows[0].n,
    1,
  );
  await assert.rejects(
    rpc("billing_enqueue", [
      key,
      "c".repeat(64),
      "subscription.charged",
      "sub_demo",
      "pay_demo",
      100,
    ]),
    /hash mismatch/,
  );
  const first = await rpc("billing_claim", []);
  assert.ok(first.lease);
  assert.equal(await rpc("billing_claim", []), null);
  await rpc("billing_event_finish", [key, first.lease, "retry"]);
  await db.query(
    "update public.billing_events set next_attempt_at=now()-interval '1 second'",
  );
  const retry = await rpc("billing_claim", []);
  assert.notEqual(retry.lease, first.lease);
  await rpc("billing_event_finish", [key, first.lease, "done"]);
  assert.equal(
    (
      await db.query(
        "select state from public.billing_events where event_id=$1",
        [key],
      )
    ).rows[0].state,
    "processing",
  );
  await rpc("billing_event_finish", [key, retry.lease, "done"]);
});
test("expired crash leases recover and repeated failures dead-letter instead of retrying forever", async () => {
  await rpc("billing_enqueue", [
    "evt_dead",
    "d".repeat(64),
    "subscription.pending",
    "sub_demo",
    null,
    100,
  ]);
  let e = await rpc("billing_claim", []);
  await db.query(
    "update public.billing_events set locked_until=now()-interval '1 second' where event_id='evt_dead'",
  );
  e = await rpc("billing_claim", []);
  assert.equal(e.attempts, 2);
  await db.query(
    "update public.billing_events set attempts=10 where event_id='evt_dead'",
  );
  await rpc("billing_event_finish", ["evt_dead", e.lease, "retry"]);
  assert.equal(
    (
      await db.query(
        "select state from public.billing_events where event_id='evt_dead'",
      )
    ).rows[0].state,
    "dead",
  );
});
test("browser roles cannot read billing tables or call payment entitlement functions", async () => {
  await db.exec("set role authenticated");
  for (const table of [
    "billing_intents",
    "billing_payments",
    "billing_events",
    "billing_revocations",
  ])
    await assert.rejects(
      db.query("select * from public." + table),
      /permission denied/,
    );
  await assert.rejects(
    rpc("billing_begin", [
      randomUUID(),
      randomUUID(),
      "plan_demo",
      "rzp_test_demo",
      5900,
      "INR",
      12,
    ]),
    /permission denied/,
  );
  await assert.rejects(
    rpc("billing_apply", [
      randomUUID(),
      1,
      "active",
      iso(-60),
      iso(86400),
      [],
      [],
    ]),
    /permission denied/,
  );
  await assert.rejects(rpc("billing_claim", []), /permission denied/);
  await db.exec("reset role");
});

test("definitively rejected creation may be retried; an uncertain creation stays locked", async () => {
  const u = await user(),
    key = randomUUID(),
    a = await begin(u, key);
  assert.equal((await begin(u, key)).action, "reuse");
  await rpc("billing_create_failed", [a.intent.id]);
  const b = await begin(u, key);
  assert.equal(b.action, "create");
  assert.equal(b.intent.id, a.intent.id);
  assert.equal((await begin(u, key)).action, "reuse");
});

test("concurrent cancellation requests receive only one provider-operation claim", async () => {
  const u = await user(),
    i = await intent(u),
    [a, b] = await Promise.all([
      rpc("billing_cancel_begin", [u, i.id]),
      rpc("billing_cancel_begin", [u, i.id]),
    ]);
  assert.deepEqual([a.action, b.action].sort(), ["cancel", "existing"]);
  await rpc("billing_cancel_state", [u, i.id, "scheduled"]);
  assert.equal(
    (await rpc("billing_cancel_begin", [u, i.id])).action,
    "existing",
  );
});
