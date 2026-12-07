#!/usr/bin/env python3
"""Read-only macOS ONLYOFFICE inventory. No vendor process execution or file writes."""
import argparse,json,os,platform,plistlib,struct
from pathlib import Path
ARCH={0x01000007:'x86_64',0x0100000c:'arm64',7:'i386',12:'arm'}
MAX_ENTRIES=150000

def binary_arches(path):
    try:
        with path.open('rb') as stream:
            magic=stream.read(4)
            if magic in (b'\xcf\xfa\xed\xfe',b'\xce\xfa\xed\xfe',b'\xfe\xed\xfa\xcf',b'\xfe\xed\xfa\xce'):
                endian='<' if magic[0] in (0xcf,0xce) else '>'
                code=struct.unpack(endian+'I',stream.read(4))[0]
                return [ARCH.get(code,hex(code))]
            if magic in (b'\xca\xfe\xba\xbe',b'\xca\xfe\xba\xbf',b'\xbe\xba\xfe\xca',b'\xbf\xba\xfe\xca'):
                endian='>' if magic[0]==0xca else '<'
                wide=magic in (b'\xca\xfe\xba\xbf',b'\xbf\xba\xfe\xca')
                count=struct.unpack(endian+'I',stream.read(4))[0]
                if not 0<count<=32:return []
                found=[]
                for _ in range(count):
                    record=stream.read(32 if wide else 20)
                    if len(record)!=(32 if wide else 20):return []
                    code=struct.unpack(endian+'I',record[:4])[0];found.append(ARCH.get(code,hex(code)))
                return sorted(set(found))
    except (OSError,struct.error):pass
    return []

def inspect(app,machine=None):
    app=app.expanduser();machine=machine or platform.machine()
    result={'bundle':str(app),'present':app.is_dir(),'version':None,'components':{},'editor_ready':False}
    if not result['present']:return result
    contents=(app/'Contents').resolve()
    try:
        with (contents/'Info.plist').open('rb') as stream:
            plist=plistlib.load(stream);result['version']=plist.get('CFBundleShortVersionString');result['build']=plist.get('CFBundleVersion')
    except (OSError,ValueError,plistlib.InvalidFileException):pass
    found={k:[] for k in ('desktop','x2t','docbuilder','sdkjs','web-apps','api.js','AllFonts.js','font_selection.bin','slide-themes')}
    complete=True;scanned=0
    for root,dirs,files in os.walk(contents,followlinks=False):
        dirs[:]=sorted(d for d in dirs if not (Path(root)/d).is_symlink())
        for name in dirs+sorted(files):
            scanned+=1
            if scanned>MAX_ENTRIES:complete=False;break
            p=Path(root)/name
            if p.is_symlink():continue
            if name in ('sdkjs','web-apps') and p.is_dir():found[name].append(str(p))
            if name=='themes' and p.is_dir() and p.parent.name=='slide':found['slide-themes'].append(str(p))
            if not p.is_file():continue
            if name=='api.js' and p.parent.name=='documents':found['api.js'].append(str(p))
            if name in ('AllFonts.js','font_selection.bin'):found[name].append(str(p))
            key={'ONLYOFFICE':'desktop','DesktopEditors':'desktop','x2t':'x2t','docbuilder':'docbuilder'}.get(name)
            if key and os.access(p,os.X_OK):found[key].append(str(p))
        if not complete:break
    result['components']={k:sorted(set(v))[:20] for k,v in found.items()}
    result['scan_complete']=complete
    result['converter_candidates']=[{'path':p,'architectures':binary_arches(Path(p))} for p in result['components']['x2t']]
    result['native_converter_candidate']=any(machine in c['architectures'] for c in result['converter_candidates'])
    result['sdk_candidates']=[]
    for sdk in result['components']['sdkjs']:
        path=Path(sdk)
        editors={k:any((path/k/n).is_file() for n in ('sdk-all.js','sdk-all-min.js')) for k in ('word','cell','slide')}
        result['sdk_candidates'].append({'path':sdk,'compiled_editors':editors,'all_three':all(editors.values())})
    result['missing_indicators']=[k for k in ('x2t','sdkjs','web-apps','api.js','AllFonts.js','slide-themes') if not found[k]]
    result['status']='inventory_only'
    result['next_step']='Check matching font/SDK/converter versions, run disposable round trips, then test nested local iframe in actual Antigravity.'
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--app',type=Path,help='Explicit path to installed app bundle')
    a=p.parse_args()
    apps=[a.app] if a.app else [Path('/Applications/ONLYOFFICE.app'),Path('/Applications/ONLYOFFICE Desktop Editors.app'),Path.home()/'Applications/ONLYOFFICE.app']
    print(json.dumps({'platform':platform.system(),'architecture':platform.machine(),'installations':[inspect(x) for x in apps],'note':'Inventory only. No compatibility, conversion or embedding certified.'},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
