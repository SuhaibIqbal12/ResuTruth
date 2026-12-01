import { PGlite } from "@electric-sql/pglite";
import fs from "node:fs";
import { randomUUID } from "node:crypto";
import { test } from "node:test";
import assert from "node:assert/strict";
const plans = JSON.parse(
  fs.readFileSync(new URL("../../shared/plans.json", import.meta.url), "utf8"),
);
const db = new PGlite();
await db.exec(`create role anon; create role authenticated; create role service_role;
create schema auth; create table auth.users(id uuid primary key);
create function auth.uid() returns uuid language sql stable as $$ select nullif(current_setting('request.jwt.claim.sub',true),'')::uuid $$;
grant usage on schema auth to authenticated; grant execute on function auth.uid() to authenticated;`);
await db.exec(
  fs.readFileSync(
    new URL(
      "../../supabase/migrations/001_auth_and_usage.sql",
      import.meta.url,
    ),
    "utf8",
  ),
);
const user = async () => {
  const u = randomUUID();
  await db.query("insert into auth.users values($1)", [u]);
  return u;
};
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
    "demo@example.test",
    plans.free.monthly_analyses,
    plans.plus.monthly_analyses,
  ]);
const reserve = (u, k = randomUUID(), hash = "a".repeat(64)) =>
  rpc("resutruth_reserve", [
    u,
    k,
    hash,
    plans.free.monthly_analyses,
    plans.plus.monthly_analyses,
  ]);
const finish = (u, k, lease, ok = true) =>
  rpc("resutruth_finish", [
    u,
    k,
    lease,
    ok,
    ok ? { message: "synthetic test result" } : null,
  ]);
async function complete(u) {
  const k = randomUUID(),
    r = await reserve(u, k);
  assert.equal(r.state, "reserved");
  assert.equal((await finish(u, k, r.lease)).state, "complete");
  return k;
}
test("new Free user, first, second, third blocked; duplicate replay and completion", async () => {
  const u = await user();
  assert.equal((await account(u)).used, 0);
  const k = await complete(u);
  assert.equal((await account(u)).used, 1);
  assert.equal((await reserve(u, k)).state, "replay");
  await finish(u, k, randomUUID());
  assert.equal((await account(u)).used, 1);
  await complete(u);
  assert.equal((await account(u)).used, 2);
  assert.equal((await reserve(u)).state, "limit");
  assert.equal((await reserve(u, k, "b".repeat(64))).state, "conflict");
});
test("Plus has five TOTAL, sixth blocked; expired subscription becomes Free", async () => {
  const u = await user();
  await db.query(
    "insert into public.subscriptions values($1,'plus','active',now()-interval '1 day',now()+interval '20 days')",
    [u],
  );
  for (let i = 0; i < 5; i++) await complete(u);
  assert.equal((await account(u)).used, 5);
  assert.equal((await account(u)).limit, 5);
  assert.equal((await reserve(u)).state, "limit");
  await db.query(
    "update public.subscriptions set period_end=now()-interval '1 second' where user_id=$1",
    [u],
  );
  assert.equal((await account(u)).plan, "free");
});
test("failed and cancelled processing releases slots; stale attempt cannot complete", async () => {
  const u = await user(),
    k = randomUUID(),
    r = await reserve(u, k);
  assert.equal((await reserve(u, k)).state, "busy");
  await finish(u, k, r.lease, false);
  assert.equal((await account(u)).used, 0);
  const again = await reserve(u, k);
  assert.equal(again.state, "reserved");
  assert.notEqual(again.lease, r.lease);
  assert.equal((await finish(u, k, r.lease)).state, "stale");
  await finish(u, k, again.lease);
  assert.equal((await account(u)).used, 1);
});
test("pending reservations prevent two clients taking the last credit", async () => {
  const u = await user();
  await complete(u);
  const [a, b] = await Promise.all([reserve(u), reserve(u)]);
  assert.deepEqual([a.state, b.state].sort(), ["busy", "reserved"]);
  assert.equal((await account(u)).used, 1);
  assert.equal((await account(u)).in_progress, 1);
});
test("expired leases recover; next calendar month needs no reset", async () => {
  const u = await user(),
    k = randomUUID();
  await reserve(u, k);
  await db.query(
    "update public.analysis_usage set lease_until=now()-interval '1 second' where user_id=$1",
    [u],
  );
  assert.equal((await reserve(u, k)).state, "reserved");
  await db.query(
    "update public.analysis_usage set status='released',lease=null,lease_until=null where user_id=$1",
    [u],
  );
  await complete(u);
  await complete(u);
  await db.query(
    "update public.analysis_usage set billing_period=(date_trunc('month',now() at time zone 'UTC')-interval '1 month')::date where user_id=$1",
    [u],
  );
  assert.equal((await account(u)).used, 0);
  assert.equal((await reserve(u)).state, "reserved");
});
test("expired retry cache is purged; an old retry never consumes a second credit", async () => {
  const u = await user(),
    k = await complete(u);
  await db.query(
    "update public.analysis_retry_cache set expires_at=now()-interval '1 second' where usage_id in(select id from public.analysis_usage where user_id=$1)",
    [u],
  );
  assert.equal((await reserve(u, k)).state, "expired");
  assert.equal((await account(u)).used, 1);
});
test("RLS isolates users; browser cannot update plans, cache or metering functions", async () => {
  const u = await user(),
    other = await user();
  await account(u);
  await account(other);
  await db.query("select set_config('request.jwt.claim.sub',$1,false)", [u]);
  await db.exec("set role authenticated");
  assert.deepEqual((await db.query("select id from public.profiles")).rows, [
    { id: u },
  ]);
  await assert.rejects(
    db.query("update public.subscriptions set plan='plus' where user_id=$1", [
      u,
    ]),
    /permission denied/,
  );
  await assert.rejects(account(u), /permission denied/);
  await assert.rejects(reserve(u), /permission denied/);
  await assert.rejects(
    db.query("select * from public.analysis_retry_cache"),
    /permission denied/,
  );
  await db.exec("reset role");
  assert.equal((await account(u)).plan, "free");
});
test("retry identity is scoped to user; no cross-user result replay", async () => {
  const u = await user(),
    other = await user(),
    k = await complete(u);
  assert.equal((await reserve(other, k)).state, "reserved");
});
