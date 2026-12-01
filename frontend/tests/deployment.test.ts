import { test } from "node:test";
import assert from "node:assert/strict";
// Build-time module is deliberately Node-only and is never imported by browser code.
import { validateDeploymentEnv } from "../scripts/check-deployment-env.mjs";
const valid={VERCEL:"1",NEXT_PUBLIC_API_URL:"https://api.example.test",NEXT_PUBLIC_SUPABASE_URL:"https://project.supabase.co",NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY:"sb_publishable_synthetic",NEXT_PUBLIC_SOURCE_URL:"https://github.com/example/resutruth"};
test("cloud builds require explicit HTTPS services and a source-code offer",()=>{
 assert.doesNotThrow(()=>validateDeploymentEnv(valid));
 for(const key of ["NEXT_PUBLIC_API_URL","NEXT_PUBLIC_SUPABASE_URL","NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY","NEXT_PUBLIC_SOURCE_URL"])
  assert.throws(()=>validateDeploymentEnv({...valid,[key]:""}));
 for(const url of ["http://127.0.0.1:8001","https://user:pass@api.test","https://api.test/?secret=x","javascript:alert(1)","https://api.test/subpath"])
  assert.throws(()=>validateDeploymentEnv({...valid,NEXT_PUBLIC_API_URL:url}));
});
test("private keys are rejected before any frontend bundle can be built",()=>{
 assert.throws(()=>validateDeploymentEnv({...valid,NEXT_PUBLIC_GROQ_API_KEY:"synthetic-private"}));
 assert.throws(()=>validateDeploymentEnv({...valid,NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY:"sb_secret_synthetic"}));
 const key=`eyJheader.${Buffer.from(JSON.stringify({role:"service_role"})).toString("base64url")}.signature`;
 assert.throws(()=>validateDeploymentEnv({...valid,NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY:key}));
});
test("local production-build testing still permits explicit localhost configuration",()=>assert.doesNotThrow(()=>validateDeploymentEnv({NEXT_PUBLIC_API_URL:"http://127.0.0.1:8001"})));
