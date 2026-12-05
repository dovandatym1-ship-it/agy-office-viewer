import tempfile, unittest, sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Store, require, ViewerError
import sheet_index as si
from test_native import archive
from native_preview import P,A,R
import base64

class IndexedTests(unittest.TestCase):
    def test_sparse_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'a.sqlite'
            si.create(p,[(1,1,'hi',None),(90,3,'2','1+1')],['A1:B1'],require)
            self.assertEqual(si.read(p,90,1,3,1)['rows']['90']['3']['formula'],'1+1')
            self.assertEqual(si.read(p,1,1,1,1)['maxRow'],90)
            with patch.object(si,'MAX_CELLS',1):
                with self.assertRaises(si.IndexTooLarge):si.create(p,[(1,1,'a',None),(2,1,'b',None)],[],require)
            self.assertFalse(p.exists())
    def test_xlsx_distinct_windows(self):
        with tempfile.TemporaryDirectory() as tmp:
            s=Store(tmp); ns='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
            data=archive({'xl/workbook.xml':f'<workbook xmlns="{ns}" xmlns:r="{R}"><sheets><sheet name="A" r:id="x"/></sheets></workbook>','xl/_rels/workbook.xml.rels':'<Relationships><Relationship Id="x" Target="worksheets/sheet1.xml"/></Relationships>','xl/worksheets/sheet1.xml':f'<worksheet xmlns="{ns}"><sheetData><row r="1"><c r="A1"><v>1</v></c></row><row r="100"><c r="A100"><v>2</v></c></row></sheetData></worksheet>'})
            k=s.begin('x.xlsx',len(data))['id'];s.chunk(k,0,base64.b64encode(data).decode());s.finish(k)
            self.assertEqual(s.sheet(k,0,1,1,1,1)['rows']['1']['1']['value'],'1')
            with patch('server.build_sheet_index',side_effect=AssertionError('rebuilt')):
                self.assertEqual(s.sheet(k,0,100,1,1,1)['rows']['100']['1']['value'],'2')
            p=s.get(k)['dir']/'sheet-index.sqlite';self.assertTrue(p.exists());s.close(k);self.assertFalse(p.exists())
    def test_scene(self):
        with tempfile.TemporaryDirectory() as tmp:
            s=Store(tmp)
            data=archive({'ppt/presentation.xml':f'<p:presentation xmlns:p="{P}" xmlns:r="{R}"><p:sldIdLst><p:sldId r:id="s"/></p:sldIdLst><p:sldSz cx="1000000" cy="500000"/></p:presentation>','ppt/_rels/presentation.xml.rels':f'<Relationships><Relationship Id="s" Type="{R}/slide" Target="slides/slide1.xml"/></Relationships>','ppt/slides/slide1.xml':f'<p:sld xmlns:p="{P}" xmlns:a="{A}"><p:cSld><p:spTree><p:sp><p:spPr><a:xfrm><a:off x="100000" y="50000"/><a:ext cx="300000" cy="100000"/></a:xfrm><a:solidFill><a:srgbClr val="ABCDEF"/></a:solidFill></p:spPr><p:txBody><a:p><a:r><a:t>Hello</a:t></a:r></a:p></p:txBody></p:sp><p:pic/></p:spTree></p:cSld></p:sld>'})
            k=s.begin('a.pptx',len(data))['id'];s.chunk(k,0,base64.b64encode(data).decode());s.finish(k)
            scene=s.native(k,0,0)['scene'];self.assertEqual(scene['aspect'],2);self.assertEqual(scene['items'][0]['x'],.1);self.assertEqual(scene['items'][0]['fill'],'#ABCDEF');self.assertEqual(scene['omitted'],1)
