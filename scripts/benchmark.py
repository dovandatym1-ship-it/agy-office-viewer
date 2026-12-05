"""Reproducible synthetic navigation benchmark; not a macOS or real-host benchmark."""
import json, sys, tempfile, time, zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import build_sheet_index, sheet_data
from sheet_index import read

def main():
    with tempfile.TemporaryDirectory() as folder:
        base=Path(folder); path=base/'workbook.xlsx'; index=base/'sheet.sqlite'
        ns='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
        rel='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
        row_count=3000; col_count=10
        with zipfile.ZipFile(path,'w',compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr('xl/workbook.xml',f'<workbook xmlns="{ns}" xmlns:r="{rel}"><sheets><sheet name="Data" r:id="a"/></sheets></workbook>')
            z.writestr('xl/_rels/workbook.xml.rels','<Relationships><Relationship Id="a" Target="worksheets/sheet1.xml"/></Relationships>')
            rows=[]
            for r in range(1,row_count+1):
                cells=''.join(f'<c r="{chr(65+c)}{r}"><v>{r*10+c}</v></c>' for c in range(col_count))
                rows.append(f'<row r="{r}">{cells}</row>')
            z.writestr('xl/worksheets/sheet1.xml',f'<worksheet xmlns="{ns}"><sheetData>'+''.join(rows)+'</sheetData></worksheet>')
        windows=[1,200,400,600,800,1000,1200,1400,1600,1800,2000,2400]
        t=time.perf_counter()
        old=[sheet_data(path,0,r,30,1,10) for r in windows]
        old_ms=(time.perf_counter()-t)*1000
        t=time.perf_counter(); build_sheet_index(path,0,index)
        build_ms=(time.perf_counter()-t)*1000
        t=time.perf_counter(); new=[read(index,r,30,1,10) for r in windows]
        warm_ms=(time.perf_counter()-t)*1000
        assert old==new,'Indexed result mismatch'
        print('BENCHMARK '+json.dumps({'fixture_cells':row_count*col_count,'windows':len(windows),'legacy_total_ms':round(old_ms,2),'index_build_ms':round(build_ms,2),'indexed_queries_ms':round(warm_ms,2),'indexed_total_ms':round(build_ms+warm_ms,2),'index_bytes':index.stat().st_size,'results_equal':True},sort_keys=True))
if __name__=='__main__':main()
