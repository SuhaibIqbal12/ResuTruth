import { PGlite } from "@electric-sql/pglite";
import fs from "node:fs";
import { randomUUID } from "node:crypto";
import { test } from "node:test";
import assert from "node:assert/strict";
const db = new PGlite();
await db.exec(`create role anon; create role authenticated; create role service_role;
create schema auth; create table auth.users(id uuid primary key);
create function auth.uid() returns uuid language sql stable as $$ select nullif(current_setting('request.jwt.claim.sub',true),'')::uuid $$;
grant usage on schema auth to authenticated; grant execute on function auth.uid() to authenticated;`);
for (const name of ["001_auth_and_usage.sql", "002_razorpay_test_billing.sql"])
  await db.exec(fs.readFileSync(new URL(`../../supabase/migrations/${name}`, import.meta.url), "utf8"));
const rpc = async (name, args) => (await db.query(`select public.${name}(${args.map((_, i) => "$" + (i+1)).join(",")}) result`, args)).rows[0].result;
const user = async () => { const id = randomUUID(); await db.query("insert into auth.users values($1)", [id]); return id; };
const reserve = (u, key=randomUUID()) => rpc("resutruth_reserve", [u,key,"a".repeat(64),2,5]);
const account = u => rpc("resutruth_account", [u,null,2,5]);
const summary = { version: 1, target_role: "Backend Engineer", experience_level: "Student / Fresher", scores: [{key:"overall",value:82}], assessed_weight: 60, provisional:true, finding_summaries:[{category:"clarity",severity:"improvement",verification_status:"INTERPRETATION",finding_type:"AI_INTERPRETATION",count:2,confidence:0.8,requires_user_verification:false}], ai_status:"complete",jd_provided:false };
const finish = (u,key,lease,ok=true,s=summary) => rpc("resutruth_finish_with_history", [u,key,lease,ok,ok?{minimized:true}:null,s]);
const list = (u,limit=20,before=null) => rpc("resutruth_history_list",[u,limit,before]);
const get = (u,key) => rpc("resutruth_history_get",[u,key]);
const del = (u,key) => rpc("resutruth_history_delete",[u,key]);
const complete = async u => { const k=randomUUID(),r=await reserve(u,k); assert.equal(r.state,"reserved"); assert.equal((await finish(u,k,r.lease)).state,"complete"); return k; };
// Check upgrade removes raw legacy caches without undoing quota.
const legacyUser=await user(), legacyKey=randomUUID(), legacy=await reserve(legacyUser,legacyKey);
await rpc("resutruth_finish",[legacyUser,legacyKey,legacy.lease,true,{full_text:"private legacy source"}]);
await db.exec(fs.readFileSync(new URL("../../supabase/migrations/003_privacy_and_history.sql",import.meta.url),"utf8"));

await db.exec(fs.readFileSync(new URL("../../supabase/migrations/004_release_guards.sql",import.meta.url),"utf8"));

