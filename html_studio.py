"""DOCX -> editable XHTML projection -> revision-bound DOCX text patch.

No external engine, network, scripts, arbitrary HTML execution or overwrite.
"""
import argparse, hashlib, json, os, shutil, tempfile, zipfile
from pathlib import Path
import xml.etree.ElementTree as ET
import native_preview as native
import office_media as media
import word_inline

MAX_HTML=4*1024*1024
MAX_EXPORT=256*1024*1024
CSS="""body{margin:0;background:#eef1f5;color:#202735;font:16px/1.6 Arial,sans-serif}main{max-width:850px;margin:24px auto;padding:42px;background:white;box-sizing:border-box}h2{font-size:1.4em}p,td,span{white-space:pre-wrap;overflow-wrap:anywhere}table{border-collapse:collapse;width:100%;margin:18px 0}td{border:1px solid #ccd4df;padding:8px;vertical-align:top}img{max-width:100%;height:auto;display:block;margin:10px auto}figure{margin:12px 0}figcaption{font-size:.85em;color:#536071}*[data-edit-id]{outline:1px dashed #bac8da}header{font-size:.85em;color:#536071}@media(max-width:700px){main{padding:18px;margin:0}}@media print{body{background:white}main{margin:0;padding:0}*[data-edit-id]{outline:none}}"""

