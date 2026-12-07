import base64,io,tempfile,unittest,zipfile,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Store,ViewerError
from native_preview import W
from test_native import archive

def fixture(extra='',settings=None):
    p='<w:p><w:r><w:t>Repeated</w:t></w:r></w:p>'
    parts={'[Content_Types].xml':'<Types/>','word/document.xml':f'<w:document xmlns:w="{W}"><w:body>{p}{p}<w:p><w:r><w:t>Split </w:t></w:r><w:r><w:t>text</w:t></w:r></w:p><w:tbl><w:tr><w:tc><w:p><w:r><w:t>Cell</w:t></w:r></w:p></w:tc></w:tr></w:tbl><w:p><w:r><w:rPr><w:b/></w:rPr><w:t>Bold</w:t></w:r><w:r><w:t> plain</w:t></w:r></w:p>{extra}</w:body></w:document>','word/styles.xml':'<styles>unchanged</styles>'}
    if settings:parts['word/settings.xml']=settings
    return archive(parts)
class WordInlineTests(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.s=Store(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def upload(self,raw):
        key=self.s.begin('a.docx',len(raw))['id']
        self.s.chunk(key,0,base64.b64encode(raw).decode())
        return key,self.s.finish(key)
    def test_flow_and_batch(self):
        raw=fixture();k,m=self.upload(raw);d=self.s.word_flow(k,0);b=d['blocks']
        self.assertTrue(d['writable']);self.assertNotEqual(b[0]['edit']['id'],b[1]['edit']['id'])
        self.assertNotIn('edit',b[4])
        changes=[{**b[1]['edit'],'after':'Changed & safe'},{**b[2]['edit'],'after':'New text'},{**b[3]['cellEdits'][0][0],'after':'Updated cell'}]
        p=self.s.prepare_word_edits(k,m['revision'],changes);blob=base64.b64decode(self.s.edit_chunk(k,p['token'],0)['data'])
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            content=z.read('word/document.xml')
            self.assertIn(b'>Repeated<',content);self.assertIn(b'>Changed &amp; safe<',content);self.assertIn(b'>New text<',content);self.assertIn(b'>Updated cell<',content)
            self.assertEqual(z.read('word/styles.xml'),b'<styles>unchanged</styles>')
        self.assertEqual(self.s.get(k)['path'].read_bytes(),raw)
        k2,m2=self.upload(blob);b2=self.s.word_flow(k2,0)['blocks']
        self.s.prepare_word_edits(k2,m2['revision'],[{**b2[2]['edit'],'after':'Again'}])
        with self.assertRaises(ViewerError):self.s.prepare_word_edits(k,m['revision'],[changes[0],changes[0]])
        with self.assertRaises(ViewerError):self.s.prepare_word_edits(k,'stale',changes)
    def test_flow_pagination(self):
        k,_=self.upload(fixture('<w:p><w:r><w:t>More</w:t></w:r></w:p>'*60))
        a=self.s.word_flow(k,0);self.assertEqual(a['next'],24)
        self.assertEqual(self.s.word_flow(k,24)['next'],48)
        self.assertIsNone(self.s.word_flow(k,48)['next'])
    def test_protection(self):
        k,m=self.upload(fixture(settings=f'<w:settings xmlns:w="{W}"><w:documentProtection w:enforcement="1"/></w:settings>'))
        b=self.s.word_flow(k,0);self.assertFalse(b['writable'])
        with self.assertRaises(ViewerError):self.s.prepare_word_edits(k,m['revision'],[{**b['blocks'][0]['edit'],'after':'Changed'}])
