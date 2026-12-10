"""Local read-only MCP server. No network listeners or arbitrary path reads."""
import base64, csv, io, json, os, re, secrets, shutil, subprocess, sys, tempfile, time, zipfile
from pathlib import Path, PurePosixPath
import xml.etree.ElementTree as ET
import native_preview as native
import office_media as media
import sheet_index as sindex
import sheet_styles as styles
import office_edit as edit
import word_inline
import workspace_bridge
import html_studio
import drawio_preview as diagram
from xml.parsers.expat import ExpatError

ROOT = Path(__file__).resolve().parent
URI = 'ui://agy-office-html-studio/viewer.html'
DRAWIO_ORIGIN = 'http://localhost:8787'
def drawio_enabled(): return os.environ.get('AGY_DRAWIO_LOCAL') == '1'
def drawio_resource_meta(): return {'ui':{'csp':{'frameDomains':[DRAWIO_ORIGIN]}}} if drawio_enabled() else {}
EXTS = ['.docx','.xlsx','.pptx','.doc','.xls','.ppt','.odt','.ods','.odp','.csv','.pdf','.txt','.md','.drawio','.dio']
MAX_FILE = 250*1024*1024
MAX_CHUNK = 192*1024
MAX_UPLOAD_CHUNK = 384*1024
MAX_DOCS = 8
MAX_SESSION_INPUT = 512*1024*1024
TTL = 3600
NS = {'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships','p':'http://schemas.openxmlformats.org/package/2006/relationships'}

class ViewerError(Exception): pass

def require(ok, message):
    if not ok: raise ViewerError(message)

def integer(x, lo, hi):
    require(type(x) is int and lo <= x <= hi, 'Invalid numeric argument')
    return x

def safe_zip(path):
    z = zipfile.ZipFile(path)
    try:
        infos = z.infolist()
        require(len(infos)<=20000 and sum(x.file_size for x in infos)<=512*1024*1024, 'Archive exceeds expansion limit')
        require(all(x.file_size <= 32*1024*1024 and not x.flag_bits & 1 for x in infos), 'Unsupported encrypted or oversized archive member')
        require(len({x.filename for x in infos}) == len(infos), 'Duplicate archive entries')
        return z
    except Exception:
        z.close(); raise

def xml(z, name):
    data = z.read(name)
    require(not re.search(br'<!\s*(?:DOCTYPE|ENTITY)',data,re.I) and b'\x00' not in data, 'Unsafe XML')
    return ET.fromstring(data)

def colnum(ref):
    m = re.fullmatch(r'([A-Z]{1,3})([1-9][0-9]{0,6})',ref or '')
    if not m: return None
    n = 0
    for c in m[1]: n = n*26+ord(c)-64
    return int(m[2]),n

def sheet_book(path):
    with safe_zip(path) as z:
        book = xml(z,'xl/workbook.xml')
        rel = xml(z,'xl/_rels/workbook.xml.rels')
        targets = {r.get('Id'):r.get('Target') for r in rel if r.get('TargetMode')!='External'}
        sheets = []
        for s in book.findall('s:sheets/s:sheet',NS):
            target = targets.get(s.get('{'+NS['r']+'}id'),'')
            require(target and '..' not in PurePosixPath(target).parts, 'Invalid worksheet relationship')
            target = target.lstrip('/') if target.startswith('/') else 'xl/'+target
            require(target.startswith('xl/') and target in z.namelist(), 'Missing worksheet')
            sheets.append({'name':s.get('name','Sheet'),'target':target})
        require(0<len(sheets)<=256, 'Unsupported sheet count')
        return sheets

def sheet_data(path,index,start,count,first,width):
    sheets=sheet_book(path); integer(index,0,len(sheets)-1)
    with safe_zip(path) as z:
        strings=[]
        if 'xl/sharedStrings.xml' in z.namelist():
            strings=[''.join(t.text or '' for t in si.iter('{'+NS['s']+'}t')) for si in xml(z,'xl/sharedStrings.xml')]
        root=xml(z,sheets[index]['target']); rows={}; maxrow=0; maxcol=0
        for c in root.iter('{'+NS['s']+'}c'):
            pos=colnum(c.get('r'))
            if not pos: continue
            r,k=pos; maxrow=max(maxrow,r); maxcol=max(maxcol,k)
            if not (start<=r<start+count and first<=k<first+width): continue
            v=c.find('s:v',NS); f=c.find('s:f',NS); val=v.text or '' if v is not None else ''
            if c.get('t')=='s':
                try: val=strings[int(val)] if int(val)>=0 else ''
                except (ValueError,IndexError): val='[invalid shared string]'
            elif c.get('t')=='inlineStr': val=''.join(t.text or '' for t in c.iter('{'+NS['s']+'}t'))
            elif c.get('t')=='b': val='TRUE' if val=='1' else 'FALSE'
            cell={'value':val[:2000],'formula':(f.text or '')[:2000] if f is not None else None}
            sid=styles.style_id(c.get('s'))
            if sid is not None:cell['style']=sid
            rows.setdefault(str(r),{})[str(k)]=cell
        merges=[m.get('ref') for m in root.findall('s:mergeCells/s:mergeCell',NS)][:500]
        return {'rows':rows,'maxRow':maxrow,'maxCol':maxcol,'merges':merges}

