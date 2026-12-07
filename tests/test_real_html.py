"""Roundtrip real Office packages, not merely synthetic ZIP XML."""
import importlib.util, tempfile, unittest, sys, subprocess, zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from html_studio import digest
from test_workspace_images import realistic_png

ROOT=Path(__file__).resolve().parents[1]
@unittest.skipUnless(all(importlib.util.find_spec(x) for x in ('docx','openpyxl','pptx')),'Optional fixture builders required')
class RealHTMLTests(unittest.TestCase):
    def test_cli_roundtrip(self):
        from docx import Document
        from docx.shared import Inches
        from openpyxl import Workbook, load_workbook
        from pptx import Presentation
        from pptx.util import Inches as PInches
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);image=root/'diagram.png';image.write_bytes(realistic_png())
            doc=Document();doc.add_paragraph('Nội dung cũ').runs[0].bold=True
            doc.add_picture(str(image),width=Inches(2));doc.add_table(rows=1,cols=1).cell(0,0).text='Giữ bảng'
            doc.save(root/'source.docx')
            wb=Workbook();wb.active['A1']=25;wb.active['A1'].number_format='0.00';wb.active['B1']='=A1*2';wb.active['A2']='Giữ chuỗi';wb.save(root/'source.xlsx')
            prs=Presentation();slide=prs.slides.add_slide(prs.slide_layouts[6]);shape=slide.shapes.add_textbox(PInches(1),PInches(1),PInches(5),PInches(1))
            shape.text='Slide cũ';slide.shapes.add_picture(str(image),PInches(1),PInches(2),width=PInches(2));prs.save(root/'source.pptx')
            for fmt,before,after,part in [('docx','Nội dung cũ','Nội dung mới','word/document.xml'),('xlsx','>25</td>','>31.5</td>','xl/worksheets/sheet1.xml'),('pptx','Slide cũ','Slide mới','ppt/slides/slide1.xml')]:
                with self.subTest(fmt=fmt):
                    source=root/('source.'+fmt);folder=root/(fmt+'-html');out=root/('edited.'+fmt);sha=digest(source)
                    def cmd(*args):return subprocess.run([sys.executable,str(ROOT/'html_studio.py'),*map(str,args)],capture_output=True,text=True)
                    result=cmd('export',source,folder);self.assertEqual(result.returncode,0,result.stderr)
                    html=folder/'index.html';raw=html.read_text(encoding='utf-8');self.assertIn(before,raw);html.write_text(raw.replace(before,after),encoding='utf-8')
                    result=cmd('apply',source,html,out);self.assertEqual(result.returncode,0,result.stderr)
                    self.assertEqual(digest(source),sha)
                    with zipfile.ZipFile(source) as a,zipfile.ZipFile(out) as b:
                        self.assertEqual(a.namelist(),b.namelist())
                        for name in a.namelist():
                            if name!=part:self.assertEqual(a.read(name),b.read(name),name)
                    previous=digest(out);self.assertNotEqual(cmd('apply',source,html,out).returncode,0);self.assertEqual(digest(out),previous)
                    self.assertNotEqual(cmd('apply',out,html,root/('stale.'+fmt)).returncode,0)
                    if fmt=='docx':
                        reopened=Document(out);self.assertEqual(reopened.paragraphs[0].text,'Nội dung mới');self.assertTrue(reopened.paragraphs[0].runs[0].bold)
                        self.assertEqual(len(reopened.inline_shapes),1);self.assertEqual(reopened.tables[0].cell(0,0).text,'Giữ bảng')
                        self.assertEqual((folder/'assets/image-0001.png').read_bytes(),image.read_bytes())
                    elif fmt=='xlsx':
                        reopened=load_workbook(out);self.assertEqual(reopened.active['A1'].value,31.5);self.assertEqual(reopened.active['A1'].number_format,'0.00');self.assertEqual(reopened.active['B1'].value,'=A1*2')
                    else:
                        reopened=Presentation(out);self.assertEqual(reopened.slides[0].shapes[0].text,'Slide mới');self.assertEqual(len(reopened.slides[0].shapes),2)
