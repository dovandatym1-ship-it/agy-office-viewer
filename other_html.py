"""Bounded semantic HTML projections and exact-token roundtrip for XLSX/PPTX.

Only existing simple text/numeric values. No formula, rich shared string, layout or structure edits.
"""
import copy, re, hashlib, shutil, zipfile
from decimal import Decimal, InvalidOperation
from pathlib import PurePosixPath
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape
import native_preview as native
import office_media as media
import word_inline
from html_studio import add, CSS, MAX_HTML, MAX_EXPORT

X='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
R=native.R
MAX_CELLS=12000
MAX_NODES=12000
MAX_TEXT=2000
MAX_PART=8*1024*1024

def tag(ns,name):return '{'+ns+'}'+name

def part(z,name,read_xml,require):
    require(name in z.namelist() and z.getinfo(name).file_size<=MAX_PART,'Missing or oversized XML part')
    return read_xml(z,name)

def safe_package(z):
    names=z.namelist()
    return '[Content_Types].xml' in names and not any('_xmlsignatures/' in n.lower() or n.lower().endswith('vbaproject.bin') for n in names)

def sheet_parts(z,read_xml,require):
    root=part(z,'xl/workbook.xml',read_xml,require)
    rel=part(z,'xl/_rels/workbook.xml.rels',read_xml,require)
    targets={r.get('Id'):r.get('Target','') for r in rel if r.get('TargetMode')!='External' and r.get('Type','').endswith('/worksheet')}
    items=[]
    for sh in root.findall('./'+tag(X,'sheets')+'/'+tag(X,'sheet')):
        target=targets.get(sh.get(tag(R,'id')),'')
        require(target and '..' not in PurePosixPath(target).parts and '\\' not in target,'Invalid sheet relationship')
        target=target.lstrip('/') if target.startswith('/') else 'xl/'+target
        require(target.startswith('xl/worksheets/') and target in z.namelist(),'Missing worksheet')
        items.append((sh.get('name','Sheet'),target))
    require(0<len(items)<=256 and len({p for _,p in items})==len(items),'Invalid worksheet count or duplicate target')
    return root,items

def skeleton(revision,fmt):
    root=ET.Element('html',{'lang':'vi'});head=add(root,'head')
    add(head,'meta',charset='utf-8');add(head,'meta',name='viewport',content='width=device-width, initial-scale=1')
    add(head,'meta',**{'http-equiv':'Content-Security-Policy','content':"default-src 'none'; img-src 'self' file:; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"})
    add(head,'title','Office HTML Studio');add(head,'style',CSS)
    main=add(add(root,'body'),'main',**{'data-source-sha256':revision,'data-format':fmt})
    add(main,'header','Semantic preview. Change only mapped text; preserve structure. Formula caches may require recalculation in Office.')
    return root,main

