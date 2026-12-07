"""Bounded, offline semantic draw.io preview. Never execute source HTML, SVG or links."""
import base64, json, math, re, zlib
from html.parser import HTMLParser
from urllib.parse import unquote_to_bytes
import xml.etree.ElementTree as ET

MAX_FILE=32*1024*1024
MAX_PAGE=8*1024*1024
MAX_PAGES=100
MAX_CELLS=3000
MAX_COORD=1000000
MAX_RESULT=650000

def xml(raw,require,limit=MAX_PAGE):
    require(0<len(raw)<=limit and b'\x00' not in raw and not re.search(br'<!\s*(DOCTYPE|ENTITY)',raw,re.I),'Unsafe or oversized draw.io XML')
    return ET.fromstring(raw.decode('utf-8-sig'))

def pages(path,require):
    require(path.stat().st_size<=MAX_FILE,'Draw.io file exceeds 32 MiB')
    root=xml(path.read_bytes(),require,MAX_FILE)
    if root.tag=='mxGraphModel':return [('Page 1',root)]
    require(root.tag=='mxfile','Expected mxfile or mxGraphModel')
    result=[((p.get('name') or 'Page '+str(i+1))[:160],p) for i,p in enumerate(root.findall('diagram'))]
    require(0<len(result)<=MAX_PAGES,'Invalid draw.io page count')
    return result

def decode(page,require):
    if page.tag=='mxGraphModel':return page
    model=page.find('mxGraphModel')
    if model is not None:return model
    encoded=(page.text or '').strip()
    require(len(encoded)<=MAX_PAGE*2,'Compressed draw.io page too large')
    if encoded.startswith('<'):root=xml(encoded.encode(),require)
    else:
        packed=base64.b64decode(encoded,validate=True)
        try:
            dec=zlib.decompressobj(-15);raw=dec.decompress(packed,MAX_PAGE+1)
            require(len(raw)<=MAX_PAGE and dec.eof and not dec.unused_data and not dec.unconsumed_tail,'Invalid or oversized compressed page')
        except zlib.error:require(False,'Invalid compressed draw.io page')
        root=xml(unquote_to_bytes(raw),require)
    require(root.tag=='mxGraphModel','Invalid graph model')
    return root

class Label(HTMLParser):
    def __init__(self):super().__init__(convert_charrefs=True);self.parts=[];self.skip=0
    def handle_starttag(self,tag,attrs):
        if tag in ('script','style'):self.skip+=1
        if not self.skip and tag in ('br','div','p','li','tr'):self.parts.append('\n')
    def handle_endtag(self,tag):
        if tag in ('script','style'):self.skip=max(0,self.skip-1)
        if not self.skip and tag in ('div','p','li','tr'):self.parts.append('\n')
    def handle_data(self,data):
        if not self.skip:self.parts.append(data)

def label(value):
    p=Label()
    try:p.feed((value or '')[:8000]);p.close()
    except (ValueError,AssertionError):return ''
    return '\n'.join(x.strip() for x in ''.join(p.parts).splitlines() if x.strip())[:500]

def num(v,default=0):
    try:
        n=float(v)
        return n if math.isfinite(n) and abs(n)<=MAX_COORD else default
    except (TypeError,ValueError,OverflowError):return default

def color(v,default):
    if v=='none':return 'none'
    return v if isinstance(v,str) and re.fullmatch(r'#[0-9a-fA-F]{6}',v) else default

def style(raw):
    out={}
    for s in (raw or '')[:4000].split(';'):
        if '=' in s:
            k,v=s.split('=',1);out[k]=v
        elif s:out['shape']=s
    return out

