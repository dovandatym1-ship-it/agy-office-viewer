import base64, json, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Store, ViewerError, URI, dispatch, safe_zip, executable

class ViewerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.store=Store(self.tmp.name)
    def tearDown(self): self.tmp.cleanup()
    def upload(self,name,data):
        key=self.store.begin(name,len(data))['id']; self.store.chunk(key,0,base64.b64encode(data).decode()); return key,self.store.finish(key)
    def test_text(self):
        key,meta=self.upload('test.txt','Xin chào'.encode()); self.assertEqual(meta['mode'],'text'); self.assertEqual(self.store.text(key)['text'],'Xin chào'); self.store.close(key)
        with self.assertRaises(ViewerError): self.store.text(key)
    def test_csv(self):
        key,_=self.upload('test.csv',b'Name,Count\nA,12\n'); data=self.store.sheet(key,0,1,10,1,3); self.assertEqual(data['rows']['2']['2']['value'],'12'); self.assertEqual(data['maxRow'],2)
    def test_chunk(self):
        key=self.store.begin('test.txt',3)['id']
        with self.assertRaises(ViewerError): self.store.chunk(key,1,'YQ==')
        with self.assertRaises(ViewerError): self.store.finish(key)
        self.store.chunk(key,0,'YWJj'); self.store.finish(key)
        with self.assertRaises(ViewerError): self.store.chunk(key,3,'YQ==')
    def test_unsupported(self):
        with self.assertRaises(ViewerError): self.store.begin('bad.exe',10)
        with self.assertRaises(ViewerError): self.store.begin('test.txt',251*1024*1024)
    def test_xlsx(self):
        import io
        b=io.BytesIO(); ns='http://schemas.openxmlformats.org/spreadsheetml/2006/main'; rel='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
        with zipfile.ZipFile(b,'w') as z:
            z.writestr('xl/workbook.xml',f'<workbook xmlns="{ns}" xmlns:r="{rel}"><sheets><sheet name="Data" r:id="r1"/></sheets></workbook>')
            z.writestr('xl/_rels/workbook.xml.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="r1" Target="worksheets/sheet1.xml"/></Relationships>')
            z.writestr('xl/worksheets/sheet1.xml',f'<worksheet xmlns="{ns}"><sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>Hello</t></is></c><c r="B1"><f>1+2</f><v>3</v></c></row></sheetData><mergeCells><mergeCell ref="A2:B2"/></mergeCells></worksheet>')
        key,meta=self.upload('test.xlsx',b.getvalue()); self.assertEqual(meta['sheets'],['Data']); d=self.store.sheet(key,0,1,10,1,3); self.assertEqual(d['rows']['1']['1']['value'],'Hello'); self.assertEqual(d['rows']['1']['2']['formula'],'1+2'); self.assertEqual(d['merges'],['A2:B2'])
    def test_mcp(self):
        tools=dispatch(self.store,'tools/list',{})['tools']; file=next(t for t in tools if t['name']=='view_file'); self.assertIn('.xlsx',file['_meta']['com.google.antigravity/ui']['entrypoints'][0]['extensions']); self.assertIn('.docx',file['_meta']['com.google.antigravity/ui']['entrypoints'][0]['extensions']); self.assertIn('relative',next(t for t in tools if t['name']=='open_office')['inputSchema']['properties']); self.assertIn('ui/initialize',dispatch(self.store,'resources/read',{'uri':URI})['contents'][0]['text']); self.assertTrue(dispatch(self.store,'tools/call',{'name':'begin','arguments':{'name':'x.exe','size':1}})['isError'])
    def test_stdio(self):
        p=subprocess.run([sys.executable,str(Path(__file__).resolve().parents[1]/'server.py')],input=json.dumps({'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-11-25'}})+'\n',capture_output=True,text=True,check=True); self.assertEqual(json.loads(p.stdout)['result']['serverInfo']['name'],'agy-office-html-studio')
    def test_zip_duplicate(self):
        import io, warnings
        b=io.BytesIO()
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            with zipfile.ZipFile(b,'w') as z: z.writestr('x','a');z.writestr('x','b')
        key=self.store.begin('x.docx',len(b.getvalue()))['id']; self.store.chunk(key,0,base64.b64encode(b.getvalue()).decode())
        with self.assertRaises(ViewerError): self.store.finish(key)
if __name__=='__main__': unittest.main()
