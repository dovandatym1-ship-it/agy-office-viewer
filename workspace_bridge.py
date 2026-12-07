"""Opt-in read-only workspace snapshots. POSIX descriptor-relative traversal, no symlinks."""
import os, stat
from pathlib import Path

def snapshot(root,relative,store,require):
    require(isinstance(root,str) and root and os.path.isabs(root),'Workspace backend disabled; configure AGY_OFFICE_WORKSPACE')
    require(os.name=='posix' and hasattr(os,'O_NOFOLLOW') and os.open in os.supports_dir_fd,'Secure workspace traversal unavailable')
    require(isinstance(relative,str) and 0<len(relative)<=4096 and not relative.startswith('/') and '\\' not in relative and '\x00' not in relative,'Use a relative workspace file path')
    parts=relative.split('/')
    require(all(p not in ('','.','..') for p in parts) and len(parts)<=64,'Invalid workspace path')
    flags=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW
    fd=os.open(root,flags);key=None
    try:
        for part in parts[:-1]:
            nxt=os.open(part,flags,dir_fd=fd);os.close(fd);fd=nxt
        source=os.open(parts[-1],os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
        with os.fdopen(source,'rb') as src:
            before=os.fstat(src.fileno());require(stat.S_ISREG(before.st_mode),'Not a regular file')
            key=store.begin(parts[-1],before.st_size)['id'];d=store.get(key,False)
            remaining=before.st_size
            with d['path'].open('wb') as dst:
                while remaining:
                    chunk=src.read(min(1024*1024,remaining));require(bool(chunk),'Source shrank during read')
                    dst.write(chunk);remaining-=len(chunk)
            after=os.fstat(src.fileno())
            require((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),'Source changed during read')
            d['offset']=before.st_size
            return {'id':key,**store.finish(key)}
    except Exception:
        if key:store.close(key)
        raise
    finally:os.close(fd)


def publish(root,name,source,require):
    """Publish a new regular file atomically without replacing existing files."""
    import secrets
    require(isinstance(root,str) and os.path.isabs(root),'Workspace backend disabled')
    require(isinstance(name,str) and 0<len(name)<=180 and name not in ('.','..') and not any(c in name for c in ('/','\\','\x00')),'Output must be a simple file name')
    require(os.name=='posix' and hasattr(os,'O_NOFOLLOW') and os.link in os.supports_dir_fd,'Secure workspace publish unavailable')
    fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    temp='.agy-stage-'+secrets.token_hex(16);created=False
    try:
        dst=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=fd);created=True
        with os.fdopen(dst,'wb') as out,source.open('rb') as src:
            while True:
                chunk=src.read(1024*1024)
                if not chunk:break
                out.write(chunk)
            out.flush();os.fsync(out.fileno())
        os.link(temp,name,src_dir_fd=fd,dst_dir_fd=fd,follow_symlinks=False)
        return name
    finally:
        if created:os.unlink(temp,dir_fd=fd)
        os.close(fd)
