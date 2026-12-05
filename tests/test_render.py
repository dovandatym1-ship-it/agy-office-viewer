"""Optional integration tests use fixture builders available in development environments."""
import base64, tempfile, unittest, sys, importlib.util
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Store, executable, ViewerError

def available():
    try:
        for name in ['soffice','pdfinfo','pdftoppm','pdftotext']: executable(name)
        return all(importlib.util.find_spec(x) for x in ['docx','pptx','openpyxl'])
    except ViewerError: return False

@unittest.skipUnless(available(),'LibreOffice, Poppler and fixture builders required')
class RenderTests(unittest.TestCase):
    def test_real_documents(self):
        from docx import Document
        from pptx import Presentation
        from openpyxl import Workbook
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); store=Store(root)
            doc=Document(); doc.add_heading('Office Viewer test',0); doc.add_paragraph('Document preview verified'); doc.save(root/'sample.docx')
            ppt=Presentation(); slide=ppt.slides.add_slide(ppt.slide_layouts[0]); slide.shapes.title.text='Slide preview verified'; ppt.save(root/'sample.pptx')
            wb=Workbook(); wb.active['A1']='Spreadsheet preview verified'; wb.active['B1']='=1+2'; wb.active.column_dimensions['A'].width=34; wb.save(root/'sample.xlsx')
            for file,expected in [('sample.docx','Document preview verified'),('sample.pptx','Slide preview verified'),('sample.xlsx','Spreadsheet preview verified')]:
                with self.subTest(file=file):
                    data=(root/file).read_bytes(); key=store.begin(file,len(data))['id']; store.chunk(key,0,base64.b64encode(data).decode()); store.finish(key)
                    self.assertGreaterEqual(store.info(key,True)['pages'],1); page=store.page(key,1); self.assertTrue(base64.b64decode(page['jpeg']).startswith(b'\xff\xd8')); self.assertIn(expected,page['text']); self.assertTrue(store.search(key,'preview',1)['hits']);
                    if file.endswith('.docx'):
                        pdf=store.pdf(key).read_bytes(); pkey=store.begin('sample.pdf',len(pdf))['id'];store.chunk(pkey,0,base64.b64encode(pdf).decode());store.finish(pkey);self.assertIn(expected,store.page(pkey,1)['text']);store.close(pkey)
                    store.close(key)