def model(z,fmt,revision,read_xml,require):
    root,main=skeleton(revision,fmt);targets={};assets={};count=0
    writable=safe_package(z)
    def target(el,key,text,path,ns,local,ordinal,kind,editable):
        nonlocal count
        count+=1;require(count<=MAX_NODES,'Too many preview nodes')
        el.text=text[:MAX_TEXT]
        if editable and text and len(text)<=MAX_TEXT and not any(c in text for c in '\r\n\t'):
            require(key not in targets,'Duplicate edit anchor')
            el.set('data-edit-id',key);el.set('contenteditable','plaintext-only')
            targets[key]={'before':text,'part':path,'ns':ns,'local':local,'ordinal':ordinal,'kind':kind}
    if fmt=='xlsx':
        workbook,sheets=sheet_parts(z,read_xml,require)
        protection=workbook.find(tag(X,'workbookProtection'))
        # Some producers (including openpyxl) emit an empty, inactive element.
        writable=writable and (protection is None or (not protection.attrib and not len(protection) and not (protection.text or '').strip()))
        strings=[]
        if 'xl/sharedStrings.xml' in z.namelist():
            sr=part(z,'xl/sharedStrings.xml',read_xml,require)
            strings=[''.join(e.text or '' for e in item.iter(tag(X,'t')))[:MAX_TEXT] for item in sr.findall(tag(X,'si'))]
        for si,(name,path) in enumerate(sheets):
            sheet=part(z,path,read_xml,require)
            editable=writable and sheet.find(tag(X,'sheetProtection')) is None
            vals={id(e):n for n,e in enumerate(sheet.iter(tag(X,'v')))}
            texts={id(e):n for n,e in enumerate(sheet.iter(tag(X,'t')))}
            add(main,'h2',name);table=add(main,'table');body=add(table,'tbody')
            seen=set()
            for cell in sheet.iter(tag(X,'c')):
                ref=cell.get('r','');require(re.fullmatch(r'[A-Z]{1,3}[1-9][0-9]{0,6}',ref) is not None and ref not in seen,'Invalid or duplicate cell address')
                seen.add(ref);require(len(seen)<=MAX_CELLS,'Worksheet exceeds HTML cell limit')
                tr=add(body,'tr');add(tr,'td',ref);td=add(tr,'td')
                typ=cell.get('t','n');v=cell.find(tag(X,'v'));formula=cell.find(tag(X,'f'));raw=(v.text or '') if v is not None else ''
                if formula is not None:
                    target(td,'',('='+ (formula.text or '')+' [cached: '+raw+']'),path,X,'v',0,'numeric',False)
                elif typ=='s':
                    try:value=strings[int(raw)] if int(raw)>=0 else ''
                    except (ValueError,IndexError):value='[invalid shared string]'
                    target(td,'',value,path,X,'v',0,'text',False)
                elif typ=='inlineStr':
                    inline=cell.find(tag(X,'is'));t=inline.find(tag(X,'t')) if inline is not None else None
                    value=''.join(e.text or '' for e in inline.iter(tag(X,'t'))) if inline is not None else ''
                    simple=t is not None and len(inline)==1 and not len(t) and all(e.tag==tag(X,'is') for e in cell)
                    target(td,'x:'+str(si)+':'+ref,value,path,X,'t',texts.get(id(t),0),'text',editable and simple)
                else:
                    simple=typ=='n' and v is not None and not len(v) and all(e.tag==tag(X,'v') for e in cell) and numeric(raw)
                    target(td,'x:'+str(si)+':'+ref,raw,path,X,'v',vals.get(id(v),0),'numeric',editable and simple)
    elif fmt=='pptx':
        pres=part(z,'ppt/presentation.xml',read_xml,require)
        writable=writable and pres.find(tag(native.P,'modifyVerifier')) is None
        paths=native.slides(z,read_xml,require)
        require(len(set(paths))==len(paths),'Duplicate slide relationship targets')
        for si,path in enumerate(paths):
            slide=part(z,path,read_xml,require);add(main,'h2','Slide '+str(si+1))
            ordinals={id(e):i for i,e in enumerate(slide.iter(tag(native.A,'t')))}
            rels=media.relationships(z,path,read_xml,require)
            for shape in slide.iter(tag(native.P,'sp')):
                body=shape.find(tag(native.P,'txBody'))
                if body is None:continue
                locked=any(e.get('noTextEdit') in ('1','true') for e in shape.iter(tag(native.A,'spLocks')))
                for para in body.findall(tag(native.A,'p')):
                    p=add(main,'p')
                    for r in para:
                        if r.tag==tag(native.A,'r'):
                            t=r.find(tag(native.A,'t'))
                            if t is not None:
                                o=ordinals[id(t)];span=add(p,'span')
                                target(span,'p:'+str(si)+':'+str(o),t.text or '',path,native.A,'t',o,'text',writable and not locked and not len(t))
                        elif r.tag==tag(native.A,'br'):add(p,'br')
                        elif r.tag==tag(native.A,'fld'):
                            t=r.find(tag(native.A,'t'))
                            if t is not None:add(p,'span',(t.text or '')[:MAX_TEXT])
            # Preserve access to supported embedded pictures; no full slide layout reconstruction.
            for pic in slide.iter(tag(native.P,'pic')):
                for blip in pic.iter(tag(native.A,'blip')):
                    path2=rels.get(blip.get(tag(R,'embed')))
                    meta=media.metadata(z,path2)
                    if not meta:continue
                    if path2 not in assets:
                        mime,w,h,data=media.read(z,path2,require)
                        filename='assets/image-'+str(len(assets)+1).zfill(4)+('.png' if mime=='image/png' else '.jpg')
                        assets[path2]={'file':filename,'sha256':hashlib.sha256(data).hexdigest(),'size':len(data)}
                        require(len(assets)<=2048 and sum(a['size'] for a in assets.values())<=MAX_EXPORT,'Asset budget exceeded')
                    add(add(main,'figure'),'img',src=assets[path2]['file'],alt='Embedded slide image',loading='lazy')
    else:require(False,'Unsupported Office format')
    html=b'<!DOCTYPE html>\n'+ET.tostring(root,encoding='utf-8',method='xml',short_empty_elements=False)
    require(len(html)<=MAX_HTML,'HTML projection exceeds limit')
    return html,{'schema':1,'format':fmt,'source_sha256':revision,'targets':{k:v['before'] for k,v in targets.items()},'assets':assets},targets

