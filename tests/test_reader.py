import sys,unittest,struct,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import reader as r
class Tests(unittest.TestCase):
 def test_reassembly(self):
  self.assertEqual(r.reassemble([(10,True,b''),(13,False,b'cd'),(11,False,b'abc')]),(b'abcd',1))
 def test_gap(self):
  with self.assertRaises(ValueError):r.reassemble([(0,False,b'a'),(2,False,b'b')])
 def test_conflict(self):
  with self.assertRaises(ValueError):r.reassemble([(0,False,b'abc'),(1,False,b'x')])
 def test_wrap(self):
  self.assertEqual(r.reassemble([(0xfffffffe,True,b''),(0xffffffff,False,b'ab'),(1,False,b'c')]),(b'abc',0))
 def test_compression(self):self.assertEqual(r.decompress(b'\x82\x03abc'),b'\0\0abc')
 def test_bad_compression(self):
  for b in (b'\x00',b'\x03a'):
   with self.assertRaises(ValueError):r.decompress(b)
 def test_roster(self):
  b=bytearray(400);b[:14]=b'PS_TAILID 1.10';b[16:20]=b'demo';b[48:52]=b'Hero';self.assertEqual(r.roster(b)['characters'],[{'slot':0,'name':'Hero'}])
 def test_bad_roster(self):
  with self.assertRaises(ValueError):r.roster(bytes(400))
 def test_rc150_candidate(self):
  b=bytearray(16384);struct.pack_into("<II8s",b,0,1796,4,b"RC 1.50\0");b[16:20]=b"Hero";struct.pack_into("<Ii5i",b,196,1,1,28,6,21,17,27);self.assertEqual(r.rc150(b)["inventory"]["record_count"],0)
 def test_stored_evidence(self):
  if not (Path(__file__).resolve().parents[1]/"results/completa1.json").is_file(): self.skipTest("private historical fixture not installed")
  root=Path(__file__).resolve().parents[1]/'results';a=json.loads((root/'completa1.json').read_text())['characters'][0];b=json.loads((root/'entrarnomundo.json').read_text())['characters'][0];c=json.loads((root/'original.json').read_text())['characters'][0]
  self.assertEqual(a,b);self.assertEqual(a['inventory']['record_count'],103);self.assertEqual(c['inventory']['record_count'],14);self.assertEqual(a['skills']['levels_candidate'],[10,1,10,1,10,1,1,3,10,1,10,1,1,1,1,10,6,1,1,10]);self.assertEqual(a['quests']['history_codes_candidate'],[3,4,5,7,40,8,9]);self.assertEqual(a['missing_tail_bytes'],64)
if __name__=='__main__':unittest.main()
