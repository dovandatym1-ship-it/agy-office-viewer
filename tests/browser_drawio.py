"""Mock the official embed protocol and Antigravity write API; not real engine certification."""
import base64, os, tempfile, sys
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Store, dispatch, URI as APP_URI
from test_drawio import MODEL
URI='antigravity-file://test/process.drawio'
ORIGIN='http://localhost:8787'
os.environ['AGY_DRAWIO_LOCAL']='1'
EDITOR="""<!doctype html><textarea aria-label="Diagram XML"></textarea><button id="save">Save</button><script>
const field=document.querySelector('textarea');
addEventListener('message',e=>{if(e.source!==parent)return;const m=JSON.parse(e.data);if(m.action==='load')field.value=m.xml});
document.querySelector('#save').onclick=()=>parent.postMessage(JSON.stringify({event:'save',xml:field.value}),'*');
parent.postMessage(JSON.stringify({event:'init'}),'*');
</script>"""
with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    store=Store(tmp);workspace=Path(tmp)/'workspace';workspace.mkdir();store.workspace=str(workspace)
    source=[MODEL.encode()];writes=[];errors=[]
    browser=pw.chromium.launch(args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1200,'height':850})
    page.route('https://mock.invalid/**',lambda r:r.fulfill(status=200,content_type='text/html',body='<html><body></body></html>'))
    page.route(ORIGIN+'/**',lambda r:r.fulfill(status=200,content_type='text/html',body=EDITOR))
    page.goto('https://mock.invalid/')
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('dialog',lambda d:d.accept('recovered.drawio') if d.type=='prompt' else d.accept())
    def bridge(method,params):
        if method=='ui/initialize':return {'hostContext':{'com.google.antigravity/resources':{'write':True}}}
        if method=='resources/read' and params.get('uri')==URI:return {'contents':[{'uri':URI,'blob':base64.b64encode(source[0]).decode()}]}
        if method=='com.google.antigravity/resources/write':
            assert params['uri']==URI
            source[0]=base64.b64decode(params['blob']);writes.append(source[0]);return {}
        return dispatch(store,method,params)
    page.expose_function('bridge',bridge)
    page.set_content('''<iframe id="app" style="width:100%;height:800px;border:0"></iframe><script>window.addEventListener('message',async e=>{const m=e.data;if(e.source!==document.querySelector('iframe').contentWindow||m.id==null)return;try{const result=await bridge(m.method,m.params||{});e.source.postMessage({jsonrpc:'2.0',id:m.id,result},'*')}catch(err){e.source.postMessage({jsonrpc:'2.0',id:m.id,error:{code:-32603,message:String(err)}},'*')}})</script>''')
    page.locator('#app').evaluate('(el,html)=>el.srcdoc=html',dispatch(store,'resources/read',{'uri':APP_URI})['contents'][0]['text'])
    f=page.frame_locator('#app');f.locator('#status').filter(has_text='Ready').wait_for()
    page.locator('#app').evaluate('(el,uri)=>el.contentWindow.postMessage({jsonrpc:"2.0",method:"ui/notifications/tool-input",params:{arguments:{file:{name:"process.drawio",resourceUri:uri}}}},"*")',URI)
    f.locator('.diagram-svg').wait_for()
    def open_editor():
        f.get_by_role('button',name='Open official Draw.io',exact=True).click()
        e=f.frame_locator('iframe[title="Official Draw.io editor"]')
        e.locator('textarea').wait_for()
        f.get_by_role('status').filter(has_text='Official engine').wait_for()
        return e
    e=open_editor()
    expect(e.locator('textarea')).to_have_value(MODEL)
    new=MODEL.replace('Tiếp nhận','Updated')
    e.locator('textarea').fill(new);e.get_by_role('button',name='Save',exact=True).click()
    f.locator('#status').filter(has_text='Saved and verified Draw.io file').wait_for()
    assert source[0]==new.encode() and len(writes)==1
    e=open_editor()
    e.locator('textarea').fill('<mxGraphModel/>');e.get_by_role('button',name='Save',exact=True).click()
    f.get_by_role('status').filter(has_text='Missing graph root').wait_for()
    assert len(writes)==1
    external=MODEL.replace('Tiếp nhận','External').encode();source[0]=external
    revised=MODEL.replace('Tiếp nhận','Recovered')
    e.locator('textarea').fill(revised);e.get_by_role('button',name='Save',exact=True).click()
    f.get_by_role('status').filter(has_text='Source changed since opening').wait_for()
    assert source[0]==external and len(writes)==1
    f.get_by_label('Diagram save destination').select_option('copy')
    e.get_by_role('button',name='Save',exact=True).click()
    f.locator('#status').filter(has_text='Saved new diagram').wait_for()
    assert (workspace/'recovered.drawio').read_bytes()==revised.encode()
    assert source[0]==external and len(writes)==1 and not errors,errors
    browser.close()
print('Mock Draw.io embed: validated native save, rejected malformed/stale data, recovered to new copy')