def numeric(value):
    if not re.fullmatch(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]{1,3})?',value or '') or len(value)>64:return False
    try:
        n=Decimal(value);return n.is_finite() and (not n or -308<=n.adjusted()<=308) and len(n.as_tuple().digits)<=15
    except InvalidOperation:return False

def patch_to(z,fmt,revision,changes,read_xml,require,out,max_size):
    require(isinstance(changes,list) and 0<len(changes)<=100,'Select 1–100 edits')
    _,_,targets=model(z,fmt,revision,read_xml,require);seen=set();groups={}
    for change in changes:
        require(isinstance(change,dict) and set(change)=={'id','before','after'},'Invalid change')
        key=change['id'];require(isinstance(key,str) and key in targets and key not in seen,'Unknown or duplicate editable anchor');seen.add(key)
        t=targets[key];a=change['after'];require(change['before']==t['before'] and isinstance(a,str) and a!=t['before'] and 0<len(a)<=MAX_TEXT and a==a.strip(),'Invalid or stale replacement')
        require(all(ord(c)>=32 and not 0xD800<=ord(c)<=0xDFFF and ord(c) not in (0xFFFE,0xFFFF) for c in a),'Invalid XML characters')
        if t['kind']=='numeric':require(numeric(a),'Only finite Excel numeric values with up to 15 significant digits')
        groups.setdefault(t['part'],[]).append((t,a))
    changed={}
    for path,edits in groups.items():
        raw=z.read(path);ranges={};patches=[]
        for t,a in edits:
            k=t['ns'],t['local']
            if k not in ranges:ranges[k]=word_inline.byte_ranges(raw,require,*k)
            arr=ranges[k];n=t['ordinal']
            require(n<len(arr) and arr[n] is not None,'Unsupported XML token')
            x,y=arr[n];patches.append((x,y,escape(a).encode('utf-8')))
        previous=len(raw)
        for x,y,a in sorted(patches,reverse=True):
            require(0<=x<y<=previous,'Overlapping XML edits');raw=raw[:x]+a+raw[y:];previous=x
        ET.fromstring(raw);changed[path]=raw
    names=z.namelist()
    with zipfile.ZipFile(out,'w') as dest:
        dest.comment=z.comment
        for info in z.infolist():
            if info.filename in changed:dest.writestr(copy.copy(info),changed[info.filename])
            else:
                with z.open(info) as src,dest.open(copy.copy(info),'w') as dst:shutil.copyfileobj(src,dst,1024*1024)
    require(out.stat().st_size<=max_size,'Output exceeds limit')
    with zipfile.ZipFile(out) as verify:require(verify.namelist()==names and verify.testzip() is None,'Invalid output package')