test("migration purges legacy raw-text retry data without resetting completed usage", async()=>{
 assert.equal((await db.query("select count(*)::int n from public.analysis_retry_cache")).rows[0].n,0);
 assert.equal((await account(legacyUser)).used,1);
});
test("successful usage and minimal history commit atomically; duplicate finish is harmless",async()=>{
 const u=await user(),k=await complete(u),h=await get(u,k);
 assert.equal(h.analysis_id,k); assert.equal(h.counted,true); assert.equal(h.plan,"free"); assert.deepEqual(h.summary,summary); assert.ok(!("user_id" in h));
 await finish(u,k,randomUUID()); assert.equal((await list(u)).length,1); assert.equal((await account(u)).used,1);
 assert.equal((await reserve(u,k)).state,"replay");
});
test("invalid history payload rolls back usage completion and cache",async()=>{
 const u=await user(),k=randomUUID(),r=await reserve(u,k);
 await assert.rejects(finish(u,k,r.lease,true,{...summary,resume_text:"not allowed"}),/Invalid history summary/);
 assert.equal((await account(u)).used,0); assert.equal((await account(u)).in_progress,1); assert.equal(await get(u,k),null);
 await finish(u,k,r.lease);
 assert.equal((await account(u)).used,1);
});
test("deterministic-only results can be saved without consuming quota; failures/cancellation do not save",async()=>{
 const u=await user(),k=randomUUID(),r=await reserve(u,k);
 await finish(u,k,r.lease,false,{...summary,ai_status:"unavailable"});
 assert.equal((await get(u,k)).counted,false); assert.equal((await account(u)).used,0);
 const k2=randomUUID(),r2=await reserve(u,k2); await finish(u,k2,r2.lease,false,null);
 assert.equal(await get(u,k2),null);
});
test("deletion removes history/cache while retaining quota and duplicate protection",async()=>{
 const u=await user(),k=await complete(u);
 await del(u,k); await del(u,k);
 assert.equal(await get(u,k),null); assert.deepEqual(await list(u),[]); assert.equal((await account(u)).used,1);
 assert.equal((await reserve(u,k)).state,"expired");
 await finish(u,k,randomUUID()); assert.equal(await get(u,k),null);
 const cache=await db.query("select c.* from public.analysis_retry_cache c join public.analysis_usage u on u.id=c.usage_id where u.user_id=$1",[u]);
 assert.equal(cache.rows.length,0);
});
test("delete tombstone wins over later valid retry of previously uncounted analysis",async()=>{
 const u=await user(),k=randomUUID(),r=await reserve(u,k);
 await finish(u,k,r.lease,false); await del(u,k);
 const again=await reserve(u,k); await finish(u,k,again.lease);
 assert.equal(await get(u,k),null); assert.equal((await account(u)).used,1); assert.equal((await reserve(u,k)).state,"expired");
});
test("User A cannot get, list via foreign cursor, or delete User B history through scoped RPCs",async()=>{
 const a=await user(),b=await user(),ka=await complete(a),kb=await complete(b);
 assert.equal(await get(a,kb),null); assert.deepEqual(await list(a,20,kb),[]);
 await del(a,kb); assert.ok(await get(b,kb)); assert.ok(await get(a,ka));
 assert.ok((await list(a)).every(h=>h.analysis_id===ka));
});
test("keyset pages are stable without inventing Free or Plus history limits",async()=>{
 const u=await user(); await db.query("insert into public.subscriptions(user_id,plan,status,period_start,period_end) values($1,'plus','active',now()-interval '1 day',now()+interval '20 days')",[u]);
 for(let i=0;i<5;i++) await complete(u);
 const first=await list(u,2),second=await list(u,2,first[1].analysis_id),third=await list(u,2,second[1].analysis_id);
 assert.deepEqual([first.length,second.length,third.length],[2,2,1]);
 assert.equal(new Set([...first,...second,...third].map(h=>h.analysis_id)).size,5); assert.equal(first[0].plan,"plus");
});
test("RLS isolates history reads and browser roles cannot insert/delete or execute service functions",async()=>{
 const a=await user(),b=await user(),ka=await complete(a); await complete(b);
 await db.query("select set_config('request.jwt.claim.sub',$1,false)",[a]); await db.exec("set role authenticated");
 assert.deepEqual((await db.query("select analysis_id from public.analysis_history")).rows,[{analysis_id:ka}]);
 await assert.rejects(db.query("delete from public.analysis_history"),/permission denied/);
 await assert.rejects(db.query("insert into public.analysis_history(user_id,analysis_id,counted,plan,summary) values($1,$2,true,'free',$3)",[a,randomUUID(),summary]),/permission denied/);
 for (const [name,args] of [["resutruth_history_get",[a,ka]],["resutruth_history_list",[a,20,null]],["resutruth_history_delete",[a,ka]],["resutruth_finish_with_history",[a,ka,randomUUID(),true,{},summary]]]) await assert.rejects(rpc(name,args),/permission denied/);
 await db.exec("reset role; set role anon"); await assert.rejects(db.query("select * from public.analysis_history"),/permission denied/); await db.exec("reset role");
});
test("deleting an auth account cascades its history without affecting another account",async()=>{
 const a=await user(),b=await user(),ka=await complete(a),kb=await complete(b);
 await db.query("delete from auth.users where id=$1",[a]);
 assert.equal(await get(a,ka),null); assert.ok(await get(b,kb));
});

test("completion crossing a UTC month boundary releases the slot without charging either month",async()=>{
 const u=await user(),k=randomUUID(),r=await reserve(u,k);
 await db.query("update public.analysis_usage set billing_period=(date_trunc('month',now() at time zone 'UTC')-interval '1 month')::date where user_id=$1",[u]);
 assert.equal((await finish(u,k,r.lease)).state,"stale");
 assert.equal((await account(u)).used,0);assert.equal(await get(u,k),null);
 const again=await reserve(u,k);assert.equal(again.state,"reserved");await finish(u,k,again.lease);assert.equal((await account(u)).used,1);
});
test("failed retries cannot bypass shared server-side attempt throttling using the same idempotency key",async()=>{
 const u=await user(),k=randomUUID();
 for(let i=0;i<10;i++){ const r=await reserve(u,k);assert.equal(r.state,"reserved");await finish(u,k,r.lease,false,null); }
 assert.equal((await reserve(u,k)).state,"rate_limit");assert.equal((await reserve(u)).state,"rate_limit");
 assert.equal((await account(u)).used,0);
 await db.query("update public.profiles set request_window_start=now()-interval '11 minutes' where id=$1",[u]);
 assert.equal((await reserve(u,k)).state,"reserved");
});

test("hosted release gate is service-only and null leases cannot complete a reservation",async()=>{
 const u=await user(),k=randomUUID();await reserve(u,k);
 assert.equal((await rpc("resutruth_finish",[u,k,null,true,{minimized:true}])).state,"stale");
 assert.equal((await account(u)).used,0);
 assert.deepEqual(await rpc("resutruth_release_check",[]),{schema_version:4});
 await db.exec("set role authenticated");await assert.rejects(rpc("resutruth_release_check",[]),/permission denied/);await db.exec("reset role");
});
