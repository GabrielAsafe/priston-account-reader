import sys, struct, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import priston

class DiscoveryTests(unittest.TestCase):
    def test_fragment_autodetect(self):
        record=bytearray(8160)
        struct.pack_into('<II8s',record,0,8192,0x48470081,b'RC 3.00\0')
        record[16:20]=b'Hero'
        frame=struct.pack('<IIiii',8192,0x48470081,0,3,8160)+record+bytes(12)
        self.assertEqual(len(list(priston.reader.fragments(frame,None))),1)
        self.assertEqual(list(priston.reader.fragments(frame,{'other'})),[])
        record[16:48]=b'x'*32
        frame=frame[:20]+record+frame[-12:]
        self.assertEqual(list(priston.reader.fragments(frame,None)),[])
    def test_export_autodetect(self):
        if not (ROOT/'results/original.json').is_file(): self.skipTest("private historical fixture not installed")
        char=priston.exporter.load(ROOT/'results/original.json')['characters'][0]
        with tempfile.TemporaryDirectory() as tmp, patch.object(priston.reader,'capture',return_value={'characters':[char],'sha256':'a'*64}) as capture:
            out=Path(tmp)/'backup'
            data=priston.import_captures([Path('game.pcapng')],'192.0.2.10',None,out)
            self.assertEqual(data['characters'][0]['name'],char['name'])
            self.assertEqual(data['characters'][0]['inventory']['record_count'],14)
            capture.assert_called_once_with(Path('game.pcapng'),'192.0.2.10',None)
    def test_no_character(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(priston.reader,'capture',return_value={'characters':[],'sha256':'a'*64}):
            out=Path(tmp)/'backup'
            with self.assertRaisesRegex(ValueError,'nenhum registo'):
                priston.import_captures([Path('game.pcapng')],'192.0.2.10',None,out)
            self.assertFalse(out.exists())
