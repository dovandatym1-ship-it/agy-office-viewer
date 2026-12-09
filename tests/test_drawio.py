import base64,tempfile,unittest,zlib,sys
from urllib.parse import quote
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Store,ViewerError,require
import drawio_preview as d

MODEL='<mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/><mxCell id="a" value="Tiếp nhận" vertex="1" parent="1" style="rounded=1;fillColor=#e1edff;"><mxGeometry x="10" y="20" width="120" height="60" as="geometry"/></mxCell><object id="b" label="&lt;b&gt;Xác minh&lt;/b&gt;&lt;script&gt;alert(1)&lt;/script&gt;"><mxCell vertex="1" parent="1" style="rhombus;"><mxGeometry x="200" y="20" width="100" height="80" as="geometry"/></mxCell></object><mxCell id="e" edge="1" source="a" target="b" parent="1" style="edgeStyle=orthogonalEdgeStyle;"><mxGeometry relative="1" as="geometry"/></mxCell></root></mxGraphModel>'
def compressed(xml):
    c=zlib.compressobj(wbits=-15)
    return base64.b64encode(c.compress(quote(xml,safe='').encode())+c.flush()).decode()

class DrawioTests(unittest.TestCase):
    def test_compressed_and_uncompressed(self):
        with tempfile.TemporaryDirectory() as tmp:
            s=Store(tmp);raw=('<mxfile><diagram name="BPMN">'+MODEL+'</diagram><diagram name="ERD">'+compressed(MODEL)+'</diagram></mxfile>').encode()
            k=s.begin('process.drawio',len(raw))['id'];s.chunk(k,0,base64.b64encode(raw).decode());m=s.finish(k)
            self.assertEqual(m['diagramPages'],['BPMN','ERD']);self.assertEqual(m['mode'],'diagram')
            a=s.diagram_page(k,0);self.assertEqual(a,s.diagram_page(k,1))
            self.assertEqual(len(a['nodes']),2);self.assertEqual(len(a['edges']),1)
            self.assertEqual(a['nodes'][1]['label'],'Xác minh');self.assertEqual(a['nodes'][1]['kind'],'diamond')
            with self.assertRaises(ViewerError):s.diagram_page(k,2)
    def test_nested_hidden_and_cycle(self):
        raw='<mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/><mxCell id="lane" vertex="1" parent="1" style="swimlane;"><mxGeometry x="100" y="200" width="300" height="200"/></mxCell><mxCell id="n" vertex="1" parent="lane"><mxGeometry x="20" y="40" width="30" height="30"/></mxCell><mxCell id="hidden" parent="1" visible="0"/><mxCell id="h" vertex="1" parent="hidden"><mxGeometry width="100" height="100"/></mxCell></root></mxGraphModel>'
        a=d.scene(d.xml(raw.encode(),require),require);self.assertEqual([n['id'] for n in a['nodes']],['lane','n']);self.assertEqual(a['nodes'][1]['x'],120);self.assertEqual(a['nodes'][1]['y'],240)
        with self.assertRaises(ViewerError):d.scene(d.xml(raw.replace('parent="lane"','parent="n"').encode(),require),require)
    def test_bad_xml_and_compression(self):
        with self.assertRaises(ViewerError):d.xml(b'<!DOCTYPE x><mxGraphModel/>',require)
        with self.assertRaises(ViewerError):d.decode(d.xml(('<diagram>'+compressed('a'*(d.MAX_PAGE+1))+'</diagram>').encode(),require),require)
    def test_native_registration(self):
        from server import TOOLS
        entry=next(x for x in TOOLS if x['name']=='view_file')['_meta']['com.google.antigravity/ui']['entrypoints'][0]
        self.assertIn('.drawio',entry['extensions']);self.assertIn('.dio',entry['extensions']);self.assertNotIn('.xml',entry['extensions'])

    def test_editor_snapshot_validation_and_copy(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp:
            s=Store(tmp);out=Path(tmp)/'out';out.mkdir();s.workspace=str(out)
            def add(raw):
                k=s.begin('test.drawio',len(raw))['id']
                s.chunk(k,0,base64.b64encode(raw).decode());s.finish(k)
                return k
            raw=MODEL.encode();edited=MODEL.replace('Tiếp nhận','Updated').encode()
            k=add(raw);c=add(edited)
            part=s.diagram_source(k,0)
            self.assertEqual(base64.b64decode(part['data']),raw)
            revision=s.diagram_validate(k)['revision']
            self.assertEqual(revision,hashlib.sha256(raw).hexdigest())
            with self.assertRaises(ViewerError):s.diagram_copy(k,c,'stale','new.drawio')
            s.diagram_copy(k,c,revision,'new.drawio')
            self.assertEqual((out/'new.drawio').read_bytes(),edited)
            self.assertEqual(s.get(k)['path'].read_bytes(),raw)
            with self.assertRaises(FileExistsError):s.diagram_copy(k,c,revision,'new.drawio')
            bad=add(b'<mxGraphModel/>')
            with self.assertRaises(ViewerError):s.diagram_validate(bad)

    def test_editor_csp_is_opt_in(self):
        from unittest.mock import patch
        from server import dispatch,URI
        with tempfile.TemporaryDirectory() as tmp:
            s=Store(tmp)
            with patch.dict('os.environ',{'AGY_DRAWIO_LOCAL':'0'}):
                self.assertIsNone(s.limits()['drawioOrigin'])
                self.assertEqual(dispatch(s,'resources/read',{'uri':URI})['contents'][0]['_meta'],{})
            with patch.dict('os.environ',{'AGY_DRAWIO_LOCAL':'1'}):
                self.assertEqual(s.limits()['drawioOrigin'],'http://localhost:8787')
                self.assertEqual(dispatch(s,'resources/read',{'uri':URI})['contents'][0]['_meta']['ui']['csp']['frameDomains'],['http://localhost:8787'])
