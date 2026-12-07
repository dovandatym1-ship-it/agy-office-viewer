import base64,tempfile,unittest,sys,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Store,ViewerError
from native_preview import P,A,R
from test_native import archive

class OtherHTMLTests(unittest.TestCase):
    def roundtrip(self,name,raw,before,after,changed_part,untouched,expect):
        with tempfile.TemporaryDirectory() as tmp,tempfile.TemporaryDirectory() as work:
            s=Store(tmp);s.workspace=work;k=s.begin(name,len(raw))['id'];s.chunk(k,0,base64.b64encode(raw).decode());m=s.finish(k)
            s.export_html(k,'projection.zip')
            with zipfile.ZipFile(Path(work)/'projection.zip') as z:html=z.read('index.html')
            changed=html.replace(before,after)
            edits=s.html_changes(k,changed.decode())['changes'];self.assertEqual(len(edits),1)
            output='new'+Path(name).suffix
            s.save_word_copy(k,m['snapshotRevision'],edits,output)
            with zipfile.ZipFile(Path(work)/output) as z:
                self.assertIn(expect,z.read(changed_part))
                for p,v in untouched.items():self.assertEqual(z.read(p),v)
            self.assertEqual(s.get(k)['path'].read_bytes(),raw)
            with self.assertRaises(ViewerError):s.save_word_copy(k,'stale',edits,'stale'+Path(name).suffix)
    def test_xlsx(self):
        X='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
        parts={'[Content_Types].xml':'<Types/>','xl/workbook.xml':f'<workbook xmlns="{X}" xmlns:r="{R}"><sheets><sheet name="A" r:id="r"/></sheets></workbook>','xl/_rels/workbook.xml.rels':f'<Relationships><Relationship Id="r" Type="{R}/worksheet" Target="worksheets/sheet1.xml"/></Relationships>','xl/worksheets/sheet1.xml':f'<worksheet xmlns="{X}"><sheetData><row r="1"><c r="A1" s="1"><v>25</v></c><c r="B1"><f>A1*2</f><v>50</v></c></row></sheetData></worksheet>','xl/styles.xml':'<styles>unchanged</styles>'}
        self.roundtrip('a.xlsx',archive(parts),b'>25</td>',b'>31.5</td>','xl/worksheets/sheet1.xml',{'xl/styles.xml':b'<styles>unchanged</styles>'},b'<v>31.5</v></c><c r="B1"><f>A1*2</f><v>50</v>')
    def test_pptx(self):
        parts={'[Content_Types].xml':'<Types/>','ppt/presentation.xml':f'<p:presentation xmlns:p="{P}" xmlns:r="{R}"><p:sldIdLst><p:sldId r:id="r"/></p:sldIdLst></p:presentation>','ppt/_rels/presentation.xml.rels':f'<Relationships><Relationship Id="r" Type="{R}/slide" Target="slides/slide1.xml"/></Relationships>','ppt/slides/slide1.xml':f'<p:sld xmlns:p="{P}" xmlns:a="{A}"><p:sp><p:txBody><a:p><a:r><a:rPr b="1"/><a:t>Old text</a:t></a:r></a:p></p:txBody></p:sp></p:sld>','ppt/slideMasters/slideMaster1.xml':'<master>unchanged</master>'}
        self.roundtrip('a.pptx',archive(parts),b'>Old text</span>',b'>New text</span>','ppt/slides/slide1.xml',{'ppt/slideMasters/slideMaster1.xml':b'<master>unchanged</master>'},b'<a:rPr b="1"/><a:t>New text</a:t>')

    def test_workbook_protection(self):
        from server import safe_zip,xml,require
        from html_studio import project,digest
        X='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
        with tempfile.TemporaryDirectory() as tmp:
            for attrs,editable in [('',True),(' lockStructure="1"',False)]:
                raw=archive({'[Content_Types].xml':'<Types/>','xl/workbook.xml':f'<workbook xmlns="{X}" xmlns:r="{R}"><workbookProtection{attrs}/><sheets><sheet name="A" r:id="r"/></sheets></workbook>','xl/_rels/workbook.xml.rels':f'<Relationships><Relationship Id="r" Type="{R}/worksheet" Target="worksheets/sheet1.xml"/></Relationships>','xl/worksheets/sheet1.xml':f'<worksheet xmlns="{X}"><sheetData><row r="1"><c r="A1"><v>25</v></c></row></sheetData></worksheet>'})
                p=Path(tmp)/'a.xlsx';p.write_bytes(raw)
                with safe_zip(p) as z:_,mapping=project(z,'xlsx',digest(p),xml,require)
                self.assertEqual(bool(mapping['targets']),editable)