def build_sheet_index(path,index,target):
    sheets=sheet_book(path); integer(index,0,len(sheets)-1)
    with safe_zip(path) as z:
        strings=[]
        if 'xl/sharedStrings.xml' in z.namelist():
            strings=[''.join(t.text or '' for t in si.iter('{'+NS['s']+'}t')) for si in xml(z,'xl/sharedStrings.xml')]
        root=xml(z,sheets[index]['target'])
        merges=[m.get('ref') for m in root.findall('s:mergeCells/s:mergeCell',NS)][:500]
        def cells():
            for c in root.iter('{'+NS['s']+'}c'):
                pos=colnum(c.get('r'))
                if not pos: continue
                v=c.find('s:v',NS); f=c.find('s:f',NS); val=v.text or '' if v is not None else ''
                if c.get('t')=='s':
                    try: val=strings[int(val)] if int(val)>=0 else ''
                    except (ValueError,IndexError): val='[invalid shared string]'
                elif c.get('t')=='inlineStr': val=''.join(t.text or '' for t in c.iter('{'+NS['s']+'}t'))
                elif c.get('t')=='b': val='TRUE' if val=='1' else 'FALSE'
                yield (*pos,val[:2000],(f.text or '')[:2000] if f is not None else None,styles.style_id(c.get('s')))
        return sindex.create(target,cells(),merges,require)

def csv_data(path,start,count,first,width):
    rows={}; maxrow=0; maxcol=0
    with path.open(encoding='utf-8-sig',newline='') as f:
        sample=f.read(8192); f.seek(0)
        try: dialect=csv.Sniffer().sniff(sample,delimiters=',;\t')
        except csv.Error: dialect=csv.excel
        for r,row in enumerate(csv.reader(f,dialect),1):
            maxrow=r; maxcol=max(maxcol,len(row))
            if start<=r<start+count:
                rows[str(r)]={str(k):{'value':v[:2000],'formula':None} for k,v in enumerate(row,1) if first<=k<first+width}
    return {'rows':rows,'maxRow':maxrow,'maxCol':maxcol,'merges':[]}

def executable(name):
    p=shutil.which(name)
    if p: return p
    for folder in ['/opt/homebrew/bin','/usr/local/bin']:
        candidate=Path(folder)/name
        if candidate.is_file(): return str(candidate)
    if name=='soffice':
        candidate=Path('/Applications/LibreOffice.app/Contents/MacOS/soffice')
        if candidate.is_file(): return str(candidate)
    raise ViewerError(f'Missing {name}. Install LibreOffice and Poppler; see README.')

def run(args, timeout=90):
    try: result=subprocess.run(args,capture_output=True,timeout=timeout,check=False)
    except subprocess.TimeoutExpired: raise ViewerError('Preview timed out')
    require(result.returncode==0, f'Local renderer failed ({result.returncode})')
    return result.stdout