def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as src:
        for chunk in iter(lambda:src.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()

def add(parent,tag,text=None,**attrs):
    e=ET.SubElement(parent,tag,{k:str(v) for k,v in attrs.items()})
    if text is not None:e.text=text
    return e

def run_style(run):
    parts=[]
    if run.get('b'):parts.append('font-weight:bold')
    if run.get('i'):parts.append('font-style:italic')
    if run.get('u') or run.get('strike'):parts.append('text-decoration:'+('underline ' if run.get('u') else '')+('line-through' if run.get('strike') else ''))
    if run.get('color'):parts.append('color:'+run['color'])
    if run.get('size'):parts.append('font-size:'+str(run['size'])+'pt')
    return ';'.join(parts)

def build(z,revision,read_xml,require):
    blocks=native.word_blocks(z,read_xml,require,flow=True)
    from server import ViewerError
    try:word_inline.writable(z,read_xml,require);writable=True
    except ViewerError:writable=False
    root=ET.Element('html',{'lang':'vi'});head=add(root,'head')
    add(head,'meta',charset='utf-8');add(head,'meta',name='viewport',content='width=device-width, initial-scale=1')
    add(head,'meta',**{'http-equiv':'Content-Security-Policy','content':"default-src 'none'; img-src 'self' file:; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"})
    add(head,'title','Office HTML Studio');add(head,'style',CSS)
    body=add(root,'body');main=add(body,'main',**{'data-source-sha256':revision})
    add(main,'header','HTML projection · edit only marked text · save back to DOCX with revision validation')
    assets={};targets={}
    def image(parent,b):
        if not b.get('asset'):
            add(parent,'p',b.get('text','[Image unavailable]'));return
        path=b['asset']
        if path not in assets:
            mime,w,h,data=media.read(z,path,require)
            name='assets/image-'+str(len(assets)+1).zfill(4)+('.png' if mime=='image/png' else '.jpg')
            assets[path]={'file':name,'sha256':hashlib.sha256(data).hexdigest(),'size':len(data)}
            require(len(assets)<=2048 and sum(v['size'] for v in assets.values())<=MAX_EXPORT,'HTML asset budget exceeded')
        figure=add(parent,'figure');attrs={'src':assets[path]['file'],'alt':b.get('alt',''),'loading':'lazy'}
        if b.get('displayWidth'):attrs['width']=b['displayWidth']
        add(figure,'img',**attrs)
        if b.get('alt'):add(figure,'figcaption',b['alt'])
    def editable(e,edit,runs=None):
        if not writable or not edit:return False
        key=edit['id'];require(key not in targets,'Duplicate edit anchor')
        targets[key]=edit['before'];e.set('data-edit-id',key);e.set('contenteditable','plaintext-only')
        e.text=edit['before']
        if runs and all(run_style(r)==run_style(runs[0]) for r in runs):
            css=run_style(runs[0])
            if css:e.set('style',css)
        return True
    for b in blocks:
        if b['kind']=='image':image(main,b);continue
        if b['kind']=='table':
            table=add(main,'table');tbody=add(table,'tbody')
            for ri,row in enumerate(b['rows']):
                tr=add(tbody,'tr')
                for ci,value in enumerate(row):
                    td=add(tr,'td');edit=b.get('cellEdits',[[None]*len(row) for _ in b['rows']])[ri][ci]
                    images=b.get('cellImages',[[[] for _ in r] for r in b['rows']])[ri][ci]
                    if images:
                        add(td,'span',value)
                        for im in images:image(td,im)
                    elif not editable(td,edit):td.text=value
            continue
        p=add(main,'h2' if b['kind']=='heading' else 'p')
        if not editable(p,b.get('edit'),b.get('runs')):
            if b.get('runs'):
                for r in b['runs']:
                    span=add(p,'span',r['text']);css=run_style(r)
                    if css:span.set('style',css)
            else:p.text=b.get('text','')
    html=b'<!DOCTYPE html>\n'+ET.tostring(root,encoding='utf-8',method='xml',short_empty_elements=False)
    require(len(html)<=MAX_HTML,'HTML projection exceeds limit')
    manifest={'schema':1,'format':'docx','source_sha256':revision,'targets':targets,'assets':assets,'limitations':'Semantic projection; only mapped simple text may be changed. Layout/format/structure edits are rejected.'}
    return html,manifest

def parse_html(data,require):
    require(isinstance(data,bytes) and 0<len(data)<=MAX_HTML,'HTML exceeds limit')
    if data.startswith(b'<!DOCTYPE html>\n'):data=data[len(b'<!DOCTYPE html>\n'):]
    require(b'\x00' not in data and b'<!' not in data and b'<?' not in data,'Unsupported HTML declarations')
    return ET.fromstring(data.decode('utf-8'))

def changes_from_html(original,edited,require):
    a,b=parse_html(original,require),parse_html(edited,require);changes=[]
    def compare(x,y):
        require(x.tag==y.tag and x.attrib==y.attrib and len(x)==len(y),'HTML structure/format changed; use redesign workflow')
        require((x.tail or '')==(y.tail or ''),'Unmapped HTML changed')
        key=x.get('data-edit-id')
        if key is not None:
            require(not len(x) and not len(y),'Editable anchor must remain plain text')
            before=x.text or '';after=y.text or ''
            if before!=after:changes.append({'id':key,'before':before,'after':after})
        else:require((x.text or '')==(y.text or ''),'Read-only HTML text changed')
        for xc,yc in zip(x,y):compare(xc,yc)
    compare(a,b)
    require(0<len(changes)<=word_inline.MAX_EDITS,'No edits or too many changes (max 100)')
    return changes

def project(z,fmt,revision,read_xml,require):
    if fmt=='docx':return build(z,revision,read_xml,require)
    import other_html
    html,mapping,_=other_html.model(z,fmt,revision,read_xml,require)
    return html,mapping

def apply_to(z,fmt,revision,edits,read_xml,require,out,max_size):
    if fmt=='docx':return word_inline.patch_to(z,edits,read_xml,require,out,max_size)
    import other_html
    return other_html.patch_to(z,fmt,revision,edits,read_xml,require,out,max_size)

def export_folder(z,revision,out,read_xml,require,fmt='docx'):
    html,mapping=project(z,fmt,revision,read_xml,require)
    out.mkdir(mode=0o700);created=True
    try:
        (out/'assets').mkdir()
        (out/'index.html').write_bytes(html)
        (out/'mapping.json').write_text(json.dumps(mapping,ensure_ascii=False,indent=2),encoding='utf-8')
        for path,meta in mapping['assets'].items():
            _,_,_,data=media.read(z,path,require);(out/meta['file']).write_bytes(data)
    except Exception:
        if created:shutil.rmtree(out)
        raise
    return {'targets':len(mapping['targets']),'images':len(mapping['assets'])}

def main():
    from server import safe_zip,xml,require,MAX_FILE
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='action',required=True)
    ex=sub.add_parser('export');ex.add_argument('source',type=Path);ex.add_argument('folder',type=Path)
    ap=sub.add_parser('apply');ap.add_argument('source',type=Path);ap.add_argument('html',type=Path);ap.add_argument('output',type=Path)
    a=p.parse_args();fmt=a.source.suffix.lower().lstrip('.');require(fmt in ('docx','xlsx','pptx'),'DOCX, XLSX or PPTX required')
    # Snapshot first: mapping and output must refer to identical bytes, not a changing source.
    with tempfile.TemporaryDirectory(prefix='agy-html-cli-') as tmp:
        snap=Path(tmp)/('source.'+fmt);require(0<a.source.stat().st_size<=MAX_FILE,'Invalid source size')
        with a.source.open('rb') as src,snap.open('wb') as dst:
            total=0
            for chunk in iter(lambda:src.read(1024*1024),b''):
                total+=len(chunk);require(total<=MAX_FILE,'Source exceeds limit');dst.write(chunk)
        revision=digest(snap)
        require(digest(a.source)==revision,'Source changed during snapshot')
        with safe_zip(snap) as z:
            if a.action=='export':
                print(json.dumps(export_folder(z,revision,a.folder,xml,require,fmt)));return
            require(a.output.suffix.lower()=='.'+fmt,'Output format must match original')
            require(a.html.stat().st_size<=MAX_HTML,'HTML exceeds limit')
            original,_=project(z,fmt,revision,xml,require)
            with a.html.open('rb') as stream:edited=stream.read(MAX_HTML+1)
            edits=changes_from_html(original,edited,require)
            fd,temp=tempfile.mkstemp(prefix='.agy-html-',suffix='.'+fmt,dir=a.output.parent);os.close(fd);stage=Path(temp)
            try:
                apply_to(z,fmt,revision,edits,xml,require,stage,MAX_FILE)
                require(digest(a.source)==revision,'Source changed before publish')
                os.link(stage,a.output) # never overwrite
            finally:stage.unlink(missing_ok=True)
            print(json.dumps({'changes':len(edits),'output':str(a.output),'source_unchanged':True}))
if __name__=='__main__':main()
