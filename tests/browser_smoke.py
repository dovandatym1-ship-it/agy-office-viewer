"""Optional Chromium smoke test with a simulated MCP Apps host, not the real app."""
import base64, tempfile, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Store, dispatch
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    store=Store(tmp)
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium' if Path('/usr/bin/chromium').exists() else None,args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1050,'height':750})
    errors=[]; messages=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    def bridge(method,params):
        if method=='ui/initialize': return {'protocolVersion':'2026-01-26','hostInfo':{'name':'Mock','version':'1'},'hostCapabilities':{},'hostContext':{}}
        if method=='resources/read' and params['uri'].startswith('antigravity-file://'):
            return {'contents':[{'uri':params['uri'],'blob':base64.b64encode(b'Name,Count\nHanoi,17\n').decode()}]}
        if method=='ui/message': messages.append(params);return {}
        return dispatch(store,method,params)
    page.expose_function('bridge',bridge)
    page.set_content('''<iframe id="app" style="width:100%;height:720px;border:0"></iframe><script>window.addEventListener('message',async e=>{const m=e.data;if(e.source!==document.querySelector('iframe').contentWindow||m.id==null)return;try{const result=await bridge(m.method,m.params||{});e.source.postMessage({jsonrpc:'2.0',id:m.id,result},'*')}catch(err){e.source.postMessage({jsonrpc:'2.0',id:m.id,error:{code:-32603,message:String(err)}},'*')}})</script>''')
    page.locator('iframe').evaluate('(el,html)=>el.srcdoc=html',(ROOT/'ui/viewer.html').read_text())
    f=page.frame_locator('iframe'); f.locator('#status').filter(has_text='Ready').wait_for()
    f.locator('#picker').set_input_files({'name':'sample.csv','mimeType':'text/csv','buffer':b'Name,Count\nA,12\n'})
    f.locator('td').filter(has_text='12').wait_for(); f.locator('td').filter(has_text='12').click()
    page.on('dialog',lambda d:d.accept()); f.get_by_role('button',name='Ask selection').click(); f.locator('#status').filter(has_text='Selection sent').wait_for(); assert 'B2' in messages[0]['content'][0]['text']
    page.locator('iframe').evaluate('el=>el.contentWindow.postMessage({jsonrpc:"2.0",method:"ui/notifications/tool-input",params:{arguments:{file:{name:"host.csv",resourceUri:"antigravity-file://test/host.csv"}}}},"*")')
    f.locator('td').filter(has_text='Hanoi').wait_for(); f.get_by_role('button',name='Close host.csv').click(); f.locator('td').filter(has_text='12').wait_for()
    assert not errors,errors
    browser.close()
print('Browser smoke: passed (mock host, picker, spreadsheet, Ask selection, native resource, tab close)')
