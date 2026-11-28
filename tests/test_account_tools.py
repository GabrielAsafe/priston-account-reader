import sys, unittest, json, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'integrations/etervale'))
from account import encode, verify
from login_debug import patched, CHANGES
sys.path.insert(0,str(ROOT/'src'))
from universal import build

class LocalToolsTests(unittest.TestCase):
    def test_hash(self):
        value=encode('Synthetic1234')
        self.assertTrue(verify('Synthetic1234',value))
        self.assertFalse(verify('wrong',value))
        self.assertNotEqual(value,encode('Synthetic1234'))
    def test_debug_guard(self):
        s='\n'.join(x[0] for x in CHANGES)
        self.assertIn('LOGIN DEBUG',patched(s))
        with self.assertRaises(ValueError): patched('unexpected')
    def test_universal_synthetic(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'backup.json'
            item={'record_index':0,'name_candidate':'Demo','code_candidate':'0x01042A00','aging':10}
            p.write_text(json.dumps({'characters':[{'name':'DemoMage','job_code':7,'level':122,'gold':1,'inventory':{'record_count':1,'items':[item]}}]}))
            d=build(p,['DemoMage']);self.assertEqual(d['characters'][0]['items'][0]['legacyKey'],'WM126');self.assertTrue(d['characters'][0]['items'][0]['agingConfirmed']);self.assertFalse(d['completeAccount'])
