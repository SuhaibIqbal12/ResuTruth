import { test, expect, type Page } from "@playwright/test";
const uid = "00000000-0000-4000-8000-000000000001";
const id = "00000000-0000-4000-8000-000000000002";
const other = "00000000-0000-4000-8000-000000000003";
const b64 = (value: unknown) => Buffer.from(JSON.stringify(value)).toString("base64url");
const token = `${b64({ alg:"HS256",typ:"JWT" })}.${b64({sub:uid,aud:"authenticated",exp:Math.floor(Date.now()/1000)+3600})}.synthetic-signature`;
const headers = { "access-control-allow-origin":"*", "access-control-allow-methods":"GET,DELETE,OPTIONS", "access-control-allow-headers":"authorization,content-type" };
const record = {
 analysis_id:id, created_at:"2026-11-01T01:00:00Z",counted:true,plan:"free",
 summary:{version:1,target_role:"Backend Engineer",experience_level:"Student / Fresher",scores:[{key:"overall",value:82},{key:"ats",value:90},{key:"impact",value:null},{key:"clarity",value:80}],assessed_weight:60,provisional:true,ai_status:"complete",jd_provided:true,
 finding_summaries:[{category:"clarity",severity:"improvement",verification_status:"INTERPRETATION",finding_type:"AI_INTERPRETATION",count:2,confidence:0.8,requires_user_verification:false}]}
};
async function setup(page:Page, empty=false) {
 let removed=empty;
 const deletions:string[]=[];
 await page.addInitScript(({token,uid})=>localStorage.setItem("sb-resutruth-test-auth-token",JSON.stringify({access_token:token,refresh_token:"synthetic-refresh",expires_at:Math.floor(Date.now()/1000)+3600,expires_in:3600,token_type:"bearer",user:{id:uid,aud:"authenticated",email:"demo@example.test",app_metadata:{provider:"google"},user_metadata:{},created_at:"2026-01-01T00:00:00Z"}})),{token,uid});
 await page.route("**/api/config",r=>r.fulfill({json:{auth_required:true},headers}));
 await page.route("**/api/account",r=>r.fulfill({json:{plan:"free",used:1,limit:2,in_progress:0,period_end:"2026-12-01",timezone:"UTC"},headers}));
 await page.route("**/auth/v1/logout**",r=>r.fulfill({status:204,headers}));
 await page.route("**/api/history**",r=>{
  expect(r.request().headers().authorization).toBe(`Bearer ${token}`);
  const path=new URL(r.request().url()).pathname;
  if(r.request().method()==="DELETE") { expect(path).toBe(`/api/history/${id}`); removed=true; deletions.push(path); return r.fulfill({status:204,headers}); }
  if(path==="/api/history")return r.fulfill({json:{analyses:removed?[]:[record],next_cursor:null},headers});
  if(path===`/api/history/${other}` || removed)return r.fulfill({status:404,json:{error:{code:"ANALYSIS_NOT_FOUND",message:"This saved analysis is unavailable or has been deleted."}},headers});
  return r.fulfill({json:record,headers});
 });
 return deletions;
}

test("history list, original scores, safe summaries, explicit deletion and unchanged usage",async({page})=>{
 const deleted=await setup(page);
 await page.goto("/dashboard");
 await expect(page.getByRole("heading",{name:"Recent Analyses."})).toBeVisible();
 await expect(page.locator(".history-truth-score")).toContainText("82");
 await page.getByRole("link",{name:/Open summary/}).click();
 await expect(page.locator(".history-score-grid")).toContainText("ATS90");
 await expect(page.locator(".history-score-grid")).toContainText("Impact—");
 await expect(page.locator(".history-finding")).toContainText("AI Interpretation");
 await expect(page.locator(".history-finding")).toContainText("80% average confidence");
 await expect(page.locator(".history-privacy")).toContainText("Original PDFs, resume text, quotes and job descriptions are not saved");
 await expect(page.locator(".history-detail canvas")).toHaveCount(0);
 await page.getByRole("button",{name:"Delete Backend Engineer analysis"}).click();
 expect(deleted.length).toBe(0);
 await expect(page.locator(".history-confirm")).toContainText("credits are not refunded");
 await page.getByRole("button",{name:"Keep summary"}).click();
 expect(deleted.length).toBe(0);
 await page.getByRole("button",{name:"Delete Backend Engineer analysis"}).click();
 await page.getByRole("button",{name:"Confirm deletion"}).click();
 await expect(page.getByRole("heading",{name:"Summary deleted."})).toBeVisible();
 expect(deleted.length).toBe(1);
 await expect(page.locator(".account-menu")).toContainText("FREE · 1 / 2 analyses used");
 await page.reload();
 await expect(page.locator(".upload-error[role=alert]")).toContainText("unavailable or has been deleted");
});

test("history requires sign-in and never fetches another user's records from URL alone",async({page})=>{
 let calls=0;
 await page.route("**/api/config",r=>r.fulfill({json:{auth_required:true},headers}));
 await page.route("**/api/history**",r=>{calls++;return r.fulfill({status:401,headers});});
 await page.goto(`/dashboard/${other}`);
 await expect(page.getByRole("heading",{name:"History belongs to your account."})).toBeVisible();
 expect(calls).toBe(0);
});

test("sign-out removes visible account history from the browser",async({page})=>{
 await setup(page);
 await page.goto("/dashboard");
 await expect(page.locator(".history-record")).toHaveCount(1);
 await page.getByRole("button",{name:"Sign out"}).click();
 await expect(page.locator(".history-record")).toHaveCount(0);
 await expect(page.getByRole("heading",{name:"History belongs to your account."})).toBeVisible();
});

test("history API errors can be retried and empty accounts are explained",async({page})=>{
 await setup(page,true);
 let fail=true;
 await page.route("**/api/history",r=>fail?r.fulfill({status:503,json:{error:{code:"HISTORY_UNAVAILABLE",message:"History is temporarily unavailable."}},headers}):r.fulfill({json:{analyses:[],next_cursor:null},headers}));
 await page.goto("/dashboard");
 await expect(page.locator(".upload-error[role=alert]")).toContainText("History is temporarily unavailable.");
 fail=false;
 await page.getByRole("button",{name:"Retry history"}).click();
 await expect(page.getByRole("heading",{name:"Your next chapter starts here."})).toBeVisible();
});

test("privacy disclosure appears before analysis and history stacks on mobile",async({page})=>{
 await setup(page);
 await page.goto("/analyze");
 await expect(page.locator(".upload-privacy")).toContainText("Your resume is processed to generate analysis. Personal information may be sent to configured AI providers as required for analysis.");
 await page.locator(".upload-privacy").getByRole("link",{name:"Privacy & retention"}).click();
 await expect(page.getByRole("heading",{name:"Saved analysis history"})).toBeVisible();
 await page.setViewportSize({width:390,height:844});
 await page.goto(`/dashboard/${id}`);
 await expect(page.locator(".history-detail")).toBeVisible();
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+1)).toBe(true);
 await page.screenshot({path:"/tmp/resutruth-history-mobile.png",fullPage:true});
 await page.setViewportSize({width:1440,height:1000});
 await page.screenshot({path:"/tmp/resutruth-history-desktop.png",fullPage:true});
});