def scene(model,require):
    root=model.find('root');require(root is not None,'Missing graph root')
    cells={};order=[]
    for item in root:
        c=item if item.tag=='mxCell' else item.find('mxCell') if item.tag in ('object','UserObject') else None
        if c is None:continue
        ident=item.get('id') or c.get('id')
        require(isinstance(ident,str) and 0<len(ident)<=160 and ident not in cells,'Invalid or duplicate cell ID')
        cells[ident]=(c,label(item.get('label') if item is not c and item.get('label') is not None else c.get('value')));order.append(ident)
        require(len(cells)<=MAX_CELLS,'Draw.io page exceeds 3000 cells')
    resolved={};vis={};visiting=set()
    def position(ident,depth=0):
        if ident in resolved:return resolved[ident]
        require(depth<=64 and ident not in visiting,'Invalid diagram parent hierarchy')
        c,_=cells[ident];parent=c.get('parent');visiting.add(ident)
        px,py,pw,ph=position(parent,depth+1) if parent in cells else (0,0,0,0)
        g=c.find('mxGeometry');x=y=w=h=0
        if g is not None:
            x,y,w,h=(num(g.get(k)) for k in ('x','y','width','height'));w=max(0,w);h=max(0,h)
            if g.get('relative')=='1' and c.get('vertex')=='1':
                x*=pw;y*=ph
                off=g.find("mxPoint[@as='offset']")
                if off is not None:x+=num(off.get('x'));y+=num(off.get('y'))
        resolved[ident]=(px+x,py+y,w,h)
        require(all(abs(v)<=MAX_COORD for v in resolved[ident]),'Diagram geometry outside bounds')
        vis[ident]=c.get('visible')!='0' and (vis.get(parent,True)) and not (parent in cells and cells[parent][0].get('collapsed')=='1')
        visiting.remove(ident);return resolved[ident]
    for ident in order:position(ident)
    nodes=[];edges=[];omitted=0;approx=0
    for ident in order:
        c,text=cells[ident]
        if not vis[ident] or c.get('vertex')!='1':continue
        x,y,w,h=resolved[ident];s=style(c.get('style'));shape=s.get('shape','rectangle')
        if not w or not h:omitted+=1;continue
        if shape in ('ellipse','doubleEllipse','circle'):kind='ellipse'
        elif shape in ('rhombus','diamond'):kind='diamond'
        elif shape in ('swimlane','lane'):kind='lane'
        elif shape=='hexagon':kind='hexagon'
        elif shape=='cylinder':kind='cylinder'
        elif shape in ('rectangle','rect','label','text','group','process'):kind='rect'
        else:kind='rect';approx+=1
        if any(k in s for k in ('image','rotation','gradientColor','stencil','flipH','flipV')):approx+=1
        fill=color(s.get('fillColor'),'none' if shape in ('text','group') else '#ffffff')
        stroke=color(s.get('strokeColor'),'none' if shape in ('text','group') else '#526579')
        nodes.append({'id':ident,'label':text,'x':x,'y':y,'w':w,'h':h,'kind':kind,'fill':fill,'stroke':stroke,'font':color(s.get('fontColor'),'#172435'),'size':min(48,max(8,num(s.get('fontSize'),12))),'bold':bool(int(num(s.get('fontStyle')))&1),'round':s.get('rounded')=='1','dash':s.get('dashed')=='1','line':min(12,max(.5,num(s.get('strokeWidth'),1))),'header':min(h,max(10,num(s.get('startSize'),30))) if kind=='lane' else 0})
    def endpoint(ref,other):
        if ref not in cells or not vis[ref]:return None
        x,y,w,h=resolved[ref];cx=x+w/2;cy=y+h/2
        if other is None:return [cx,cy]
        dx,dy=other[0]-cx,other[1]-cy
        if not dx and not dy:return [cx,cy]
        k=min(w/2/abs(dx) if dx else math.inf,h/2/abs(dy) if dy else math.inf)
        return [cx+dx*k,cy+dy*k]
    for ident in order:
        c,text=cells[ident]
        if not vis[ident] or c.get('edge')!='1':continue
        g=c.find('mxGeometry');parent=c.get('parent');px,py,_,_=resolved.get(parent,(0,0,0,0));s=style(c.get('style'))
        def point(name):
            p=g.find("mxPoint[@as='"+name+"']") if g is not None else None
            return [px+num(p.get('x')),py+num(p.get('y'))] if p is not None else None
        way=[]
        if g is not None:
            a=g.find("Array[@as='points']")
            if a is not None:way=[[px+num(p.get('x')),py+num(p.get('y'))] for p in a.findall('mxPoint')[:100]]
        source,target=c.get('source'),c.get('target')
        start=endpoint(source,way[0] if way else endpoint(target,None) or point('targetPoint')) or point('sourcePoint')
        end=endpoint(target,way[-1] if way else endpoint(source,None) or start) or point('targetPoint')
        if start is None or end is None or source and source in vis and not vis[source] or target and target in vis and not vis[target]:omitted+=1;continue
        if not way and s.get('edgeStyle') in ('orthogonalEdgeStyle','elbowEdgeStyle','segmentEdgeStyle'):
            mid=(start[0]+end[0])/2;way=[[mid,start[1]],[mid,end[1]]]
        pts=[start,*way,end]
        if any(abs(v)>MAX_COORD for p in pts for v in p):omitted+=1;continue
        edges.append({'id':ident,'label':text,'points':pts,'stroke':color(s.get('strokeColor'),'#526579'),'line':min(12,max(.5,num(s.get('strokeWidth'),1))),'dash':s.get('dashed')=='1','arrow':s.get('endArrow','classic')!='none','startArrow':s.get('startArrow','none')!='none'})
    coords=[[n['x'],n['y'],n['x']+n['w'],n['y']+n['h']] for n in nodes]+[[x,y,x,y] for e in edges for x,y in e['points']]
    bounds=[min(c[0] for c in coords)-30,min(c[1] for c in coords)-30,max(c[2] for c in coords)+30,max(c[3] for c in coords)+30] if coords else [0,0,600,400]
    bounds=[bounds[0],bounds[1],max(60,bounds[2]-bounds[0]),max(60,bounds[3]-bounds[1])]
    result={'nodes':nodes,'edges':edges,'bounds':bounds,'omitted':omitted,'approximate':approx}
    require(len(json.dumps(result,ensure_ascii=True))<=MAX_RESULT,'Diagram page exceeds preview response limit')
    return result
