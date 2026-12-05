import base64, io, tempfile, unittest, zipfile
from unittest.mock import patch
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Store, ViewerError, dispatch
from native_preview import W, P, A, R

def archive(parts):
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w') as z:
        for name,content in parts.items(): z.writestr(name,content)
    return b.getvalue()

class NativeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.store=Store(self.tmp.name)
    def tearDown(self): self.tmp.cleanup()
    def upload(self,name,raw):
        key=self.store.begin(name,len(raw))['id']
        self.store.chunk(key,0,base64.b64encode(raw).decode())
        return key,self.store.finish(key)
    def test_word_without_engines(self):
        raw=archive({'word/document.xml':f'<w:document xmlns:w="{W}"><w:body><w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Heading</w:t></w:r></w:p><w:tbl><w:tr><w:tc><w:p><w:r><w:t>Cell</w:t></w:r></w:p></w:tc></w:tr></w:tbl></w:body></w:document>'})
        key,meta=self.upload('a.docx',raw)
        self.assertEqual(meta['mode'],'native')
        with patch('server.run',side_effect=AssertionError('external process forbidden')):
            result=self.store.native(key,0,0)
            self.assertEqual(result['blocks'],[{'kind':'heading','text':'Heading'},{'kind':'table','rows':[['Cell']]}])
            with patch('native_preview.word_blocks',side_effect=AssertionError('cache miss')):
                self.assertEqual(self.store.native(key,0,0),result)
    def test_slide_order(self):
        raw=archive({'ppt/presentation.xml':f'<p:presentation xmlns:p="{P}" xmlns:r="{R}"><p:sldIdLst><p:sldId r:id="b"/><p:sldId r:id="a"/></p:sldIdLst></p:presentation>',
            'ppt/_rels/presentation.xml.rels':f'<Relationships><Relationship Id="a" Type="{R}/slide" Target="slides/slide1.xml"/><Relationship Id="b" Type="{R}/slide" Target="slides/slide2.xml"/></Relationships>',
            **{f'ppt/slides/slide{i}.xml':f'<p:sld xmlns:p="{P}" xmlns:a="{A}"><p:sp><p:txBody><a:p><a:r><a:t>Slide {i}</a:t></a:r></a:p></p:txBody></p:sp></p:sld>' for i in (1,2)}})
        key,meta=self.upload('a.pptx',raw); self.assertEqual(meta['kind'],'slides')
        self.assertEqual(self.store.native(key,0,0)['blocks'][0]['text'],'Slide 2')
        self.assertEqual(self.store.native(key,1,0)['blocks'][0]['text'],'Slide 1')
    def test_unsafe_xml(self):
        key,_=self.upload('a.docx',archive({'word/document.xml':'<!DOCTYPE x [<!ENTITY x "bad">]><x>&x;</x>'}))
        response=dispatch(self.store,'tools/call',{'name':'native','arguments':{'key':key,'index':0,'start':0}})
        self.assertTrue(response['isError'])
    def test_word_window(self):
        raw=archive({'word/document.xml':f'<w:document xmlns:w="{W}"><w:body>'+''.join(f'<w:p><w:r><w:t>{i}</w:t></w:r></w:p>' for i in range(10))+'</w:body></w:document>'})
        key,_=self.upload('a.docx',raw); self.assertEqual(self.store.native(key,0,0)['next'],8)
        self.assertEqual(len(self.store.native(key,0,8)['blocks']),2)
        self.assertIsNone(self.store.native(key,0,8)['next'])
    def test_sheet_cache(self):
        key,_=self.upload('a.csv',b'A,B\n1,2\n'); data=self.store.sheet(key,0,1,10,1,3)
        with patch('server.csv_data',side_effect=AssertionError('cache miss')):
            self.assertEqual(self.store.sheet(key,0,1,10,1,3),data)
    def test_pdf_cache(self):
        key,_=self.upload('a.pdf',b'%PDF-fake')
        with patch('server.executable',side_effect=lambda x:x),patch('server.run',side_effect=[b'Pages: 1\n',b'\xff\xd8test',b'hello']) as run:
            first=self.store.page(key,1); second=self.store.page(key,1)
            self.assertEqual(first,second); self.assertEqual(run.call_count,3)

if __name__=='__main__': unittest.main()
