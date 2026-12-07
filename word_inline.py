"""Revision-scoped, conservative inline Word editing; no document-wide XML reserialization."""
import io, re, zipfile, shutil, copy
import xml.etree.ElementTree as ET
from xml.parsers import expat
from xml.sax.saxutils import escape
from office_edit import W, MAX_HOST, MAX_TEXT

PART='word/document.xml'
T=lambda name:'{'+W+'}'+name
SPACE='{http://www.w3.org/XML/1998/namespace}space'
MAX_EDITS=100

def writable(z,read_xml,require):
    names=z.namelist()
    require('[Content_Types].xml' in names and PART in names,'Not a complete Word package')
    require(not any('_xmlsignatures/' in n.lower() or n.lower().endswith('vbaproject.bin') for n in names),'Signed or macro-enabled package')
    if 'word/settings.xml' in names:
        settings=read_xml(z,'word/settings.xml')
        require(settings.find(T('documentProtection')) is None,'Protected Word documents are read-only')

def targets(root):
    """Stable paragraph IDs and exact text-node ordinals, only for simple uniform runs."""
    body=root.find(T('body')); out={}; ordinals={id(t):i for i,t in enumerate(root.iter(T('t')))}
    if body is None:return out
    parents={id(c):p for p in root.iter() for c in p}
    for i,p in enumerate(root.iter(T('p'))):
        parent=parents.get(id(p))
        if parent is None:continue
        if parent is not body:
            if parent.tag!=T('tc'):continue
            tr=parents.get(id(parent)); tbl=parents.get(id(tr)) if tr is not None else None
            if tr is None or tbl is None or tr.tag!=T('tr') or tbl.tag!=T('tbl') or parents.get(id(tbl)) is not body:continue
        if any(c.tag not in (T('pPr'),T('r')) for c in p):continue
        if any(x.tag in (T('pPrChange'),T('rPrChange'),T('ins'),T('del'),T('vanish'),T('webHidden')) for x in p.iter()):continue
        runs=p.findall(T('r')); nodes=[]; signatures=[]
        if not runs:continue
        for run in runs:
            ts=run.findall(T('t'))
            if len(ts)!=1 or any(c.tag not in (T('rPr'),T('t')) for c in run):break
            t=ts[0]
            if len(t) or any(c in (t.text or '') for c in '\r\n\t'):break
            props=run.find(T('rPr'))
            signatures.append(ET.tostring(props,encoding='unicode') if props is not None else '')
            nodes.append(t)
        else:
            text=''.join(t.text or '' for t in nodes)
            if len(set(signatures))!=1 or not text.strip() or len(text)>MAX_TEXT:continue
            out[str(i)]={'paragraph':p,'text':text,'nodes':[ordinals[id(t)] for t in nodes],'lengths':[len(t.text or '') for t in nodes],'spaces':[t.get(SPACE)=='preserve' for t in nodes]}
    return out

def byte_ranges(raw,require,namespace=W,local='t'):
    require(len(raw)<=8*1024*1024 and b'\x00' not in raw and not re.search(br'<!\s*(?:DOCTYPE|ENTITY)',raw,re.I),'Unsafe or oversized XML')
    raw.decode('utf-8-sig')
    p=expat.ParserCreate(namespace_separator='|'); stack=[]; ranges=[]; target=namespace+'|'+local
    def start(name,attrs):
        n=None
        if name==target:n=len(ranges);ranges.append(None)
        stack.append((name,p.CurrentByteIndex,n))
    def end(name):
        _,a,n=stack.pop()
        if n is None:return
        end=p.CurrentByteIndex; j=a; quote=0
        while j<end:
            c=raw[j]
            if quote:
                if c==quote:quote=0
            elif c in (34,39):quote=c
            elif c==62:break
            j+=1
        if j<end and raw[end:end+2]==b'</' and b'<' not in raw[j+1:end]:ranges[n]=(j+1,end)
    p.XmlDeclHandler=lambda version,encoding,standalone:require(encoding is None or encoding.lower() in ('utf-8','utf8'),'Only UTF-8 Word XML is editable')
    p.StartElementHandler=start;p.EndElementHandler=end;p.Parse(raw,True)
    return ranges

def patched_xml(z,changes,read_xml,require):
    writable(z,read_xml,require)
    require(isinstance(changes,list) and 0<len(changes)<=MAX_EDITS,'Select 1–100 changes')
    raw=z.read(PART); root=read_xml(z,PART); available=targets(root); ranges=byte_ranges(raw,require)
    edits=[]; seen=set()
    for change in changes:
        require(isinstance(change,dict) and set(change)=={'id','before','after'},'Invalid change')
        key=change['id'];before=change['before'];after=change['after']
        require(isinstance(key,str) and key in available and key not in seen,'Unknown, complex or duplicate paragraph')
        seen.add(key);t=available[key]
        require(isinstance(before,str) and before==t['text'],'Paragraph changed')
        require(isinstance(after,str) and 0<len(after)<=MAX_TEXT and after.strip() and after==after.strip() and before!=after,'Use nonempty single-line text, no edge spaces, max 2000 characters')
        require(all(ord(c)>=32 and not 0xD800<=ord(c)<=0xDFFF and ord(c) not in (0xFFFE,0xFFFF) for c in after),'Invalid XML characters')
        # Keep all original run elements, styles and attributes. Put the replacement into
        # the first run; remaining identical-style runs become empty. No XML structural edits.
        for j,n in enumerate(t['nodes']):
            require(n<len(ranges) and ranges[n] is not None,'Unsupported XML text token')
            a,b=ranges[n];edits.append((a,b,escape(after if j==0 else '').encode('utf-8')))
    changed=raw
    for a,b,v in sorted(edits,reverse=True):changed=changed[:a]+v+changed[b:]
    ET.fromstring(changed)
    return changed

def patch_to(z,changes,read_xml,require,out,max_size):
    changed=patched_xml(z,changes,read_xml,require)
    names=z.namelist()
    with zipfile.ZipFile(out,'w') as dest:
        dest.comment=z.comment
        for info in z.infolist():
            if info.filename==PART:dest.writestr(copy.copy(info),changed)
            else:
                with z.open(info) as src,dest.open(copy.copy(info),'w') as dst:
                    shutil.copyfileobj(src,dst,1024*1024)
    if hasattr(out,'getbuffer'):size=out.getbuffer().nbytes
    else:size=out.stat().st_size
    require(size<=max_size,'Edited file exceeds output limit')
    with zipfile.ZipFile(out) as check:
        require(check.namelist()==names and check.testzip() is None,'Invalid edited package')

def patch(z,changes,read_xml,require):
    out=io.BytesIO()
    patch_to(z,changes,read_xml,require,out,MAX_HOST)
    return out.getvalue()
