import { test, expect } from '@playwright/test';
for (const width of [375,430,768,1024,1440,1920]) test(`product screens fit ${width}px`, async ({page})=>{
 await page.emulateMedia({reducedMotion:"reduce"});
 await page.setViewportSize({width,height:1000});
 for(const route of ['/','/analyze','/sign-in','/pricing','/dashboard','/checkout','/privacy']){
  await page.goto(route);
  if(route === "/" && width === 1440) await page.screenshot({path:"/tmp/resutruth-redesign-home.png",fullPage:true});
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth),route).toBe(true);
 }
});
