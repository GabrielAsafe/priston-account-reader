import csv
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
import revalidate as r
from item_layout import decode_candidates

class RevalidationTests(unittest.TestCase):
    def inputs(self, directory):
        lines=[]
        for key in r.CAPTURES:
            content=key.encode();(directory/(key+'(1).pcapng')).write_bytes(content)
            lines.append(hashlib.sha256(content).hexdigest()+'  ./'+key+'.pcapng')
        manifest=directory/'SHA256SUMS.txt';manifest.write_text('\n'.join(lines));return manifest
    def test_renamed_files_and_hashes(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);files,sums=r.resolve_inputs(p,self.inputs(p));self.assertEqual(len(files),8);self.assertEqual(len(sums),8)
    def test_hash_failure(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);m=self.inputs(p);(p/'pcap(1).pcapng').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'SHA-256 mismatch'):r.resolve_inputs(p,m)
    def test_ambiguous_files(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);m=self.inputs(p);(p/'pcap.pcapng').write_bytes(b'pcap')
            with self.assertRaisesRegex(ValueError,'ambiguous'):r.resolve_inputs(p,m)
    def test_missing_file(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);m=self.inputs(p);(p/'pcap(1).pcapng').unlink()
            with self.assertRaisesRegex(ValueError,'missing'):r.resolve_inputs(p,m)
    def test_framing_and_truncation(self):
        b=struct.pack('<IIiii',20,0x48470081,0,3,8160)+struct.pack('<II',8,0x48470047)+b'abc'
        s=r.frame_summary(b);self.assertEqual(s['framed_bytes'],28);self.assertEqual(s['message_count'],2);self.assertEqual(s['record_fragment_headers'],[[0,3,8160]]);self.assertEqual(s['legacy_warehouse_code_count'],1)
    def test_rc300_tail_candidate_and_unknown(self):
        b=bytearray(548);struct.pack_into('<II2h2h',b,484,2,0,10,0,5,6);struct.pack_into('<I',b,500,123456)
        v=decode_candidates(b)['fields'];self.assertEqual(v['item_kind_code'],2);self.assertEqual(v['aging_num'],[10,0]);self.assertEqual(v['aging_count'],[5,6]);self.assertNotIn('mix_type',v);self.assertNotIn('aging_protect',v)
    def test_packaged_actual_regression(self):
        if not (ROOT/'validation-v5/export/account.json').is_file(): self.skipTest("private historical fixture not installed")
        p=ROOT/'validation-v5';d=json.loads((p/'export/account.json').read_text());v=json.loads((p/'validation.json').read_text());self.assertEqual(d['schema_version'],'5.0');self.assertEqual(len(v['captures']),8);self.assertEqual(v['archived_field_matches'],3);self.assertTrue(v['all_archived_fields_match']);self.assertEqual(v['block_comparisons'][0]['identical_blocks_same_index'],103);self.assertTrue(v['block_comparisons'][0]['all_identical']);self.assertEqual([a['analysis'] for a in v['captures'][-2:]],['hash_only']*2)
        a,b=d['characters'];self.assertEqual([len(c['inventory']['items']) for c in (a,b)],[103,14]);i=a['inventory']['items'][101];self.assertEqual(i['name_candidate'],'Varinha Freyja');self.assertEqual(i['aging_mixing_candidate']['aging_num'],[10,0]);self.assertIsNone(i['aging']);self.assertIsNone(i['mixing']);self.assertEqual(a['inventory']['items'][6]['stats_candidate']['fields']['damage'],[85,104]);self.assertIsNone(a['warehouse']['items'])
        with (p/'export/item-stats.csv').open(encoding='utf-8-sig') as f: rows=list(csv.DictReader(f))
        self.assertEqual(len(rows),117);self.assertEqual([x['name_candidate'] for x in rows if x['aging_level_candidate']],['Varinha Freyja']);self.assertTrue(all(not x['mix_type'] for x in rows))
if __name__=='__main__':unittest.main()
