import io,zipfile,tempfile,unittest,base64,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Store,ViewerError
from office_edit import W,replace_run,sha
from server import require
from test_native import archive

class EditTests(unittest.TestCase):
    def test_exact_run_bytes(self):
        raw=f'<w:document xmlns:w="{W}"><w:p><w:r><w:rPr><w:b/></w:rPr><w:t>A &amp; B</w:t></w:r></w:p></w:document>'.encode()
        changed=replace_run(raw,W,'A & B','C < D',require)
        self.assertEqual(changed,raw.replace(b'A &amp; B',b'C &lt; D'))
        with self.assertRaises(ViewerError):replace_run(raw,W,'A','C',require)
        with self.assertRaises(ViewerError):replace_run(raw,W,'A & B',' C',require)
        dup=raw.replace(b'</w:p>',b'<w:r><w:t>A &amp; B</w:t></w:r></w:p>')
        with self.assertRaises(ViewerError):replace_run(dup,W,'A & B','C',require)
    def test_encoding_guard(self):
        raw=(f'<?xml version="1.0" encoding="ISO-8859-1"?><w:document xmlns:w="{W}"><w:t>Old</w:t></w:document>').encode()
        with self.assertRaises(ViewerError):replace_run(raw,W,'Old','Mới',require)
    def test_stage_revision_and_package(self):
        raw=archive({'[Content_Types].xml':'<Types/>','word/document.xml':f'<w:document xmlns:w="{W}"><w:body><w:p><w:r><w:t>Old</w:t></w:r></w:p></w:body></w:document>','word/styles.xml':'<styles>unchanged</styles>'})
        with tempfile.TemporaryDirectory() as tmp:
            s=Store(tmp);k=s.begin('a.docx',len(raw))['id'];s.chunk(k,0,base64.b64encode(raw).decode());meta=s.finish(k)
            with self.assertRaises(ViewerError):s.prepare_edit(k,0,'Old','New','wrong')
            p=s.prepare_edit(k,0,'Old','New',meta['revision'])
            blob=base64.b64decode(s.edit_chunk(k,p['token'],0)['data'])
            self.assertEqual(sha(blob),p['revision']);self.assertEqual(s.get(k)['path'].read_bytes(),raw)
            with zipfile.ZipFile(io.BytesIO(blob)) as z:
                self.assertEqual(z.read('word/styles.xml'),b'<styles>unchanged</styles>');self.assertIn(b'>New<',z.read('word/document.xml'))
            s.discard_edit(k,p['token'])
            with self.assertRaises(ViewerError):s.edit_chunk(k,p['token'],0)
