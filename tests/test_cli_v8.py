import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import priston

class CLITests(unittest.TestCase):
    def setUp(self):
        if not (ROOT/'results/completa1.json').is_file(): self.skipTest("private historical fixture not installed")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name)/'output'
        self.fixture = priston.exporter.load(ROOT/'results/completa1.json')['characters'][0]
        self.name = self.fixture['name']
    def test_new_capture(self):
        with patch.object(priston.reader, 'capture', return_value={'characters':[self.fixture], 'sha256':'a'*64}):
            d=priston.import_captures([Path('game.pcapng')], '192.0.2.10', [self.name], self.out)
        self.assertEqual(d['schema_version'],'8.0')
        self.assertEqual(d['characters'][0]['inventory']['record_count'],103)
        self.assertTrue(all(i['aging'] is None for i in d['characters'][0]['inventory']['items']))
        self.assertTrue((self.out/'item-stats.csv').exists())
    def test_missing_character(self):
        with patch.object(priston.reader, 'capture', return_value={'characters':[], 'sha256':'a'*64}):
            with self.assertRaises(ValueError):
                priston.import_captures([Path('game.pcapng')], '192.0.2.10', [self.name], self.out)
        self.assertFalse(self.out.exists())
    def test_login_not_opened(self):
        with patch.object(priston.reader, 'capture') as capture:
            with self.assertRaises(ValueError):
                priston.import_captures([Path('login1.pcapng')], '192.0.2.10', [self.name], self.out)
            capture.assert_not_called()
    def test_conflicting_sessions(self):
        a={'characters':[self.fixture], 'sha256':'a'*64}
        b={'characters':[{**self.fixture,'gold':1}], 'sha256':'b'*64}
        with patch.object(priston.reader, 'capture', side_effect=[a,b]):
            with self.assertRaises(ValueError):
                priston.import_captures([Path('a.pcapng'),Path('b.pcapng')], '192.0.2.10', [self.name], self.out)
        self.assertFalse(self.out.exists())
    def test_no_overwrite(self):
        self.out.mkdir()
        with patch.object(priston.reader, 'capture') as capture:
            with self.assertRaises(FileExistsError):
                priston.import_captures([Path('a.pcapng')], '192.0.2.10', [self.name], self.out)
            capture.assert_not_called()
