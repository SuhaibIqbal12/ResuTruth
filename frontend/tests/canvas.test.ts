import { test } from "node:test";
import assert from "node:assert/strict";
import { boundedCanvasDpr } from "../src/lib/results";
test("PDF canvas stays within pixel/dimension budgets without changing CSS evidence geometry",()=>{
 for(const [w,h,dpr] of [[540,764,2],[2400,3400,4],[1000,12000,2],[8000,8000,2]]){
  const ratio=boundedCanvasDpr(w,h,dpr);
  assert.ok(Math.ceil(w*ratio)*Math.ceil(h*ratio)<=8_000_000);
  assert.ok(Math.max(Math.ceil(w*ratio),Math.ceil(h*ratio))<=8192);
 }
 assert.equal(boundedCanvasDpr(540,764,2),2);
 for(const [w,h] of [[0,1],[NaN,1],[1,Infinity],[1,1000000]])assert.throws(()=>boundedCanvasDpr(w,h,2));
});
