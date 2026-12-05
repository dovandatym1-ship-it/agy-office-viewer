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
 assert.equal(layouts.length,13);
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

test('canvas permits containing background only, rejects overlap',()=>{
 const d=structuredClone(example);
 d.slides=[{type:'canvas',title:'Custom composition',elements:[
 {kind:'rect',x:1,y:2.2,w:5,h:3,fill:'soft',background:true},
 {kind:'text',x:1.2,y:2.4,w:4.5,h:1,text:'Editable headline',size:28,bold:true},
 {kind:'ellipse',x:7,y:2.5,w:2,h:2,fill:'accent'}]}];
 assert.ok(compile(d).slides[0].objects.some(o=>o.kind==='ellipse'));
 d.slides[0].elements.push({kind:'text',x:1.3,y:2.5,w:4,h:1,text:'Overlap',size:20});
 assert.throws(()=>compile(d),/unintended overlap/);
});
test('native image, line chart, doughnut chart and free canvas generate',async()=>{
 const tmp=await fs.mkdtemp(path.join(os.tmpdir(),'agy-assets-'));
 try{
  const png=Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aLz8AAAAASUVORK5CYII=','base64');
  await fs.writeFile(path.join(tmp,'asset.png'),png);
  const d=structuredClone(example);
  d.theme='editorial';
  d.slides=[
   {type:'image',title:'Local picture',asset:'asset.png',caption:'Sample',detail:'Image remains a picture object.'},
   {type:'chart',title:'Trend',chart:{kind:'line',labels:['Q1','Q2','Q3'],series:[{name:'A',values:[1,2,4]}],unit:'Items',insight:'The trend rises.'}},
   {type:'chart',title:'Distribution',chart:{kind:'doughnut',labels:['A','B'],series:[{name:'Mix',values:[40,60]}],unit:'Share',insight:'B has the larger share.'}},
   {type:'canvas',title:'Custom layout',elements:[{kind:'text',x:1,y:2.2,w:5,h:1,text:'Flexible composition',size:25},{kind:'ellipse',x:7,y:2.2,w:2,h:2,fill:'accent'}]}
  ];
  await generate(d,tmp,path.join(tmp,'rich.pptx'));
  d.slides[0].asset='../escape.png';
  await assert.rejects(generate(d,tmp,path.join(tmp,'bad.pptx')),/local relative path/);
 }finally{await fs.rm(tmp,{recursive:true,force:true})}
});
