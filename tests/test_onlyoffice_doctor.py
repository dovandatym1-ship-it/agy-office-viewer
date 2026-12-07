import importlib.util,struct,tempfile,unittest,plistlib
from pathlib import Path
SPEC=importlib.util.spec_from_file_location('doctor',Path(__file__).resolve().parents[1]/'scripts/onlyoffice-doctor.py')
doctor=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(doctor)
class DoctorTests(unittest.TestCase):
    def test_missing(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertFalse(doctor.inspect(Path(d)/'missing.app')['present'])
    def test_inventory_and_architecture(self):
        with tempfile.TemporaryDirectory() as d:
            app=Path(d)/'ONLYOFFICE.app';c=app/'Contents';x=c/'Resources/converter/x2t';x.parent.mkdir(parents=True)
            x.write_bytes(b'\xcf\xfa\xed\xfe'+struct.pack('<I',0x0100000c));x.chmod(0o700)
            (c/'Info.plist').write_bytes(plistlib.dumps({'CFBundleShortVersionString':'9.4'}))
            for editor in ('word','cell','slide'):
                sdk=c/'Resources/sdkjs'/editor;sdk.mkdir(parents=True);(sdk/'sdk-all-min.js').write_text('fixture')
            api=c/'Resources/web-apps/apps/api/documents/api.js';api.parent.mkdir(parents=True);api.touch()
            r=doctor.inspect(app,machine='arm64');self.assertEqual(r['version'],'9.4')
            self.assertTrue(r['native_converter_candidate']);self.assertTrue(r['sdk_candidates'][0]['all_three'])
            self.assertFalse(r['editor_ready']);self.assertIn('AllFonts.js',r['missing_indicators'])
            self.assertFalse(doctor.inspect(app,machine='x86_64')['native_converter_candidate'])
    def test_fat_binary(self):
        with tempfile.TemporaryDirectory() as d:
            x=Path(d)/'binary';x.write_bytes(b'\xca\xfe\xba\xbe'+struct.pack('>I',2)+struct.pack('>IIIII',0x01000007,0,0,0,0)+struct.pack('>IIIII',0x0100000c,0,0,0,0))
            self.assertEqual(doctor.binary_arches(x),['arm64','x86_64'])
