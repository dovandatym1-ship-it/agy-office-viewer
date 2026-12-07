#!/usr/bin/env python3
"""Read-only inventory of locally installed ONLYOFFICE components on macOS.
No binary execution, downloads, copying, server startup or document access.
"""
import argparse,json,os,platform,plistlib
from pathlib import Path

def inspect(app):
    app=app.expanduser()
    result={'bundle':str(app),'present':app.is_dir(),'version':None,'components':{},'editor_ready':False}
    if not result['present']:return result
    contents=app/'Contents'
    try:
        with (contents/'Info.plist').open('rb') as f:
            result['version']=plistlib.load(f).get('CFBundleShortVersionString')
    except (OSError,ValueError,plistlib.InvalidFileException):pass
    candidates={'desktop':[],'x2t':[],'docbuilder':[],'sdkjs':[],'web-apps':[]}
    for root,dirs,files in os.walk(contents,followlinks=False):
        for name in dirs:
            if name in ('sdkjs','web-apps'):candidates[name].append(str(Path(root)/name))
        for name in files:
            key={'ONLYOFFICE':'desktop','DesktopEditors':'desktop','x2t':'x2t','docbuilder':'docbuilder'}.get(name)
            if key and os.access(Path(root)/name,os.X_OK):candidates[key].append(str(Path(root)/name))
    result['components']={k:sorted(set(v))[:20] for k,v in candidates.items()}
    result['editor_ready']=False # inventory cannot certify SDK or host compatibility
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--app',type=Path,help='Explicit path to installed ONLYOFFICE.app')
    a=p.parse_args()
    apps=[a.app] if a.app else [Path('/Applications/ONLYOFFICE.app'),Path.home()/'Applications/ONLYOFFICE.app']
    print(json.dumps({'platform':platform.system(),'architecture':platform.machine(),'installations':[inspect(x) for x in apps],'note':'Presence only; no executable or embedded editor compatibility verified.'},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
