import io,tempfile,unittest,zipfile,base64,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Store,ViewerError,require,xml,safe_zip,MAX_CHUNK
import html_studio as hs
from native_preview import W,A,R,WP
from test_native import archive
from test_rich import png

class HTMLTests(unittest.TestCase):
    def test_roundtrip_copy_and_export(self):
        raw=archive({'[Content_Types].xml':'<Types/>','word/document.xml':f'<w:document xmlns:w="{W}" xmlns:a="{A}" xmlns:r="{R}" xmlns:wp="{WP}"><w:body><w:p><w:r><w:t>Old &amp; safe</w:t></w:r></w:p><w:p><w:r><w:drawing><wp:inline><a:blip r:embed="p"/></wp:inline></w:drawing></w:r></w:p></w:body></w:document>','word/_rels/document.xml.rels':f'<Relationships><Relationship Id="p" Type="{R}/image" Target="media/a.png"/></Relationships>','word/media/a.png':png(),'word/styles.xml':'<styles>unchanged</styles>'})
        with tempfile.TemporaryDirectory() as tmp,tempfile.TemporaryDirectory() as work:
            s=Store(tmp);s.workspace=work;k=s.begin('a.docx',len(raw))['id']
            s.chunk(k,0,base64.b64encode(raw).decode());m=s.finish(k)
            result=s.export_html(k,'a.zip');self.assertEqual(result['images'],1)
            with zipfile.ZipFile(Path(work)/'a.zip') as z:
                self.assertEqual(z.read('assets/image-0001.png'),png());html=z.read('index.html')
            self.assertIn(b'data-edit-id="0"',html)
            with self.assertRaises(FileExistsError):s.export_html(k,'a.zip')
            edited=html.replace(b'Old &amp; safe',b'New &lt; safe')
            changes=s.html_changes(k,edited.decode())['changes']
            self.assertEqual(changes,[{'id':'0','before':'Old & safe','after':'New < safe'}])
            with self.assertRaises(ViewerError):s.html_changes(k,edited.replace(b'contenteditable="plaintext-only"',b'contenteditable="true"').decode())
            with self.assertRaises(ViewerError):s.html_changes(k,edited.replace(b'assets/image-0001.png',b'https://example.com/x.png').decode())
            with self.assertRaises(ViewerError):s.save_word_copy(k,'stale',changes,'a.docx')
            s.save_word_copy(k,m['snapshotRevision'],changes,'a.docx')
            with zipfile.ZipFile(Path(work)/'a.docx') as z:
                self.assertIn(b'New &lt; safe',z.read('word/document.xml'));self.assertEqual(z.read('word/media/a.png'),png());self.assertEqual(z.read('word/styles.xml'),b'<styles>unchanged</styles>')
            self.assertEqual(s.get(k)['path'].read_bytes(),raw)
            with self.assertRaises(FileExistsError):s.save_word_copy(k,m['snapshotRevision'],changes,'a.docx')
            with self.assertRaises(ViewerError):s.save_word_copy(k,m['snapshotRevision'],changes,'../escape.docx')
    def test_protected(self):
        raw=archive({'[Content_Types].xml':'<Types/>','word/document.xml':f'<w:document xmlns:w="{W}"><w:body><w:p><w:r><w:t>Locked</w:t></w:r></w:p></w:body></w:document>','word/settings.xml':f'<w:settings xmlns:w="{W}"><w:documentProtection/></w:settings>'})
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'a.docx';p.write_bytes(raw)
            with safe_zip(p) as z:
                html,m=hs.build(z,hs.digest(p),xml,require)
            self.assertFalse(m['targets']);self.assertNotIn(b'data-edit-id=',html)
