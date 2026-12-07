import base64,os,tempfile,unittest,sys,random,struct,zlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Store,ViewerError,MAX_FILE,MAX_CHUNK
from native_preview import W,A,R,WP
from test_native import archive
from test_rich import png

def realistic_png():
    width,height=512,512
    rng=random.Random(42)
    raw=b''.join(b'\0'+rng.randbytes(width*3) for _ in range(height))
    def chunk(kind,data):return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data))
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',width,height,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(raw))+chunk(b'IEND',b'')

class WorkspaceImageTests(unittest.TestCase):
    def test_workspace(self):
        with tempfile.TemporaryDirectory() as tmp,tempfile.TemporaryDirectory() as work:
            root=Path(work);s=Store(tmp);s.workspace=work
            (root/'good.txt').write_text('hello')
            r=s.open_workspace('good.txt');self.assertEqual(s.text(r['id'])['text'],'hello')
            large=root/'large.txt'
            with large.open('wb') as out:out.write(b'hello');out.truncate(12*1024*1024)
            snapshot=s.open_workspace('large.txt');self.assertEqual(s.get(snapshot['id'])['size'],12*1024*1024)
            self.assertIsNone(snapshot['revision']);self.assertEqual(s.get(snapshot['id'])['path'].stat().st_size,large.stat().st_size)
            (root/'link.txt').symlink_to(root/'good.txt')
            for name in ('../good.txt','/etc/passwd','link.txt'):
                with self.assertRaises((ViewerError,OSError)):s.open_workspace(name)
            s.workspace=None
            with self.assertRaises(ViewerError):s.open_workspace('good.txt')
    def test_large_image_and_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            s=Store(tmp)
            image=realistic_png();self.assertGreater(len(image),384*1024)
            drawing='<w:drawing><wp:inline><wp:extent cx="952500" cy="952500"/><wp:docPr id="1" descr="Workflow"/><a:blip r:embed="im"/></wp:inline></w:drawing>'
            raw=archive({'word/document.xml':f'<w:document xmlns:w="{W}" xmlns:a="{A}" xmlns:r="{R}" xmlns:wp="{WP}"><w:body><w:p><w:r><w:t>Before</w:t>{drawing}<w:t>After</w:t></w:r></w:p><w:tbl><w:tr><w:tc><w:p><w:r>{drawing}</w:r></w:p></w:tc></w:tr></w:tbl></w:body></w:document>','word/_rels/document.xml.rels':f'<Relationships><Relationship Id="im" Type="{R}/image" Target="media/a.png"/></Relationships>','word/media/a.png':image})
            k=s.begin('image.docx',len(raw))['id']
            for i in range(0,len(raw),MAX_CHUNK):s.chunk(k,i,base64.b64encode(raw[i:i+MAX_CHUNK]).decode())
            s.finish(k);blocks=s.word_flow(k,0)['blocks']
            self.assertEqual([b['kind'] for b in blocks],['paragraph','image','paragraph','table'])
            self.assertEqual(blocks[1]['alt'],'Workflow');self.assertEqual(blocks[1]['displayWidth'],100)
            self.assertEqual(blocks[3]['cellImages'][0][0][0]['asset'],'word/media/a.png')
            self.assertEqual(s.word_find(k,'After')['hits'][0]['offset'],2)
            p=blocks[1]['asset'];info=s.image_info(k,p);self.assertEqual(info['size'],len(image))
            data=bytearray();offset=0
            while offset<len(image):
                r=s.image_chunk(k,p,offset);data.extend(base64.b64decode(r['data']));offset=r['offset']
            self.assertEqual(bytes(data),image)
            with self.assertRaises(ViewerError):s.image_info(k,'word/document.xml')
            with self.assertRaises(ViewerError):s.asset(k,p)
    def test_limits(self):
        with tempfile.TemporaryDirectory() as tmp:
            s=Store(tmp);self.assertEqual(s.limits()['maxFile'],250*1024*1024)
            self.assertEqual(s.limits()['hostFileLimit'],10*1024*1024)
            with self.assertRaises(ViewerError):s.begin('a.pdf',MAX_FILE+1)
