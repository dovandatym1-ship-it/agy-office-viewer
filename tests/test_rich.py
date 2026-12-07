import base64, tempfile, unittest, struct, zlib, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Store, ViewerError, MAX_FILE
from native_preview import W,P,A,R
from test_native import archive

def png(w=1,h=1):
    def chunk(kind,data):return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data))
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(b'\0\0\0\0'))+chunk(b'IEND',b'')

class RichTests(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.s=Store(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def upload(self,name,raw):
        k=self.s.begin(name,len(raw))['id'];self.s.chunk(k,0,base64.b64encode(raw).decode());self.s.finish(k);return k
    def test_word_style_image_search(self):
        raw=archive({'word/document.xml':f'<w:document xmlns:w="{W}" xmlns:a="{A}" xmlns:r="{R}"><w:body><w:p><w:r><w:rPr><w:b/><w:color w:val="123456"/></w:rPr><w:t>Find me</w:t></w:r><w:r><w:drawing><a:blip r:embed="p"/></w:drawing></w:r></w:p></w:body></w:document>','word/_rels/document.xml.rels':f'<Relationships><Relationship Id="p" Type="{R}/image" Target="media/a.png"/></Relationships>','word/media/a.png':png()})
        k=self.upload('a.docx',raw)
        with self.assertRaises(ViewerError):self.s.asset(k,'word/media/a.png')
        b=self.s.native(k,0,0)['blocks'];self.assertTrue(b[0]['runs'][0]['b']);self.assertEqual(b[0]['runs'][0]['color'],'#123456');self.assertEqual(b[1]['kind'],'image')
        self.assertEqual(self.s.asset(k,b[1]['asset'])['mime'],'image/png')
        self.assertEqual(self.s.native_find(k,'find',0)['hits'][0]['section'],0)
        with self.assertRaises(ViewerError):self.s.asset(k,'word/document.xml')
    def test_external_and_large_image(self):
        raw=archive({'word/document.xml':f'<w:document xmlns:w="{W}" xmlns:a="{A}" xmlns:r="{R}"><w:body><w:p><w:r><a:blip r:embed="x"/><a:blip r:embed="y"/></w:r></w:p></w:body></w:document>','word/_rels/document.xml.rels':f'<Relationships><Relationship Id="x" Type="{R}/image" Target="https://example.com/a.png" TargetMode="External"/><Relationship Id="y" Type="{R}/image" Target="media/b.png"/></Relationships>','word/media/b.png':png(9000,9000)})
        k=self.upload('a.docx',raw);b=self.s.native(k,0,0)['blocks'];self.assertTrue(all(x['kind']=='paragraph' for x in b))
        with self.assertRaises(ViewerError):self.s.asset(k,'word/media/b.png')
    def test_ppt_image(self):
        raw=archive({'ppt/presentation.xml':f'<p:presentation xmlns:p="{P}" xmlns:r="{R}"><p:sldIdLst><p:sldId r:id="s"/></p:sldIdLst><p:sldSz cx="1000000" cy="500000"/></p:presentation>','ppt/_rels/presentation.xml.rels':f'<Relationships><Relationship Id="s" Type="{R}/slide" Target="slides/slide1.xml"/></Relationships>','ppt/slides/slide1.xml':f'<p:sld xmlns:p="{P}" xmlns:a="{A}" xmlns:r="{R}"><p:cSld><p:spTree><p:pic><p:blipFill><a:blip r:embed="im"/></p:blipFill><p:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="500000" cy="250000"/></a:xfrm></p:spPr></p:pic></p:spTree></p:cSld></p:sld>','ppt/slides/_rels/slide1.xml.rels':f'<Relationships><Relationship Id="im" Type="{R}/image" Target="../media/p.png"/></Relationships>','ppt/media/p.png':png()})
        k=self.upload('a.pptx',raw);item=self.s.native(k,0,0)['scene']['items'][0];self.assertEqual(item['w'],.5);self.assertEqual(self.s.asset(k,item['asset'])['width'],1)
    def test_budget(self):
        for i in range(2):self.s.begin(f'{i}.txt',MAX_FILE)
        self.s.begin('remaining.txt',12*1024*1024)
        with self.assertRaises(ViewerError):self.s.begin('extra.txt',1)
