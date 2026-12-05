import tempfile, unittest, base64, sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Store, sheet_data
from test_native import archive
from native_preview import R
import sheet_index

class StyleTests(unittest.TestCase):
    def test_style_index_fallback_parity(self):
        with tempfile.TemporaryDirectory() as tmp:
            s=Store(tmp);ns='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
            data=archive({'xl/workbook.xml':f'<workbook xmlns="{ns}" xmlns:r="{R}"><sheets><sheet name="A" r:id="x"/></sheets></workbook>','xl/_rels/workbook.xml.rels':'<Relationships><Relationship Id="x" Target="worksheets/sheet1.xml"/></Relationships>','xl/worksheets/sheet1.xml':f'<worksheet xmlns="{ns}"><sheetData><row r="1"><c r="A1" s="1"><v>25</v></c></row></sheetData></worksheet>','xl/styles.xml':f'<styleSheet xmlns="{ns}"><fonts><font/><font><b/><color rgb="FF112233"/></font></fonts><fills><fill/><fill><patternFill patternType="solid"><fgColor rgb="FFABCDEF"/></patternFill></fill></fills><cellXfs><xf/><xf fontId="1" fillId="1" numFmtId="2"><alignment horizontal="right"/></xf></cellXfs></styleSheet>'})
            def upload():
                k=s.begin('a.xlsx',len(data))['id'];s.chunk(k,0,base64.b64encode(data).decode());s.finish(k);return k
            a=upload();indexed=s.sheet(a,0,1,10,1,3);self.assertEqual(indexed['rows']['1']['1']['style'],1)
            self.assertEqual(indexed['styles']['1'],{'b':True,'color':'#112233','fill':'#ABCDEF','align':'right','format':'Excel format #2'})
            with patch.object(sheet_index,'MAX_CELLS',0):
                b=upload();fallback=s.sheet(b,0,1,10,1,3)
            self.assertEqual(indexed,fallback)
