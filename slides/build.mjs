import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {randomUUID} from 'node:crypto';
import pptxgen from 'pptxgenjs';
import {compile,W,H} from './design.mjs';

async function localImage(root,relative){
  if(path.isAbsolute(relative)||relative.split(/[\\/]/u).includes('..')||/[:\\]/u.test(relative))throw Error('Asset must be a local relative path');
  const actual=await fs.realpath(path.resolve(root,relative));
  if(!actual.startsWith(root+path.sep))throw Error('Asset escapes spec directory');
  const stat=await fs.stat(actual);if(!stat.isFile()||stat.size>8*1024*1024)throw Error('Invalid or oversized asset');
  const b=await fs.readFile(actual);
  const png=b.length>=24&&b.subarray(0,8).equals(Buffer.from([137,80,78,71,13,10,26,10]));
  const jpeg=b.length>=4&&b[0]===255&&b[1]===216;
  if(!png&&!jpeg)throw Error('Only local PNG/JPEG images are supported');
  let width=0,height=0;
  if(png&&b.subarray(12,16).toString()==='IHDR'){width=b.readUInt32BE(16);height=b.readUInt32BE(20)}
  else if(jpeg){
    let i=2;
    while(i+4<=b.length&&b[i]===255){
      while(i<b.length&&b[i]===255)i++;
      if(i>=b.length)break;
      const marker=b[i++];
      if(marker===0xd9||marker===0xda)break;
      if(marker===1||(marker>=0xd0&&marker<=0xd7))continue;
      if(i+2>b.length)break;
      const n=b.readUInt16BE(i);if(n<2||i+n>b.length)break;
      if([0xc0,0xc1,0xc2].includes(marker)&&n>=8){height=b.readUInt16BE(i+3);width=b.readUInt16BE(i+5);break}
      i+=n;
    }
  }
  if(!width||!height||width>8192||height>8192||width*height>16000000)throw Error('Unsupported or oversized raster dimensions');
  return {data:'data:image/'+(png?'png':'jpeg')+';base64,'+b.toString('base64'),width,height};
}
export async function generate(spec,root,output){
  const model=compile(spec);
  if(path.extname(output).toLowerCase()!=='.pptx')throw Error('Output must end in .pptx');
  const pptx=new pptxgen();
  pptx.defineLayout({name:'AGY_WIDE',width:W,height:H});pptx.layout='AGY_WIDE';
  pptx.author='AGY Slide Studio';pptx.subject='Editable PowerPoint';pptx.title=model.title; pptx.lang='vi-VN';
  pptx.theme={headFontFace:model.font,bodyFontFace:model.font,lang:'vi-VN'};
  for(const page of model.slides){
    const slide=pptx.addSlide();slide.background={color:page.bg};
    for(const o of page.objects){
      const g={x:o.x,y:o.y,w:o.w,h:o.h};
      if(o.kind==='rect'||o.kind==='ellipse')slide.addShape(pptx.ShapeType[o.kind],{...g,fill:{color:o.fill},line:{color:o.fill,transparency:100}});
      else if(o.kind==='text')slide.addText(o.value,{...g,fontFace:o.font,fontSize:o.size,color:o.color,bold:!!o.bold,align:o.align||'left',valign:'mid',margin:0,breakLine:false});
      else if(o.kind==='chart'){
        const c=o.chart;slide.addChart(pptx.ChartType[c.kind],c.series.map(s=>({name:s.name,labels:c.labels,values:s.values})),{
          ...g,chartColors:model.theme.palette,showLegend:c.series.length>1||c.kind==='doughnut',legendPos:'b',legendFontSize:11,
          showTitle:false,showValue:c.kind==='doughnut',showPercent:false,
          catAxisLabelFontFace:model.font,catAxisLabelFontSize:12,valAxisLabelFontFace:model.font,valAxisLabelFontSize:12,
          ...(c.kind==='bar'?{barDir:'col',barGrouping:'clustered'}:{}),
          ...(c.kind!=='doughnut'?{showValAxisTitle:true,valAxisTitle:c.unit,valAxisTitleFontSize:12}:{})
        });
      }else if(o.kind==='table'){
        const rows=[o.headers.map(text=>({text,options:{bold:true,color:'FFFFFF',fill:{color:model.theme.accent}}})),...o.rows.map((row,i)=>row.map(text=>({text,options:{fill:{color:i%2?model.theme.soft:model.theme.paper}}})))];
        slide.addTable(rows,{...g,colW:Array(o.headers.length).fill(o.w/o.headers.length),rowH:.58,fontFace:model.font,fontSize:15,color:model.theme.ink,margin:5,autoPage:false,border:{type:'solid',pt:.5,color:model.theme.soft}});
      }else if(o.kind==='image'){
        const asset=await localImage(root,o.asset);const scale=Math.min(o.w/asset.width,o.h/asset.height);const w=asset.width*scale,h=asset.height*scale;slide.addImage({data:asset.data,x:o.x+(o.w-w)/2,y:o.y+(o.h-h)/2,w,h});
      }
    }
    if(page.notes)slide.addNotes(page.notes);
  }
  // Never overwrite an existing output. Stage next to target, publish atomically by hard link.
  const temp=path.join(path.dirname(output),'.agy-'+randomUUID()+'.pptx');
  try{await pptx.writeFile({fileName:temp});await fs.link(temp,output)}finally{await fs.rm(temp,{force:true})}
  return {slides:model.slides.length,output};
}
async function main(){
  const [input,output,...extra]=process.argv.slice(2);
  if(!input||!output||extra.length)throw Error('Usage: node slides/build.mjs deck.json output.pptx');
  const specPath=await fs.realpath(input);
  if((await fs.stat(specPath)).size>1024*1024)throw Error('Deck spec exceeds 1 MiB');
  const spec=JSON.parse(await fs.readFile(specPath,'utf8'));
  const result=await generate(spec,path.dirname(specPath),path.resolve(output));
  console.log(JSON.stringify(result));
}
if(process.argv[1]&&import.meta.url===pathToFileURL(path.resolve(process.argv[1])).href)main().catch(e=>{console.error(e.message);process.exitCode=1});
