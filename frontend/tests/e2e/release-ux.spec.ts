import { test, expect, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
const fixture=JSON.parse(fs.readFileSync(path.join(process.cwd(),"tests/fixtures/analysis.json"),"utf8"));
const pdf=path.join(process.cwd(),"tests/fixtures/synthetic-resume.pdf");
const headers={"access-control-allow-origin":"*"};
async function begin(page:Page){
 await page.route("**/api/config",r=>r.fulfill({json:{auth_required:false},headers}));
 await page.goto('/analyze');await page.locator('input[type=file]').setInputFiles(pdf);
 await page.getByRole('button',{name:'🔥 Analyze & Roast My Resume'}).click();
}
test('loading, cancellation and selected file recovery are visible',async({page})=>{
 let release:()=>void=()=>{};const gate=new Promise<void>(resolve=>{release=resolve});
 await page.route('**/api/resumes/analyze',async r=>{await gate;await r.fulfill({json:fixture,headers}).catch(()=>{});});
 await begin(page);await expect(page.getByText('Processing your PDF…',{exact:true})).toBeVisible();
 await expect(page.locator('.dashboard-skeleton')).toBeVisible();
 await page.getByRole('button',{name:'Cancel',exact:true}).click();
 await expect(page.locator('.upload-error')).toContainText('Processing cancelled');
 await expect(page.locator('.selected-file')).toContainText('synthetic-resume.pdf');release();
});
test('AI unavailable keeps deterministic results and warns instead of a fake roast',async({page})=>{
 const data=structuredClone(fixture);data.ai_status={state:'unavailable',warning:'AI interpretation is temporarily unavailable. Your deterministic resume checks are still available.',input_truncated:false};data.verified_analysis.ai_findings=[];data.verified_analysis.rubric=[];
 for(const card of data.scores.cards)if(['impact','technical_depth'].includes(card.key))card.value=null;
 await page.route('**/api/resumes/analyze',r=>r.fulfill({json:data,headers}));await begin(page);
 await expect(page.locator('.results-shell')).toBeVisible();await expect(page.getByText(data.ai_status.warning,{exact:true})).toBeVisible();
 await expect(page.locator('.analysis-status')).toContainText('Deterministic analysis ready');
});
test('database failure is shown and explicit retry retains the upload',async({page})=>{
 let fail=true;
 await page.route('**/api/resumes/analyze',r=>r.fulfill(fail?{status:503,json:{error:{code:'USAGE_UNAVAILABLE',message:'Cannot verify your usage right now. Retry the same analysis; it will not be charged twice.'}},headers}:{json:fixture,headers}));
 await begin(page);await expect(page.locator('.upload-error')).toContainText('Cannot verify your usage');
 await expect(page.locator('.selected-file')).toContainText('synthetic-resume.pdf');fail=false;
 await page.getByRole('button',{name:'🔥 Analyze & Roast My Resume'}).click();await expect(page.locator('.results-shell')).toBeVisible();
});
test('finding text is escaped and production security headers are present',async({page})=>{
 const data=structuredClone(fixture);const payload='<img src=x onerror="window.__qaInjected=true">';data.verified_analysis.ai_findings[0].title=payload;
 await page.route('**/api/resumes/analyze',r=>r.fulfill({json:data,headers}));
 await begin(page);await expect(page.getByText(payload,{exact:true})).toBeVisible();
 expect(await page.evaluate(()=>!!(window as unknown as {__qaInjected?:boolean}).__qaInjected)).toBe(false);await expect(page.locator('img[src=x]')).toHaveCount(0);
 const response=await page.request.get('/privacy');expect(response.headers()['x-content-type-options']).toBe('nosniff');expect(response.headers()['x-frame-options']).toBe('DENY');
});
