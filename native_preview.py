"""Bounded semantic OOXML preview; deliberately not an Office layout engine."""
import json
from pathlib import PurePosixPath

W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
P='http://schemas.openxmlformats.org/presentationml/2006/main'
A='http://schemas.openxmlformats.org/drawingml/2006/main'
R='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
MAX_XML=8*1024*1024
MAX_SLIDES=500
MAX_BLOCKS=2000
MAX_MODEL=1000000
WINDOW=8

def tag(ns,name): return '{'+ns+'}'+name
def bounded_xml(z,name,read_xml,require):
    require(z.getinfo(name).file_size<=MAX_XML,'XML exceeds quick-preview limit; try page layout')
    return read_xml(z,name)

def words(node,ns,limit=2000):
    parts=[]; remaining=limit
    for e in node.iter():
        if e.tag==tag(ns,'t'):
            t=e.text or ''
        elif e.tag==tag(ns,'tab'): t='\t'
        elif e.tag in (tag(ns,'br'),tag(ns,'cr')): t='\n'
        else: continue
        parts.append(t[:remaining]); remaining-=len(t[:remaining])
        if remaining<=0: break
    return ''.join(parts)

def cell_rows(table,ns,require):
    rows=[]
    for row in table.findall(tag(ns,'tr')):
        require(len(rows)<200,'Table exceeds quick-preview row limit')
        cells=row.findall(tag(ns,'tc'))
        require(len(cells)<=16,'Table exceeds quick-preview column limit')
        rows.append([words(c,ns,240) for c in cells])
    return [{'kind':'table','rows':rows[i:i+6]} for i in range(0,len(rows),6)]

def bounded_blocks(blocks,require):
    require(len(blocks)<=MAX_BLOCKS,'Document exceeds quick-preview block limit')
    require(len(json.dumps(blocks,ensure_ascii=True))<=MAX_MODEL,'Document exceeds quick-preview text limit')
    return blocks

def word_blocks(z,read_xml,require):
    root=bounded_xml(z,'word/document.xml',read_xml,require)
    body=root.find(tag(W,'body')); require(body is not None,'Missing document body')
    blocks=[]
    for child in body:
        if child.tag==tag(W,'p'):
            style=child.find('./'+tag(W,'pPr')+'/'+tag(W,'pStyle'))
            style=style.get(tag(W,'val'),'') if style is not None else ''
            text=words(child,W)
            if text.strip():
                heading=style.lower().startswith(('heading','title'))
                blocks.append({'kind':'heading' if heading else 'paragraph','text':text})
        elif child.tag==tag(W,'tbl'):
            blocks.extend(cell_rows(child,W,require))
        require(len(blocks)<=MAX_BLOCKS,'Document exceeds quick-preview block limit')
    return bounded_blocks(blocks,require)

def slides(z,read_xml,require):
    pres=bounded_xml(z,'ppt/presentation.xml',read_xml,require)
    rel=bounded_xml(z,'ppt/_rels/presentation.xml.rels',read_xml,require)
    targets={r.get('Id'):r.get('Target','') for r in rel if r.get('TargetMode')!='External' and r.get('Type','').endswith('/slide')}
    ids=pres.findall('./'+tag(P,'sldIdLst')+'/'+tag(P,'sldId'))
    require(0<len(ids)<=MAX_SLIDES,'Unsupported slide count in quick preview')
    result=[]
    for i in ids:
        t=targets.get(i.get(tag(R,'id')),'')
        require(t and '..' not in PurePosixPath(t).parts and '\\' not in t,'Invalid slide relationship')
        path=t.lstrip('/') if t.startswith('/') else 'ppt/'+t
        require(path.startswith('ppt/slides/') and path.endswith('.xml') and path in z.namelist(),'Missing slide')
        result.append(path)
    return result

def slide_blocks(z,path,read_xml,require):
    root=bounded_xml(z,path,read_xml,require)
    blocks=[]
    for shape in root.iter(tag(P,'sp')):
        body=shape.find(tag(P,'txBody'))
        if body is None: continue
        for p in body.findall(tag(A,'p')):
            text=words(p,A)
            if text.strip(): blocks.append({'kind':'paragraph','text':text})
        require(len(blocks)<=MAX_BLOCKS,'Slide exceeds quick-preview block limit')
    for table in root.iter(tag(A,'tbl')):
        blocks.extend(cell_rows(table,A,require))
        require(len(blocks)<=MAX_BLOCKS,'Slide exceeds quick-preview block limit')
    return bounded_blocks(blocks,require)

def window(blocks,start,require):
    require(type(start) is int and 0<=start<=len(blocks),'Invalid block offset')
    end=min(len(blocks),start+WINDOW)
    return {'blocks':blocks[start:end],'total':len(blocks),'next':end if end<len(blocks) else None}
