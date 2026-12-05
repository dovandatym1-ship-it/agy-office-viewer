"""Check actual PPTX package and optional rendered PDF; not visual design certification."""
import json,sys,zipfile,re,subprocess,tempfile,shutil
from pathlib import Path
import xml.etree.ElementTree as ET
P='{http://schemas.openxmlformats.org/presentationml/2006/main}'
A='{http://schemas.openxmlformats.org/drawingml/2006/main}'
C='{http://schemas.openxmlformats.org/drawingml/2006/chart}'
def main():
    p=Path(sys.argv[1]);spec=json.loads(Path(sys.argv[2]).read_text())
    with zipfile.ZipFile(p) as z:
        assert z.testzip() is None
        names=z.namelist()
        slides=sorted((n for n in names if re.fullmatch(r'ppt/slides/slide\d+\.xml',n)),key=lambda n:int(re.search(r'(\d+)\.xml',n)[1]))
        assert len(slides)==len(spec['slides']),(len(slides),len(spec['slides']))
        for filename,slide in zip(slides,spec['slides']):
            root=ET.fromstring(z.read(filename));text=' '.join(e.text or '' for e in root.iter(A+'t'))
            assert slide['title'] in text,(filename,slide['title'])
            if slide['type']=='chart':assert any(True for _ in root.iter(C+'chart')),'chart not native'
            if slide['type']=='table':assert any(True for _ in root.iter(A+'tbl')),'table not native'
            if slide['type']=='image':assert any(True for _ in root.iter(P+'pic')),'picture missing'
        assert any(n.startswith('ppt/notesSlides/notesSlide') and n.endswith('.xml') for n in names),'speaker notes missing'
    print('PPTX package verification PASS:',len(slides),'slides')
    if '--render' in sys.argv:
        soffice=shutil.which('soffice')
        assert soffice and shutil.which('pdfinfo') and shutil.which('pdftoppm'),'Install LibreOffice and Poppler'
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            subprocess.run([soffice,'-env:UserInstallation='+(root/'profile').as_uri(),'--headless','--convert-to','pdf','--outdir',tmp,str(p.resolve())],check=True,timeout=120)
            pdf=root/(p.stem+'.pdf')
            info=subprocess.check_output(['pdfinfo',str(pdf)],text=True)
            assert int(re.search(r'^Pages:\s+(\d+)',info,re.M)[1])==len(slides)
            output=Path('qa-output');output.mkdir(exist_ok=True)
            subprocess.run(['pdftoppm','-scale-to','1280','-png',str(pdf),str(output/'slide')],check=True,timeout=120)
            print('Rendered page count PASS. Review every PNG in qa-output/ visually.')
if __name__=='__main__':main()