class Store:
    def __init__(self,root): self.root=Path(root); self.docs={}; self.workspace=os.environ.get('AGY_OFFICE_WORKSPACE')
    def clean(self):
        for key,d in list(self.docs.items()):
            if time.monotonic()-d['at']>TTL: self.close(key)
    def close(self,key):
        d=self.docs.pop(key,None)
        if d: shutil.rmtree(d['dir'],ignore_errors=True)
    def get(self,key,ready=True):
        self.clean(); require(isinstance(key,str) and key in self.docs,'Unknown or expired document')
        d=self.docs[key]; require(not ready or d['ready'],'Upload not complete'); d['at']=time.monotonic(); return d
    def begin(self,name,size):
        self.clean(); require(len(self.docs)<MAX_DOCS,'Too many open files; close one first')
        require(isinstance(name,str) and 0<len(name)<=255,'Invalid file name')
        ext=Path(name).suffix.lower(); require(ext in EXTS,'Unsupported file type')
        integer(size,1,MAX_FILE); require(sum(x['size'] for x in self.docs.values())+size<=MAX_SESSION_INPUT,'Session input budget exceeded; close a file'); key=secrets.token_urlsafe(24); folder=self.root/key; folder.mkdir(mode=0o700)
        p=folder/('document'+ext); p.touch(mode=0o600)
        self.docs[key]={'dir':folder,'path':p,'ext':ext,'name':name,'size':size,'offset':0,'ready':False,'at':time.monotonic()}
        return {'id':key}
    def chunk(self,key,offset,data):
        d=self.get(key,False); require(not d['ready'],'Upload already complete')
        integer(offset,0,d['size']); require(offset==d['offset'],'Unexpected upload offset')
        require(isinstance(data,str) and len(data)<=4*((MAX_UPLOAD_CHUNK+2)//3),'Chunk too large')
        raw=base64.b64decode(data,validate=True); require(0<len(raw)<=MAX_UPLOAD_CHUNK and offset+len(raw)<=d['size'],'Invalid chunk size')
        with d['path'].open('ab') as f: f.write(raw)
        d['offset']+=len(raw); return {'offset':d['offset']}
    def finish(self,key):
        d=self.get(key,False); require(d['offset']==d['size'],'Upload incomplete'); require(not d['ready'],'Already opened')
        p=d['path']; ext=d['ext']
        if ext in ['.docx','.xlsx','.pptx','.odt','.ods','.odp']:
            with safe_zip(p): pass
        elif ext=='.pdf':
            with p.open('rb') as f: require(f.read(5)==b'%PDF-','Invalid PDF signature')
        if ext=='.xlsx': meta={'mode':'sheet','sheets':[s['name'] for s in sheet_book(p)]}
        elif ext=='.csv': meta={'mode':'sheet','sheets':['CSV']}
        elif ext in ['.docx','.pptx']: meta={'mode':'native','kind':'word' if ext=='.docx' else 'slides'}
        elif ext in ['.txt','.md']: meta={'mode':'text'}
        elif ext=='.pdf': meta={'mode':'pdf'}
        elif ext in ('.drawio','.dio'):
            pages=diagram.pages(p,require);meta={'mode':'diagram','diagramPages':[name for name,_ in pages]}
        else: meta={'mode':'office'}
        revision=html_studio.digest(p);d['ready']=True; return {'name':d['name'],'revision':revision if d['size']<=edit.MAX_HOST else None,'snapshotRevision':revision,**meta}
    def diagram_page(self,key,index):
        d=self.get(key);require(d['ext'] in ('.drawio','.dio'),'Not a draw.io file')
        pages=diagram.pages(d['path'],require);integer(index,0,len(pages)-1)
        return diagram.scene(diagram.decode(pages[index][1],require),require)

    def diagram_source(self,key,offset):
        d=self.get(key);require(d['ext'] in ('.drawio','.dio'),'Not a draw.io file')
        integer(offset,0,d['size']-1)
        with d['path'].open('rb') as f:
            f.seek(offset);raw=f.read(MAX_CHUNK)
        return {'data':base64.b64encode(raw).decode(),'offset':offset+len(raw),'size':d['size']}

    def diagram_validate(self,key):
        d=self.get(key);require(d['ext'] in ('.drawio','.dio'),'Not a draw.io file')
        pages=diagram.pages(d['path'],require)
        total=0
        for _,page in pages:
            model=diagram.decode(page,require)
            require(model.find('root') is not None,'Missing graph root')
            total+=sum(1 for _ in model.iter())
            require(total<=400000,'Diagram complexity exceeds editor safety budget')
        return {'revision':html_studio.digest(d['path']),'pages':len(pages),'size':d['size']}

    def diagram_copy(self,key,candidate,revision,name):
        d=self.get(key);c=self.get(candidate)
        require(self.workspace and key!=candidate and d['ext'] in ('.drawio','.dio') and c['ext']==d['ext'],'Invalid diagram copy or workspace disabled')
        require(revision==html_studio.digest(d['path']),'Snapshot revision mismatch')
        require(isinstance(name,str) and name.lower().endswith(d['ext']),'Output extension must match source')
        validated=self.diagram_validate(candidate)
        return {'name':workspace_bridge.publish(self.workspace,name,c['path'],require),'revision':validated['revision']}

    def native(self,key,index,start):
        d=self.get(key); require(d['ext'] in ['.docx','.pptx'],'No quick preview for this format')
        integer(index,0,499); integer(start,0,native.MAX_BLOCKS)
        with safe_zip(d['path']) as z:
            if d['ext']=='.docx':
                require(index==0,'Invalid Word section')
                if 'native_blocks' not in d: d['native_blocks']=native.word_blocks(z,xml,require)
                blocks=d['native_blocks']; total=1
            else:
                if 'slide_paths' not in d: d['slide_paths']=native.slides(z,xml,require)
                total=len(d['slide_paths']); integer(index,0,total-1)
                if d.get('native_index')!=index:
                    blocks=native.slide_blocks(z,d['slide_paths'][index],xml,require)
                    d['native_blocks']=blocks; d['native_index']=index
                else: blocks=d['native_blocks']
        result={**native.window(blocks,start,require),'sections':total,'index':index}
        if d['ext']=='.pptx':
            if d.get('scene_index')!=index:
                with safe_zip(d['path']) as z:
                    d['scene']=native.slide_scene(z,d['slide_paths'][index],xml,require)
                d['scene_index']=index
            result['scene']=d['scene']
        assets=set(d.get('allowed_assets',()))
        for block in result['blocks']:
            if block.get('asset'):assets.add(block['asset'])
        for item in (result.get('scene') or {}).get('items',[]):
            if item.get('asset'):assets.add(item['asset'])
        require(len(assets)<=2048,'Too many image references in this document')
        d['allowed_assets']=assets
        return result
    def limits(self):
        return {'maxFile':MAX_FILE,'uploadChunk':MAX_UPLOAD_CHUNK,'maxSession':MAX_SESSION_INPUT,'maxImage':media.MAX_IMAGE,'workspaceEnabled':bool(self.workspace),'hostFileLimit':edit.MAX_HOST,'drawioOrigin':DRAWIO_ORIGIN if drawio_enabled() else None,'drawioLimit':diagram.MAX_FILE}

    def open_workspace(self,relative):
        return workspace_bridge.snapshot(self.workspace,relative,self,require)

    def word_flow(self,key,start):
        d=self.get(key);require(d['ext']=='.docx','Word flow requires DOCX')
        integer(start,0,native.MAX_BLOCKS)
        if 'word_flow' not in d:
            with safe_zip(d['path']) as z:
                d['word_flow']=native.word_blocks(z,xml,require,flow=True)
                try:word_inline.writable(z,xml,require);d['word_writable']=True
                except ViewerError:d['word_writable']=False
        blocks=d['word_flow'];require(start<=len(blocks),'Invalid flow offset')
        end=min(start+24,len(blocks))
        while end>start and len(json.dumps(blocks[start:end],ensure_ascii=True))>650000:end-=1
        require(end>start or start==len(blocks),'Block exceeds preview budget')
        items=blocks[start:end]
        assets=set(d.get('allowed_assets',()))
        for b in items:
            if b.get('asset'):assets.add(b['asset'])
            for row in b.get('cellImages',[]):
                for images in row:
                    for item in images:
                        if item.get('asset'):assets.add(item['asset'])
        require(len(assets)<=2048,'Too many image references');d['allowed_assets']=assets
        return {'blocks':items,'next':end if end<len(blocks) else None,'total':len(blocks),'writable':d['word_writable']}

    def save_word_copy(self,key,revision,changes,name):
        d=self.get(key);require(d['ext'] in ('.docx','.xlsx','.pptx') and self.workspace,'Office workspace export is disabled')
        require(isinstance(name,str) and name.lower().endswith(d['ext']),'Output must match original Office extension')
        require(isinstance(revision,str) and revision==html_studio.digest(d['path']),'Snapshot revision mismatch')
        stage=d['dir']/('save-copy'+d['ext'])
        try:
            with safe_zip(d['path']) as z:html_studio.apply_to(z,d['ext'][1:],revision,changes,xml,require,stage,MAX_FILE)
            result=workspace_bridge.publish(self.workspace,name,stage,require)
            return {'name':result,'revision':html_studio.digest(stage),'count':len(changes)}
        finally:stage.unlink(missing_ok=True)

    def export_html(self,key,name):
        d=self.get(key);require(d['ext'] in ('.docx','.xlsx','.pptx') and self.workspace,'Office HTML export requires configured workspace')
        require(isinstance(name,str) and name.lower().endswith('.zip'),'HTML package must end in .zip')
        stage=d['dir']/'html-export.zip'
        try:
            with safe_zip(d['path']) as z:
                html,mapping=html_studio.project(z,d['ext'][1:],html_studio.digest(d['path']),xml,require)
                with zipfile.ZipFile(stage,'w',compression=zipfile.ZIP_DEFLATED) as output:
                    output.writestr('index.html',html)
                    output.writestr('mapping.json',json.dumps(mapping,ensure_ascii=False,indent=2))
                    for path,meta in mapping['assets'].items():
                        _,_,_,raw=media.read(z,path,require);output.writestr(meta['file'],raw)
            return {'name':workspace_bridge.publish(self.workspace,name,stage,require),'images':len(mapping['assets']),'targets':len(mapping['targets'])}
        finally:stage.unlink(missing_ok=True)

    def html_changes(self,key,html):
        d=self.get(key);require(d['ext'] in ('.docx','.xlsx','.pptx'),'Office OOXML required')
        require(isinstance(html,str) and len(html)<=html_studio.MAX_HTML,'HTML exceeds limit')
        revision=html_studio.digest(d['path'])
        with safe_zip(d['path']) as z:
            original,_=html_studio.project(z,d['ext'][1:],revision,xml,require)
            changes=html_studio.changes_from_html(original,html.encode('utf-8'),require)
            if d['ext']=='.docx':word_inline.patched_xml(z,changes,xml,require)
            else:
                stage=d['dir']/('review'+d['ext'])
                try:html_studio.apply_to(z,d['ext'][1:],revision,changes,xml,require,stage,MAX_FILE)
                finally:stage.unlink(missing_ok=True)
        require(len(json.dumps(changes,ensure_ascii=True))<=650000,'Too many changes for one review; use CLI')
        return {'changes':changes}

    def prepare_word_edits(self,key,revision,changes):
        d=self.get(key);require(d['ext']=='.docx' and d['size']<=edit.MAX_HOST,'Unsupported editable file')
        require(isinstance(revision,str) and revision==edit.sha(d['path'].read_bytes()),'Source revision mismatch')
        with safe_zip(d['path']) as z:data=word_inline.patch(z,changes,xml,require)
        token=secrets.token_urlsafe(24);d['edit_candidate']=(token,data)
        return {'token':token,'size':len(data),'revision':edit.sha(data),'count':len(changes)}

    def prepare_edit(self,key,index,before,after,revision):
        d=self.get(key);require(d['ext'] in ['.docx','.pptx'],'Direct editing is limited to DOCX/PPTX text runs')
        require(d['size']<=edit.MAX_HOST,'File exceeds host write limit')
        require(isinstance(revision,str) and revision==edit.sha(d['path'].read_bytes()),'Source revision mismatch')
        integer(index,0,499)
        with safe_zip(d['path']) as z:
            if d['ext']=='.docx':
                word_inline.writable(z,xml,require)
                require(index==0,'Invalid Word section');part='word/document.xml';ns=edit.W
            else:
                parts=native.slides(z,xml,require);integer(index,0,len(parts)-1);part=parts[index];ns=edit.A
            data=edit.package(z,part,ns,before,after,require)
        token=secrets.token_urlsafe(24)
        d['edit_candidate']=(token,data)
        return {'token':token,'size':len(data),'revision':edit.sha(data),'before':before,'after':after}

    def edit_chunk(self,key,token,offset):
        d=self.get(key); candidate=d.get('edit_candidate')
        require(candidate is not None and candidate[0]==token,'Unknown edit candidate')
        data=candidate[1]; integer(offset,0,len(data)-1)
        chunk=data[offset:offset+MAX_CHUNK]
        return {'data':base64.b64encode(chunk).decode(),'offset':offset+len(chunk)}

    def discard_edit(self,key,token):
        d=self.get(key);candidate=d.get('edit_candidate')
        if candidate and candidate[0]==token:d.pop('edit_candidate',None)
        return {'discarded':True}

    def image_info(self,key,path):
        d=self.get(key);require(isinstance(path,str) and path in d.get('allowed_assets',()),'Image has not been referenced by a preview')
        with safe_zip(d['path']) as z:
            mime,w,h,data=media.read(z,path,require)
        # Cache only one compressed raster per document; each request stays below the MCP result budget.
        d['image_cache']=(path,mime,w,h,data)
        return {'mime':mime,'width':w,'height':h,'size':len(data)}

    def image_chunk(self,key,path,offset):
        d=self.get(key);require(isinstance(path,str) and path in d.get('allowed_assets',()),'Image has not been referenced by a preview')
        cache=d.get('image_cache')
        if not cache or cache[0]!=path:
            self.image_info(key,path);cache=d['image_cache']
        data=cache[4];integer(offset,0,len(data)-1)
        chunk=data[offset:offset+MAX_CHUNK]
        return {'data':base64.b64encode(chunk).decode(),'offset':offset+len(chunk)}

    def word_find(self,key,query):
        d=self.get(key);require(d['ext']=='.docx','Not a Word document')
        require(isinstance(query,str) and 0<len(query.strip())<=200,'Invalid search')
        if 'word_flow' not in d:self.word_flow(key,0)
        results=[]
        for i,b in enumerate(d['word_flow']):
            value='\n'.join('\t'.join(row) for row in b['rows']) if b['kind']=='table' else b.get('text',b.get('alt',''))
            pos=value.casefold().find(query.strip().casefold())
            if pos>=0:results.append({'offset':i,'excerpt':value[max(0,pos-40):pos+120]})
            if len(results)>=40:break
        return {'hits':results}

    def asset(self,key,path):
        d=self.get(key)
        require(isinstance(path,str) and path in d.get('allowed_assets',()),'Image has not been referenced by a preview')
        with safe_zip(d['path']) as z:
            mime,w,h,data=media.read(z,path,require)
        require(len(data)<=384*1024,'Large image: use image_info and image_chunk')
        return {'mime':mime,'width':w,'height':h,'data':base64.b64encode(data).decode()}

    def native_find(self,key,query,start):
        d=self.get(key); require(d['ext'] in ['.docx','.pptx'],'Not a native preview')
        require(isinstance(query,str) and 0<len(query.strip())<=200,'Invalid search query')
        integer(start,0,499); query=query.strip()
        with safe_zip(d['path']) as z:
            if d['ext']=='.docx':
                require(start==0,'Invalid Word search offset')
                if 'native_blocks' not in d:d['native_blocks']=native.word_blocks(z,xml,require)
                return {'hits':native.hits(d['native_blocks'],query,0),'next':None}
            if 'slide_paths' not in d:d['slide_paths']=native.slides(z,xml,require)
            paths=d['slide_paths'];integer(start,0,len(paths)-1); end=min(start+8,len(paths))
            result=[]
            for i in range(start,end):
                blocks=native.slide_blocks(z,paths[i],xml,require)
                result.extend(native.hits(blocks,query,i))
                if len(result)>=40:return {'hits':result[:40],'next':i+1 if i+1<len(paths) else None}
            return {'hits':result,'next':end if end<len(paths) else None}

    def pdf(self,key,convert=False):
        d=self.get(key); p=d['path']; ext=d['ext']
        require(ext not in ['.csv','.txt','.md'],'No page renderer for this format')
        if ext=='.pdf': return p
        out=d['dir']/'document.pdf'
        if out.is_file(): return out
        require(convert is True,'Select Render pages to allow local Office conversion')
        profile=d['dir']/'profile'; user=profile/'user'; user.mkdir(parents=True,exist_ok=True)
        (user/'registrymodifications.xcu').write_text('<?xml version="1.0"?><oor:items xmlns:oor="http://openoffice.org/2001/registry"><item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="MacroSecurityLevel" oor:op="fuse"><value>3</value></prop></item></oor:items>',encoding='utf-8')
        run([executable('soffice'),'-env:UserInstallation='+profile.as_uri(),'--headless','--nologo','--nodefault','--norestore','--convert-to','pdf','--outdir',str(d['dir']),str(p)])
        require(out.is_file() and out.stat().st_size<=100*1024*1024,'Conversion did not produce a usable PDF'); return out
    def info(self,key,convert=False):
        d=self.get(key); p=self.pdf(key,convert)
        if 'pdf_info' in d: return d['pdf_info']
        info=run([executable('pdfinfo'),str(p)]).decode(errors='replace'); m=re.search(r'^Pages:\s+(\d+)',info,re.M)
        require(m and 0<int(m[1])<=10000,'Invalid or oversized page count'); d['pdf_info']={'pages':int(m[1])}; return d['pdf_info']
    def page(self,key,page):
        integer(page,1,self.info(key)['pages']); d=self.get(key); p=self.pdf(key)
        if d.get('page_cache_number')==page: return d['page_cache']
        raw=run([executable('pdftoppm'),'-f',str(page),'-l',str(page),'-scale-to','1400','-jpeg','-jpegopt','quality=78','-singlefile',str(p)])
        require(len(raw)<=600000 and raw.startswith(b'\xff\xd8'),'Page exceeds preview limit')
        text=run([executable('pdftotext'),'-f',str(page),'-l',str(page),'-layout',str(p),'-']).decode(errors='replace')[:24000]
        d['page_cache']={'jpeg':base64.b64encode(raw).decode(),'text':text}; d['page_cache_number']=page
        return d['page_cache']
    def search(self,key,query,start):
        require(isinstance(query,str) and 0<len(query)<=200,'Invalid search')
        pages=self.info(key)['pages']; integer(start,1,pages); end=min(pages,start+49)
        text=run([executable('pdftotext'),'-f',str(start),'-l',str(end),'-layout',str(self.pdf(key)),'-']).decode(errors='replace')
        hits=[]
        for n,part in enumerate(text.split('\f')[:end-start+1],start):
            for line in part.splitlines():
                if query.casefold() in line.casefold(): hits.append({'page':n,'text':line.strip()[:240]}); break
        return {'hits':hits,'next':end+1 if end<pages else None}
    def sheet(self,key,index,start,count,first,width):
        d=self.get(key); integer(start,1,1048576); integer(count,1,60); integer(first,1,16384); integer(width,1,30)
        require(d['ext'] in ['.xlsx','.csv'],'Not a spreadsheet')
        cache_key=(index,start,count,first,width)
        if d.get('sheet_cache_key')==cache_key: return d['sheet_cache']
        if d['ext']=='.xlsx':
            target=d['dir']/'sheet-index.sqlite'
            if d.get('indexed_sheet')!=index and d.get('unindexed_sheet')!=index:
                d.pop('indexed_sheet',None); d.pop('unindexed_sheet',None)
                target.unlink(missing_ok=True)
                try:
                    build_sheet_index(d['path'],index,target); d['indexed_sheet']=index
                except sindex.IndexTooLarge:
                    d['unindexed_sheet']=index
            if d.get('indexed_sheet')==index:
                result=sindex.read(target,start,count,first,width)
            else:
                result=sheet_data(d['path'],index,start,count,first,width)
        else:
            result=csv_data(d['path'],start,count,first,width)
        if d['ext']=='.xlsx':
            if 'styles' not in d:
                with safe_zip(d['path']) as z:d['styles']=styles.parse(z,xml)
            used={str(c['style']) for row in result['rows'].values() for c in row.values() if 'style' in c}
            result['styles']={k:d['styles'][k] for k in used if k in d['styles']}
        require(len(json.dumps(result,ensure_ascii=True))<700000,'Range too large; reduce columns or rows')
        d['sheet_cache_key']=cache_key; d['sheet_cache']=result; return result
    def text(self,key):
        d=self.get(key); require(d['ext'] in ['.txt','.md'],'Not a text document')
        with d['path'].open(encoding='utf-8-sig',errors='replace') as f: text=f.read(100001)
        return {'text':text[:100000],'truncated':len(text)>100000}

S={'type':'string'}; I={'type':'integer'}; B={'type':'boolean'}
def tool(name,desc,props=None,required=(),meta=None):
    t={'name':name,'description':desc,'inputSchema':{'type':'object','properties':props or {},'required':list(required),'additionalProperties':False},'annotations':{'readOnlyHint':True,'openWorldHint':False}}
    if name in ('save_word_copy','export_html','diagram_copy'):t['annotations']['readOnlyHint']=False;t['annotations']['destructiveHint']=False
    if meta: t['_meta']=meta
    return t
APP={'ui':{'visibility':['app']}}
def ui_meta(entries): return {'ui':{'resourceUri':URI},'com.google.antigravity/ui':{'entrypoints':entries}}
TOOLS=[tool('open_office','Open Office HTML Studio. Optionally preview an explicitly requested relative Office path inside the configured workspace; otherwise the user chooses a file.',{'relative':S},meta=ui_meta([{'type':'aux_pane','title':'Office HTML Studio'},{'type':'global','title':'Office HTML Studio'}])),tool('view_file','Open a host-selected Office file.',{'file':{'type':'object','properties':{'name':S,'resourceUri':S},'required':['name','resourceUri']}},['file'],ui_meta([{'type':'file','title':'Office HTML Studio','extensions':[e for e in EXTS if e not in ['.pdf','.txt','.md']]}]))]
SPECS={
'diagram_page':({'key':S,'index':I},['key','index']),
 'diagram_source':({'key':S,'offset':I},['key','offset']), 'diagram_validate':({'key':S},['key']), 'diagram_copy':({'key':S,'candidate':S,'revision':S,'name':S},['key','candidate','revision','name']),
'save_word_copy':({'key':S,'revision':S,'changes':{'type':'array','maxItems':100},'name':S},['key','revision','changes','name']), 'export_html':({'key':S,'name':S},['key','name']), 'html_changes':({'key':S,'html':S},['key','html']), 'limits':({},[]), 'open_workspace':({'relative':S},['relative']), 'image_info':({'key':S,'path':S},['key','path']), 'image_chunk':({'key':S,'path':S,'offset':I},['key','path','offset']), 'word_find':({'key':S,'query':S},['key','query']),
'word_flow':({'key':S,'start':I},['key','start']), 'prepare_word_edits':({'key':S,'revision':S,'changes':{'type':'array','minItems':1,'maxItems':100,'items':{'type':'object','properties':{'id':S,'before':S,'after':S},'required':['id','before','after'],'additionalProperties':False}}},['key','revision','changes']), 'prepare_edit':({'key':S,'index':I,'before':S,'after':S,'revision':S},['key','index','before','after','revision']), 'edit_chunk':({'key':S,'token':S,'offset':I},['key','token','offset']), 'discard_edit':({'key':S,'token':S},['key','token']), 'asset':({'key':S,'path':S},['key','path']), 'native_find':({'key':S,'query':S,'start':I},['key','query','start']), 'native':({'key':S,'index':I,'start':I},['key','index','start']), 'begin':({'name':S,'size':I},['name','size']), 'chunk':({'key':S,'offset':I,'data':S},['key','offset','data']), 'finish':({'key':S},['key']), 'close':({'key':S},['key']), 'info':({'key':S,'convert':B},['key']), 'page':({'key':S,'page':I},['key','page']), 'search':({'key':S,'query':S,'start':I},['key','query','start']), 'sheet':({'key':S,'index':I,'start':I,'count':I,'first':I,'width':I},['key','index','start','count','first','width']), 'text':({'key':S},['key'])}
for name,(props,required) in SPECS.items(): TOOLS.append(tool(name,'Local viewer helper: '+name,props,required,APP))

def call(store,name,args):
    if name in ['open_office','view_file']: return {'content':[{'type':'text','text':'Office HTML Studio view requested. Click the generated Office file in Antigravity App, or use the side panel. File contents have not yet been read.'}]}
    require(name in SPECS,'Unknown tool'); props,required=SPECS[name]; require(isinstance(args,dict) and set(required)<=args.keys()<=props.keys(),'Invalid tool arguments')
    result=getattr(store,name)(**args) or {'closed':True}
    return {'content':[{'type':'text','text':'Local viewer operation completed.'}],'structuredContent':result}

def dispatch(store,method,params):
    if method=='initialize':
        version=params.get('protocolVersion','2025-11-25'); return {'protocolVersion':version if version in ['2024-11-05','2025-03-26','2025-06-18','2025-11-25'] else '2025-11-25','capabilities':{'tools':{},'resources':{}},'serverInfo':{'name':'agy-office-html-studio','version':'1.0.0-rc.5'}}
    if method=='ping': return {}
    if method=='tools/list': return {'tools':TOOLS}
    if method=='resources/list': return {'resources':[{'uri':URI,'name':'Office HTML Studio','mimeType':'text/html;profile=mcp-app','_meta':drawio_resource_meta()}]}
    if method=='resources/templates/list': return {'resourceTemplates':[]}
    if method=='resources/read':
        require(params.get('uri')==URI,'Unknown resource'); return {'contents':[{'uri':URI,'mimeType':'text/html;profile=mcp-app','text':(ROOT/'ui/viewer.html').read_text(encoding='utf-8'),'_meta':drawio_resource_meta()}]}
    if method=='tools/call':
        try: return call(store,params.get('name'),params.get('arguments',{}))
        except (ViewerError,ValueError,TypeError,KeyError,OSError,zipfile.BadZipFile,ET.ParseError,ExpatError,csv.Error) as e:
            return {'isError':True,'content':[{'type':'text','text':str(e)[:400] if isinstance(e,ViewerError) else 'Invalid or unreadable document or request.'}]}
    raise ViewerError('Unsupported method')

def main():
    with tempfile.TemporaryDirectory(prefix='agy-office-') as tmp:
        store=Store(tmp)
        while True:
            line=sys.stdin.buffer.readline(2*1024*1024+1)
            if not line:break
            if len(line)>2*1024*1024:
                while line and not line.endswith(b'\n'):line=sys.stdin.buffer.readline(65536)
                print(json.dumps({'jsonrpc':'2.0','id':None,'error':{'code':-32600,'message':'Request too large'}}),flush=True);continue
            req={}
            try:
                require(len(line)<2*1024*1024,'Request too large'); req=json.loads(line)
                if not isinstance(req,dict) or 'id' not in req: continue
                out={'jsonrpc':'2.0','id':req['id'],'result':dispatch(store,req.get('method'),req.get('params',{}))}
            except Exception:
                out={'jsonrpc':'2.0','id':req.get('id') if isinstance(req,dict) else None,'error':{'code':-32602,'message':'Invalid or unsupported request'}}
            print(json.dumps(out,ensure_ascii=True),flush=True)
if __name__=='__main__': main()
