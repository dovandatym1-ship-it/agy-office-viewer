"""Optional Chromium smoke test with a simulated MCP Apps host, not the real app."""
import base64, tempfile, sys
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Store, dispatch
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    store=Store(tmp)
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium' if Path('/usr/bin/chromium').exists() else None,args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1050,'height':750},color_scheme='light')
    page.route('https://studio-test.invalid/**',lambda r:r.fulfill(status=200,content_type='text/html',body='<html><body></body></html>'))
    page.goto('https://studio-test.invalid/')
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
    expect(f.locator('html')).to_have_attribute('data-theme','light')
    f.get_by_role('button',name='Switch to dark mode').click()
    expect(f.locator('html')).to_have_attribute('data-theme','dark')
    assert f.locator('html').evaluate("()=>localStorage.getItem('agy.office.studio.theme.v1')")=='dark'
    page.locator('iframe').evaluate('(el,html)=>el.srcdoc=html',(ROOT/'ui/viewer.html').read_text())
    f.locator('#status').filter(has_text='Ready').wait_for()
    expect(f.locator('html')).to_have_attribute('data-theme','dark')
    f.get_by_role('button',name='Switch to light mode').click()
    expect(f.locator('html')).to_have_attribute('data-theme','light')
    page.set_viewport_size({'width':390,'height':720})
    assert f.locator('header').evaluate('(el)=>el.scrollWidth<=el.clientWidth+1')
    page.set_viewport_size({'width':1050,'height':750})
    f.locator('#picker').set_input_files({'name':'sample.csv','mimeType':'text/csv','buffer':b'Name,Count\nA,12\n'})
    f.locator('td').filter(has_text='12').wait_for(); f.locator('td').filter(has_text='12').click()
    page.on('dialog',lambda d:d.accept()); f.get_by_role('button',name='Ask selection').click(); f.locator('#status').filter(has_text='Selection sent').wait_for(); assert 'B2' in messages[0]['content'][0]['text']
    page.locator('iframe').evaluate('el=>el.contentWindow.postMessage({jsonrpc:"2.0",method:"ui/notifications/tool-input",params:{arguments:{file:{name:"host.csv",resourceUri:"antigravity-file://test/host.csv"}}}},"*")')
    f.locator('td').filter(has_text='Hanoi').wait_for(); f.get_by_role('button',name='Close host.csv').click(); f.locator('td').filter(has_text='12').wait_for()
    from test_native import archive
    from test_workspace_images import realistic_png
    from native_preview import W,A,R
    raw=archive({'word/document.xml':f'<w:document xmlns:w="{W}" xmlns:a="{A}" xmlns:r="{R}"><w:body><w:p><w:r><w:rPr><w:b/></w:rPr><w:t>Native test phrase</w:t></w:r><w:r><a:blip r:embed="im"/></w:r></w:p></w:body></w:document>','word/_rels/document.xml.rels':f'<Relationships><Relationship Id="im" Type="{R}/image" Target="media/a.png"/></Relationships>','word/media/a.png':realistic_png()})
    f.locator('#picker').set_input_files({'name':'native.docx','mimeType':'application/vnd.openxmlformats-officedocument.wordprocessingml.document','buffer':raw})
    word=f.locator('.native-doc span').filter(has_text='Native test phrase');word.wait_for()
    assert word.evaluate('(e)=>getComputedStyle(e).fontWeight')=='700'
    f.get_by_role('button',name='Switch to dark mode').click()
    expect(f.locator('html')).to_have_attribute('data-theme','dark')
    assert f.locator('.native-doc').evaluate('(e)=>getComputedStyle(e).backgroundColor')=='rgb(255, 255, 255)'
    assert word.evaluate('(e)=>getComputedStyle(e).fontWeight')=='700'
    f.get_by_role('button',name='Switch to light mode').click()
    img=f.locator('.native-doc img');img.wait_for();assert img.evaluate('(e)=>e.src.startsWith("data:image/png;base64,")');img.evaluate('(e)=>e.decode()');assert img.evaluate('(e)=>e.naturalWidth')==512
    f.get_by_role('button',name='View image').click();f.locator('dialog[open] img').wait_for();f.locator('dialog').get_by_role('button',name='Close',exact=True).click()
    f.get_by_role('button',name='Ask AI about image').click();f.locator('#status').filter(has_text='Image sent to host').wait_for();assert messages[-1]['content'][1]['type']=='image'
    f.get_by_role('textbox',name='Find in document').fill('test phrase')
    f.get_by_role('button',name='Find',exact=True).click()
    f.locator('#results button').filter(has_text='Native test phrase').click()
    word.wait_for()
    f.get_by_role('button',name='Close native.docx').click();f.locator('td').filter(has_text='12').wait_for()
    from test_drawio import MODEL,compressed
    raw=('<mxfile><diagram name="BPMN">'+MODEL+'</diagram><diagram name="ERD">'+compressed(MODEL)+'</diagram></mxfile>').encode()
    f.locator('#picker').set_input_files({'name':'workflow.drawio','mimeType':'application/xml','buffer':raw})
    f.locator('.diagram-svg').wait_for()
    assert f.locator('.diagram-svg g[role=button]').count()==2
    f.get_by_role('button',name='Tiếp nhận',exact=True).click()
    f.get_by_role('button',name='Ask selection').click()
    f.locator('#status').filter(has_text='Selection sent').wait_for();assert 'Tiếp nhận' in messages[-1]['content'][0]['text']
    f.get_by_role('combobox',name='Diagram page').select_option('1');f.locator('#status').filter(has_text='ERD').wait_for()
    f.get_by_role('button',name='Zoom +').click();f.get_by_role('button',name='Fit diagram').click()
    f.get_by_role('textbox',name='Find diagram text').fill('Xác minh');f.get_by_role('button',name='Find',exact=True).click();f.locator('#results button').filter(has_text='Xác minh').click()
    assert not errors,errors
    browser.close()
print('Browser smoke: passed (mock host, picker, spreadsheet, Ask selection, native resource, tab close)')
