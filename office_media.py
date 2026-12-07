"""Bounded package-local PNG/JPEG images; no network, SVG or external files."""
import posixpath, struct
from pathlib import PurePosixPath
MAX_IMAGE=16*1024*1024
MAX_PIXELS=32_000_000
MAX_DIM=12000

def relationships(z,part,read_xml,require):
    p=PurePosixPath(part); rel=str(p.parent/'_rels'/(p.name+'.rels'))
    if rel not in z.namelist():return {}
    require(z.getinfo(rel).file_size<=1024*1024,'Relationship XML too large')
    prefix=part.split('/')[0]+'/media/'; result={}
    for item in read_xml(z,rel):
        t=item.get('Target',''); rid=item.get('Id','')
        if item.get('TargetMode')=='External' or not item.get('Type','').endswith('/image'):continue
        if not t or not rid or any(c in t for c in ('\\',':','?','#','%','\x00')):continue
        path=posixpath.normpath(t.lstrip('/') if t.startswith('/') else posixpath.join(str(p.parent),t))
        if path.startswith(prefix) and path in z.namelist() and len(path)<=512:result[rid]=path
    return result

def dimensions(data):
    if data.startswith(b'\x89PNG\r\n\x1a\n') and len(data)>=33 and data[8:16]==b'\x00\x00\x00\rIHDR':
        return 'image/png',*struct.unpack('>II',data[16:24])
    if data.startswith(b'\xff\xd8'):
        i=2
        while i+4<=len(data):
            if data[i]!=255:break
            while i<len(data) and data[i]==255:i+=1
            if i>=len(data):break
            marker=data[i];i+=1
            if marker in (0xD9,0xDA):break
            if marker==0x01 or 0xD0<=marker<=0xD7:continue
            if i+2>len(data):break
            length=int.from_bytes(data[i:i+2],'big')
            if length<2 or i+length>len(data):break
            if marker in (0xC0,0xC1,0xC2) and length>=8:
                h,w=struct.unpack('>HH',data[i+3:i+7]);return 'image/jpeg',w,h
            i+=length
    return None

def read(z,path,require):
    require(isinstance(path,str) and path in z.namelist(),'Unknown image')
    require(z.getinfo(path).file_size<=MAX_IMAGE,'Image exceeds byte limit')
    data=z.read(path); meta=dimensions(data);require(meta is not None,'Unsupported image')
    mime,w,h=meta
    require(0<w<=MAX_DIM and 0<h<=MAX_DIM and w*h<=MAX_PIXELS,'Image exceeds pixel limit')
    return mime,w,h,data

def metadata(z,path):
    if not path or path not in z.namelist() or z.getinfo(path).file_size>MAX_IMAGE:return None
    # Read only a bounded header for layout discovery. Full validation on asset request.
    with z.open(path) as stream:meta=dimensions(stream.read(min(z.getinfo(path).file_size,1024*1024)))
    if not meta or not (0<meta[1]<=MAX_DIM and 0<meta[2]<=MAX_DIM and meta[1]*meta[2]<=MAX_PIXELS):return None
    return {'mime':meta[0],'width':meta[1],'height':meta[2],'size':z.getinfo(path).file_size}

def available(z,path):return metadata(z,path) is not None
