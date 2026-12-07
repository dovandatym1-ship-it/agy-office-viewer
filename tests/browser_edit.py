"""Mock secure-context host write and stale-source rejection; not actual Antigravity."""
import base64, tempfile, sys, io, zipfile
from pathlib import Path
from playwright.sync_api import sync_playwright
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Store, dispatch
from native_preview import W
from test_native import archive
ROOT=Path(__file__).resolve().parents[1]
URI='antigravity-file://test/host.docx'

def fixture(text):
    return archive({'[Content_Types].xml':'<Types/>','word/document.xml':f'<w:document xmlns:w="{W}"><w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body></w:document>','word/styles.xml':'<styles>unchanged</styles>'})

with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    store=Store(tmp); workspace=Path(tmp)/'workspace';workspace.mkdir();store.workspace=str(workspace); source=[fixture('Old')]; writes=[]; messages=[];errors=[]
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium' if Path('/usr/bin/chromium').exists() else None,args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1050,'height':750})
    page.route('https://mock.invalid/**',lambda route:route.fulfill(status=200,content_type='text/html',body='<html><body></body></html>'))
    page.goto('https://mock.invalid/')
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('dialog',lambda d:d.accept('Revise the text') if d.type=='prompt' else d.accept())
    def bridge(method,params):
        if method=='ui/initialize':return {'protocolVersion':'2026-01-26','hostInfo':{'name':'Mock','version':'1'},'hostCapabilities':{},'hostContext':{'com.google.antigravity/resources':{'write':True}}}
        if method=='resources/read' and params['uri']==URI:return {'contents':[{'uri':URI,'blob':base64.b64encode(source[0]).decode()}]}
        if method=='com.google.antigravity/resources/write':
            assert params['uri']==URI
            source[0]=base64.b64decode(params['blob']);writes.append(source[0]);return {}
        if method=='ui/message':messages.append(params);return {}
        return dispatch(store,method,params)
    page.expose_function('bridge',bridge)
    page.set_content('''<iframe id="app" style="width:100%;height:720px;border:0"></iframe><script>window.addEventListener('message',async e=>{const m=e.data;if(e.source!==document.querySelector('iframe').contentWindow||m.id==null)return;try{const result=await bridge(m.method,m.params||{});e.source.postMessage({jsonrpc:'2.0',id:m.id,result},'*')}catch(err){e.source.postMessage({jsonrpc:'2.0',id:m.id,error:{code:-32603,message:String(err)}},'*')}})</script>''')
    page.locator('iframe').evaluate('(el,html)=>el.srcdoc=html',(ROOT/'ui/viewer.html').read_text())
    f=page.frame_locator('iframe');f.locator('#status').filter(has_text='Ready').wait_for()
    page.locator('iframe').evaluate('(el,uri)=>el.contentWindow.postMessage({jsonrpc:"2.0",method:"ui/notifications/tool-input",params:{arguments:{file:{name:"host.docx",resourceUri:uri}}}},"*")',URI)
    f.locator('.native-doc p').filter(has_text='Old').wait_for()
    f.get_by_role('button',name='Agent edit plan').click();f.locator('#status').filter(has_text='Edit planning request sent').wait_for()
    assert 'Do not write any file' in messages[0]['content'][0]['text'] and not writes
    def replace(before,after):
        f.get_by_role('button',name='Edit document',exact=True).click()
        p=f.locator('.word-flow [contenteditable="plaintext-only"]').filter(has_text=before);p.wait_for();p.fill(after)
        f.locator('.word-flow [contenteditable="plaintext-only"]').filter(has_text=after).press('Control+s')
    replace('Old','New')
    f.locator('#status').filter(has_text='Saved and verified host file').wait_for()
    assert len(writes)==1
    with zipfile.ZipFile(io.BytesIO(source[0])) as z:
        assert b'>New<' in z.read('word/document.xml') and z.read('word/styles.xml')==b'<styles>unchanged</styles>'
    # Export real HTML from the viewer, modify mapped text, review and save to original DOCX.
    # Export directly via store for deterministic filename, then exercise viewer review and native save.
    key=next(iter(store.docs));store.export_html(key,'projection.zip')
    with zipfile.ZipFile(workspace/'projection.zip') as z:edited=z.read('index.html').decode().replace('>New</p>','>HTML edited</p>')
    f.get_by_role('button',name='Review edited HTML').click()
    f.get_by_role('textbox',name='Edited HTML',exact=True).fill(edited)
    f.get_by_role('button',name='Validate HTML edits').click()
    f.locator('.word-flow [contenteditable="plaintext-only"]').filter(has_text='HTML edited').wait_for()
    f.get_by_role('button',name='Save changes',exact=True).click()
    f.locator('#status').filter(has_text='Saved and verified host file').wait_for()
    assert len(writes)==2
    with zipfile.ZipFile(io.BytesIO(source[0])) as z:assert b'>HTML edited<' in z.read('word/document.xml')
    external=fixture('External');source[0]=external
    replace('HTML edited','Bad')
    f.locator('#status').filter(has_text='File changed since opening').wait_for()
    assert len(writes)==2 and source[0]==external
    # Dirty draft stays intact on conflict; explicit refresh discards only after confirmation.
    f.locator('.word-flow [contenteditable="plaintext-only"]').filter(has_text='Bad').wait_for()
    f.get_by_role('button',name='Refresh',exact=True).click();f.locator('.word-flow p').filter(has_text='External').wait_for()
    # Duplicate native click should reuse the session rather than allocate another snapshot.
    page.locator('iframe').evaluate('(el,uri)=>el.contentWindow.postMessage({jsonrpc:"2.0",method:"ui/notifications/tool-input",params:{arguments:{file:{name:"host.docx",resourceUri:uri}}}},"*")',URI)
    f.locator('.word-flow p').filter(has_text='External').wait_for()
    assert len(store.docs)==1
    assert not errors,errors
    browser.close()
print('Browser edit smoke: host write/readback, agent plan and stale revision passed')
