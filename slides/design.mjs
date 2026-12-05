// Original deterministic slide compiler. No network or dynamic code evaluation.
export const W=13.333333,H=7.5;
export const THEMES={
  executive:{bg:'F7F8FA',ink:'14243A',muted:'52637A',accent:'176B87',soft:'E2EEF2',paper:'FFFFFF',dark:'14243A',palette:['176B87','41938A','CB8251','7865A7']},
  editorial:{bg:'F8F4EE',ink:'252A2C',muted:'625E58',accent:'A34E32',soft:'F1E2D6',paper:'FFFFFF',dark:'252A2C',palette:['A34E32','517A6E','B89A56','796B93']},
  blueprint:{bg:'F3F7FC',ink:'132D4D',muted:'4C6380',accent:'205FBE',soft:'DCE8F9',paper:'FFFFFF',dark:'102845',palette:['205FBE','1A8D85','D88B36','8B65BE']},
  minimal:{bg:'FFFFFF',ink:'20242A',muted:'545A63',accent:'374C72',soft:'EDEFF3',paper:'F8F9FB',dark:'20242A',palette:['374C72','61928C','C47F61','826D9F']},
  forest:{bg:'F4F7F3',ink:'19352A',muted:'526C5E',accent:'267153',soft:'DFEDE3',paper:'FFFFFF',dark:'19352A',palette:['267153','709A59','C28B47','577E9C']}
};
const types=['cover','section','statement','bullets','compare','metrics','timeline','process','chart','table','image','closing','canvas'];
export const layouts=Object.freeze(types);
const check=(ok,msg)=>{if(!ok)throw Error(msg)};
const object=(v,label)=>check(v&&typeof v==='object'&&!Array.isArray(v),label+' must be an object');
const allowed=(v,keys,label)=>{object(v,label);for(const k of Object.keys(v))check(keys.includes(k),label+': unsupported field '+k)};
const str=(v,max,label)=>{check(typeof v==='string'&&v.trim().length>0&&[...v].length<=max&&!/[\u0000-\u001f\u007f]/u.test(v),label+' must be nonempty single-line text <= '+max+' characters');return v};
const arr=(v,min,max,label)=>{check(Array.isArray(v)&&v.length>=min&&v.length<=max,label+' requires '+min+'–'+max+' items');return v};
const textList=(v,min,max,chars,label)=>arr(v,min,max,label).forEach((x,i)=>str(x,chars,label+' '+(i+1)));
const cards=(v,min,max,label,valueKey='label')=>arr(v,min,max,label).forEach((x,i)=>{allowed(x,[valueKey,'detail'],label+' '+i);str(x[valueKey],valueKey==='value'?18:36,label+' '+valueKey);str(x.detail,85,label+' detail')});
const tokens=['bg','ink','muted','accent','soft','paper','dark'];
function validateCanvas(elements,label){
  const checked=[];
  for(const [i,e] of arr(elements,1,30,label+' elements').entries()){
    const name=label+' element '+(i+1);object(e,name);
    check(['text','rect','ellipse','image'].includes(e.kind),name+' invalid kind');
    const base=['kind','x','y','w','h'];
    allowed(e,[...base,...(e.kind==='text'?['text','size','color','bold','align']:e.kind==='image'?['asset']:['fill','background'])],name);
    bounds(e.x,e.y,e.w,e.h);
    check(e.x>=.79&&e.y>=2.08&&e.x+e.w<=12.54+.001&&e.y+e.h<=6.65+.001,name+' outside safe content area');
    if(e.kind==='text'){
      str(e.text,280,name+' text');check(Number.isFinite(e.size)&&e.size>=14&&e.size<=48,name+' font size 14–48');
      check(tokens.includes(e.color||'ink'),name+' unknown color token');
      if(e.bold!==undefined)check(typeof e.bold==='boolean',name+' invalid bold');
      if(e.align!==undefined)check(['left','center','right'].includes(e.align),name+' invalid alignment');
      check(textFits(e.text,e.w,e.h,e.size),name+' text does not fit');
    }else if(e.kind==='image')str(e.asset,180,name+' image');
    else{
      check(tokens.includes(e.fill||'soft'),name+' unknown fill token');
      if(e.background!==undefined)check(typeof e.background==='boolean',name+' invalid background flag');
      check(!e.background||e.kind==='rect',name+' only rectangles can be background panels');
    }
    checked.push(e);
  }
  const intersection=(a,b)=>Math.min(a.x+a.w,b.x+b.w)-Math.max(a.x,b.x)>.01&&Math.min(a.y+a.h,b.y+b.h)-Math.max(a.y,b.y)>.01;
  const contains=(a,b)=>a.x<=b.x+.001&&a.y<=b.y+.001&&a.x+a.w>=b.x+b.w-.001&&a.y+a.h>=b.y+b.h-.001;
  for(let i=0;i<checked.length;i++)for(let j=i+1;j<checked.length;j++){
    const a=checked[i],b=checked[j];
    if(intersection(a,b))check((a.background&&!b.background&&contains(a,b))||(b.background&&!a.background&&contains(b,a)),label+' unintended overlap: elements '+(i+1)+' and '+(j+1));
  }
}
export function validate(spec){
  allowed(spec,['version','title','subtitle','theme','font','slides'],'deck');
  check(spec.version===1,'Unsupported deck schema version');str(spec.title,85,'deck title');
  if(spec.subtitle!==undefined)str(spec.subtitle,100,'deck subtitle');
  check(Object.hasOwn(THEMES,spec.theme||'executive'),'Unknown theme');
  if(spec.font!==undefined)check(['Arial','Aptos','Calibri','Noto Sans'].includes(spec.font),'Unsupported font');
  arr(spec.slides,1,60,'slides').forEach((s,i)=>{
    const p='slide '+(i+1);object(s,p);check(types.includes(s.type),p+': unknown type');
    const common=['type','title','subtitle','notes','sources'];
    const extra={cover:[],section:[],statement:['statement','detail'],bullets:['items'],compare:['left','right'],metrics:['items'],timeline:['items'],process:['items'],chart:['chart'],table:['headers','rows'],image:['asset','caption','detail'],closing:['items'],canvas:['elements']}[s.type];
    allowed(s,[...common,...extra],p);str(s.title,s.type==='cover'?85:75,p+' title');
    if(s.subtitle!==undefined)str(s.subtitle,105,p+' subtitle');
    if(s.notes!==undefined)check(typeof s.notes==='string'&&s.notes.length<=4000&&!/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/u.test(s.notes),p+' notes invalid');
    if(s.sources!==undefined)textList(s.sources,1,8,300,p+' sources');
    switch(s.type){
      case 'statement':str(s.statement,145,p+' statement');str(s.detail,155,p+' detail');break;
      case 'bullets':textList(s.items,1,5,115,p+' items');break;
      case 'closing':textList(s.items,1,3,100,p+' items');break;
      case 'compare':
        for(const side of ['left','right']){allowed(s[side],['label','items'],p+' '+side);str(s[side].label,38,p+' label');textList(s[side].items,1,4,65,p+' '+side)}break;
      case 'metrics':cards(s.items,2,3,p+' metrics','value');break;
      case 'timeline':case 'process':cards(s.items,2,4,p+' steps');break;
      case 'chart':{
        const c=s.chart;allowed(c,['kind','labels','series','unit','insight'],p+' chart');check(['bar','line','doughnut'].includes(c.kind),p+' chart kind');
        textList(c.labels,2,8,22,p+' labels');check(new Set(c.labels).size===c.labels.length,p+' duplicate categories');
        arr(c.series,1,c.kind==='doughnut'?1:3,p+' series').forEach((v,j)=>{allowed(v,['name','values'],p+' series');str(v.name,30,p+' series name');arr(v.values,c.labels.length,c.labels.length,p+' values').forEach(n=>check(typeof n==='number'&&Number.isFinite(n)&&Math.abs(n)<=1e12&&(c.kind!=='doughnut'||n>=0),p+' invalid chart value'));if(c.kind==='doughnut')check(v.values.some(n=>n>0),p+' empty doughnut')});
        str(c.unit,24,p+' unit');str(c.insight,135,p+' insight');break;
      }
      case 'table':textList(s.headers,2,5,28,p+' headers');arr(s.rows,1,6,p+' rows').forEach((row,j)=>{arr(row,s.headers.length,s.headers.length,p+' row '+j).forEach(v=>str(v,38,p+' cell'))});break;
      case 'image':str(s.asset,180,p+' asset');str(s.caption,85,p+' caption');str(s.detail,145,p+' detail');break;
      case 'canvas':validateCanvas(s.elements,p);break;
    }
  });
  return spec;
}
export function textFits(value,w,h,font){
  // Conservative heuristic, not a substitute for render-based font metrics.
  const units=Math.max(1,Math.floor(w*72/(font*.66)));
  let lines=0;
  for(const para of value.split('\n')){
    let used=0;lines++;
    for(const word of para.split(/\s+/u)){
      const n=[...word].reduce((a,c)=>a+(/\p{Script=Han}|\p{Script=Hangul}|\p{Script=Hiragana}|\p{Script=Katakana}/u.test(c)?2:1),0);
      if(n>units){if(used){lines++;used=0}lines+=Math.ceil(n/units)-1;used=n%units||units}
      else if(used&&used+1+n>units){lines++;used=n}else used+=n+(used?1:0)
    }
  }
  return lines*font*1.20<=h*72+0.01;
}
export function bounds(x,y,w,h){check([x,y,w,h].every(Number.isFinite)&&x>=0&&y>=0&&w>0&&h>0&&x+w<=W+.001&&y+h<=H+.001,'Element outside slide bounds')}
export function compile(spec){
  validate(spec);const theme=THEMES[spec.theme||'executive'];const font=spec.font||'Arial';
  const result=[];
  for(const [i,s] of spec.slides.entries()){
    const slide={type:s.type,bg:theme.bg,objects:[],notes:[s.notes||'',...(s.sources||[]).map((v,n)=>'Source '+(n+1)+': '+v)].filter(Boolean).join('\n')};
    const add=(kind,x,y,w,h,props)=>{bounds(x,y,w,h);slide.objects.push({kind,x,y,w,h,...props})};
    const box=(x,y,w,h,fill)=>add('rect',x,y,w,h,{fill});
    const txt=(value,x,y,w,h,size,color=theme.ink,opts={})=>{
      check(textFits(value,w,h,size),'Slide '+(i+1)+' text exceeds box at '+size+'pt: '+value.slice(0,48)+'; shorten or split slide');
      add('text',x,y,w,h,{value,size,color,font,...opts});
    };
    const head=()=>{
      box(.55,.37,.10,.42,theme.accent);txt(s.title,.79,.35,11.95,.99,29,theme.ink,{bold:true});
      if(s.subtitle)txt(s.subtitle,.79,1.37,11.85,.42,15,theme.muted);
      box(.79,1.92,11.75,.025,theme.soft);
    };
    const foot=(dark=false)=>{
      const color=dark?'DDE6ED':theme.muted;
      txt(spec.title,.79,7.02,10.4,.26,10,color);
      txt(String(i+1).padStart(2,'0')+' / '+String(spec.slides.length).padStart(2,'0'),11.25,7.02,1.3,.26,10,color,{align:'right'});
    };
    if(s.type==='cover'||s.type==='section'||s.type==='closing'){
      slide.bg=theme.dark;box(.85,.8,1.0,.09,theme.palette[1]);
      txt(s.type==='cover'?'PRESENTATION':s.type==='section'?'CHAPTER':'NEXT STEPS',.85,1.07,11.5,.35,13,'DDE6ED',{bold:true});
      txt(s.title,.85,1.69,11.6,2.15,43,'FFFFFF',{bold:true});
      if(s.subtitle||spec.subtitle&&s.type==='cover')txt(s.subtitle||spec.subtitle,.89,4.02,11.1,.72,23,'DDE6ED');
      if(s.type==='closing')s.items.forEach((v,j)=>txt('0'+(j+1)+'  '+v,.89,4.82+j*.65,11.3,.58,18,'FFFFFF'));
      foot(true);result.push(slide);continue;
    }
    head();
    if(s.type==='statement'){
      box(.79,2.22,.13,2.88,theme.accent);txt(s.statement,1.15,2.30,10.9,2.66,34,theme.ink,{bold:true});
      txt(s.detail,1.15,5.25,10.9,1.14,22,theme.muted);
    }else if(s.type==='bullets'){
      const h=4.62/s.items.length;
      s.items.forEach((v,j)=>{const y=2.12+j*h;txt(String(j+1).padStart(2,'0'),.82,y+.08,.63,.45,19,theme.accent,{bold:true});txt(v,1.62,y+.05,10.75,h-.15,21);if(j<s.items.length-1)box(1.62,y+h-.03,10.68,.018,theme.soft)});
    }else if(s.type==='compare'){
      for(const [j,side] of [s.left,s.right].entries()){
        const x=.79+j*6.03;box(x,2.16,5.75,4.54,j?theme.soft:theme.paper);
        txt(side.label,x+.26,2.42,5.18,.67,24,theme.ink,{bold:true});
        side.items.forEach((v,k)=>txt('•  '+v,x+.28,3.20+k*.78,5.14,.70,18,theme.ink));
      }
    }else if(s.type==='metrics'){
      const gap=.24,w=(11.75-gap*(s.items.length-1))/s.items.length;
      s.items.forEach((v,j)=>{const x=.79+j*(w+gap);box(x,2.25,w,3.95,theme.paper);box(x,2.25,w,.08,theme.palette[j]);txt(v.value,x+.18,2.85,w-.36,1.55,s.items.length===3?36:44,theme.accent,{bold:true});txt(v.detail,x+.22,4.52,w-.44,1.34,18,theme.ink)});
    }else if(s.type==='timeline'||s.type==='process'){
      const gap=.20,w=(11.75-gap*(s.items.length-1))/s.items.length;
      box(.94,2.77,11.44,.055,theme.accent);
      s.items.forEach((v,j)=>{const x=.79+j*(w+gap);box(x,2.45,w,.67,theme.accent);txt(String(j+1).padStart(2,'0'),x+.13,2.52,w-.26,.48,20,'FFFFFF',{bold:true});box(x,3.22,w,3.10,theme.paper);txt(v.label,x+.15,3.43,w-.30,1.02,20,theme.ink,{bold:true});txt(v.detail,x+.15,4.64,w-.30,1.47,15,theme.muted)});
    }else if(s.type==='chart'){
      add('chart',.79,2.12,8.54,4.58,{chart:s.chart});
      box(9.55,2.15,2.98,4.48,theme.soft);txt('KEY INSIGHT',9.78,2.40,2.52,.34,12,theme.accent,{bold:true});txt(s.chart.insight,9.78,2.94,2.50,3.25,19,theme.ink,{bold:true});
    }else if(s.type==='table'){
      for(const row of [s.headers,...s.rows])for(const value of row)check(textFits(value,11.75/s.headers.length-.16,.44,15),'Slide '+(i+1)+' table cell may overflow; shorten or split');
      add('table',.79,2.18,11.75,.58*(s.rows.length+1),{headers:s.headers,rows:s.rows});
    }else if(s.type==='canvas'){
      const ordered=[...s.elements.filter(e=>e.background),...s.elements.filter(e=>!e.background)];
      for(const e of ordered){
        if(e.kind==='text')txt(e.text,e.x,e.y,e.w,e.h,e.size,theme[e.color||'ink'],{bold:e.bold,align:e.align});
        else if(e.kind==='image')add('image',e.x,e.y,e.w,e.h,{asset:e.asset});
        else add(e.kind,e.x,e.y,e.w,e.h,{fill:theme[e.fill||'soft']});
      }
    }else if(s.type==='image'){
      add('image',.79,2.12,7.65,4.38,{asset:s.asset});
      txt(s.caption,.79,6.56,7.65,.30,12,theme.muted);txt(s.detail,8.73,2.42,3.80,3.94,23,theme.ink,{bold:true});
    }
    if(s.sources?.length)txt('Sources in speaker notes',.79,6.76,11.5,.21,9,theme.muted);
    foot();result.push(slide);
  }
  return {title:spec.title,font,theme,slides:result};
}
