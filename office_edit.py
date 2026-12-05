"""Conservative exact-run replacement, preserving untouched XML bytes and ZIP members."""
import hashlib, io, re, zipfile
from xml.parsers import expat
from xml.sax.saxutils import escape

MAX_HOST=10*1024*1024
MAX_TEXT=2000
W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
A='http://schemas.openxmlformats.org/drawingml/2006/main'

def sha(data):return hashlib.sha256(data).hexdigest()

def replace_run(raw,namespace,before,after,require):
    require(isinstance(before,str) and isinstance(after,str) and 0<len(before)<=MAX_TEXT and 0<len(after)<=MAX_TEXT and before!=after,'Invalid replacement')
    require(before==before.strip() and after==after.strip() and not any(c in before+after for c in '\r\n\t'),'Use a single nonempty text run without edge whitespace')
    require(all(ord(c)>=32 and not 0xD800<=ord(c)<=0xDFFF and ord(c) not in (0xFFFE,0xFFFF) for c in after),'Invalid XML characters')
    require(len(raw)<=8*1024*1024 and b'\x00' not in raw and not re.search(br'<!\s*(?:DOCTYPE|ENTITY)',raw,re.I),'Unsafe or oversized XML')
    decoded=raw.decode('utf-8-sig')
    # Expat reports the declared encoding without fragile regex quoting.
    p=expat.ParserCreate(namespace_separator='|'); stack=[]; matches=[]; target=namespace+'|t'
    def start(name,attrs):
        idx=p.CurrentByteIndex
        if stack:stack[-1]['nested']=True
        stack.append({'name':name,'start':idx,'text':[],'nested':False})
    def chars(s):
        if stack and stack[-1]['name']==target:stack[-1]['text'].append(s)
    def end(name):
        node=stack.pop()
        if name!=target or node['nested'] or ''.join(node['text'])!=before:return
        # XML names and quoted attributes may contain '>'; scan the actual opening tag.
        i=node['start']; quote=0
        while i<len(raw):
            c=raw[i]
            if quote:
                if c==quote:quote=0
            elif c in (34,39):quote=c
            elif c==62:break
            i+=1
        stop=p.CurrentByteIndex
        require(i<stop and raw[stop:stop+2]==b'</','Unsupported text token')
        segment=raw[i+1:stop]
        require(b'<' not in segment,'Complex text token; use agent workflow')
        matches.append((i+1,stop))
    p.XmlDeclHandler=lambda version,encoding,standalone: require(encoding is None or encoding.lower() in ('utf-8','utf8'),'Only UTF-8 XML text runs can be edited')
    p.StartElementHandler=start;p.EndElementHandler=end;p.CharacterDataHandler=chars
    p.Parse(raw,True)
    require(len(matches)==1,'Selection must match exactly one complete text run in this part')
    a,b=matches[0]; edited=raw[:a]+escape(after).encode('utf-8')+raw[b:]
    expat.ParserCreate(namespace_separator='|').Parse(edited,True)
    return edited

def package(z,part,namespace,before,after,require):
    names=z.namelist()
    require(not any('_xmlsignatures/' in n.lower() or n.lower().endswith('vbaproject.bin') for n in names),'Signed or macro-enabled packages cannot be edited')
    require(part in names and '[Content_Types].xml' in names,'Not a complete Office package')
    original=z.read(part); changed=replace_run(original,namespace,before,after,require)
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w') as result:
        result.comment=z.comment
        for info in z.infolist():
            result.writestr(info,changed if info.filename==part else z.read(info))
    data=out.getvalue();require(len(data)<=MAX_HOST,'Edited file exceeds host write limit')
    with zipfile.ZipFile(io.BytesIO(data)) as check:
        require(check.namelist()==names and check.testzip() is None,'Invalid edited package')
    return data
