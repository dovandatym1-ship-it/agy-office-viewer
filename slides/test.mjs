import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {compile,validate,bounds,textFits,layouts} from './design.mjs';
import {generate} from './build.mjs';
const example=JSON.parse(await fs.readFile(new URL('./examples/business.json',import.meta.url),'utf8'));
test('all example objects are in bounds and layout count preserved',()=>{
 const model=compile(example);assert.equal(model.slides.length,example.slides.length);
 for(const page of model.slides)for(const o of page.objects)bounds(o.x,o.y,o.w,o.h);
 assert.equal(layouts.length,12);
});
test('schema rejects unsafe or invalid input',()=>{
 for(const mutate of [d=>d.theme='unknown',d=>d.slides[0].type='invalid',d=>d.slides[0].title='a'.repeat(500),d=>d.slides[8].chart.series[0].values=[1],d=>d.slides[0].unknown=true]){
  const d=structuredClone(example);mutate(d);assert.throws(()=>validate(d));
 }
 assert.equal(textFits('word '.repeat(300),2,.3,22),false);
 assert.throws(()=>bounds(13,7,1,1));
});
test('native pptx generation and no overwrite',async()=>{
 const tmp=await fs.mkdtemp(path.join(os.tmpdir(),'agy-slides-'));
 try{
  const out=path.join(tmp,'out.pptx');await generate(example,tmp,out);
  const first=await fs.readFile(out);assert.equal(first.subarray(0,2).toString(),'PK');
  await assert.rejects(generate(example,tmp,out),/EEXIST/);assert.deepEqual(await fs.readFile(out),first);
 }finally{await fs.rm(tmp,{recursive:true,force:true})}
});
