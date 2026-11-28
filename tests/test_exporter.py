import csv
import json
import math
import struct
import sys
import tempfile
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
import exporter as e
import reader
from item_layout import decode_candidates
from visual_pages import merge_pages

class ExportTests(unittest.TestCase):
    def setUp(self):
        if not (ROOT/'results/personagens-recuperadas.json').is_file(): self.skipTest("private historical fixture not installed")
        self.backup=ROOT/'results/personagens-recuperadas.json'
        self.captures=[ROOT/'results'/f'{n}.json' for n in ('completa1','entrarnomundo','original','abrirWarehouse','abrirMochilaQuestsStatus','distribuidor')]
        self.data=e.import_session(self.backup,self.captures)
        self.a,self.b=self.data['characters']
    def test_count_and_sources(self):
        self.assertEqual([c['inventory']['record_count'] for c in (self.a,self.b)],[103,14])
        self.assertEqual([len(c['sources']) for c in (self.a,self.b)],[3,2])
        self.assertEqual(sum(len(o['matches']) for o in self.data['observations']),3)
        self.assertTrue(all(m['matches_archived_fields'] for o in self.data['observations'] for m in o['matches']))
    def test_unknown_not_zero(self):
        self.assertFalse(self.data['complete_account']);self.assertFalse(self.data['playable_save'])
        for c in (self.a,self.b):
            self.assertEqual(c['record']['missing_tail_bytes'],64)
            self.assertIsNone(c['warehouse']['items'])
            for i in c['inventory']['items']:
                for k in ('quantity','aging','mixing','stats_candidate'):self.assertIsNone(i[k])
    def test_slots_and_duplicate(self):
        items=self.a['inventory']['items']
        self.assertEqual(items[6]['slot_candidate'],'right_hand')
        self.assertEqual(items[8]['slot_candidate'],'left_hand');self.assertTrue(items[8]['possible_two_hand_mirror'])
        self.assertEqual(items[18]['slot_candidate'],'potion_1')
        self.assertEqual(items[101]['group'],'secondary')
        self.assertEqual(len(self.a['inventory']['positioned_records_candidate']),12)
        self.assertEqual(len(self.b['inventory']['positioned_records_candidate']),4)
        self.assertEqual(items[18]['potion_count_raw_candidate'],66)
    def test_skill_and_quest(self):
        self.assertEqual(self.a['skills']['confidence'],'user_confirmed_levels')
        self.assertEqual(len(self.a['skills']['entries']),20)
        self.assertEqual(self.b['skills']['confidence'],'candidate')
        self.assertEqual([i['code'] for i in self.a['quests']['history']],[3,4,5,7,40,8,9])
        self.assertIsNone(self.a['quests']['progress'])
    def test_distributor(self):
        d=self.a['distributor'];self.assertEqual(d['missing_entries'],42)
        self.assertEqual([x['quantity'] for x in d['entries']],[5,6,2,3,1,2])
        self.assertEqual(d['entries'][0]['expires_in_days_at_capture'],35)
        self.assertIsNone(d['entries'][-1]['expires_in_days_at_capture'])
        self.assertEqual(self.b['distributor']['status'],'unknown')
    def test_no_overwrite_and_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'export';e.write_export(self.data,p)
            with (p/'inventory.csv').open(encoding='utf-8-sig') as f:self.assertEqual(len(list(csv.DictReader(f))),117)
            with (p/'distributor.csv').open(encoding='utf-8-sig') as f:self.assertEqual(len(list(csv.DictReader(f))),6)
            with self.assertRaises(FileExistsError):e.write_export(self.data,p)
    def test_conflicting_observation_does_not_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'different.json';d=e.load(self.captures[0]);d['characters'][0]['gold']=1;p.write_text(json.dumps(d))
            result=e.import_session(self.backup,[p]);self.assertFalse(result['observations'][0]['matches'][0]['matches_archived_fields']);self.assertEqual(result['characters'][0]['gold'],8000000)
    def test_bad_counts(self):
        c=e.load(self.backup)['characters'][0];c['inventory']['record_count']+=1
        with self.assertRaises(ValueError):e.normalize(c,[])
    def test_enrichment(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'new.json';d=e.load(self.captures[0]);d['characters'][0]['inventory']['items'][0]['stats_candidate']=decode_candidates(bytes(548));p.write_text(json.dumps(d))
            c=e.import_session(self.backup,[p])['characters'][0];self.assertEqual(c['inventory']['items'][0]['stats_candidate']['confidence'],'candidate');self.assertIsNone(c['inventory']['items'][0]['aging'])

class LayoutTests(unittest.TestCase):
    def test_offsets(self):
        r=bytearray(548);struct.pack_into('<2h',r,36,22,50);struct.pack_into('<2h',r,116,99,200);struct.pack_into('<f',r,136,12.5);struct.pack_into('<i',r,184,100)
        d=decode_candidates(r);self.assertEqual(d['fields']['durability'],[22,50]);self.assertEqual(d['fields']['damage'],[99,200]);self.assertEqual(d['fields']['absorption'],12.5);self.assertEqual(d['fields']['required_level'],100);self.assertEqual(d['fields']['aging_num'],[0,0]);self.assertNotIn('mix_type',d['fields']);self.assertNotIn('aging_protect',d['fields'])
    def test_summit_tail(self):
        r=bytearray(556);struct.pack_into('<2h',r,492,12,13);struct.pack_into('<i',r,552,2)
        d=decode_candidates(r);self.assertEqual(d['fields']['aging_num'],[12,13]);self.assertEqual(d['fields']['mix_type'],2)
    def test_nonfinite(self):
        r=bytearray(548);struct.pack_into('<f',r,136,math.nan);d=decode_candidates(r)
        self.assertIsNone(d['fields']['absorption']);self.assertIn('absorption',d['nonfinite_fields'])
    def test_bad_size(self):
        with self.assertRaises(ValueError):decode_candidates(bytes(547))
    def test_reader_integration(self):
        r=bytearray(548);struct.pack_into('<i',r,140,456);encoded=b''.join(bytes([len(r[i:i+127])])+r[i:i+127] for i in range(0,len(r),127));block=struct.pack('<I',4+len(encoded))+encoded;b=struct.pack('<4i',0,1,1,len(block))+block
        inv=reader.inventory(b,0,len(b),548);self.assertEqual(inv['items'][0]['stats_candidate']['fields']['defense'],456)

class VisualTests(unittest.TestCase):
    def page(self,start,rows):return {'start_index':start,'displayed_total':3,'capacity':800,'items':rows}
    def item(self,name='x',exp=None):return {'name':name,'quantity':1,'expires_in_days_at_capture':exp}
    def test_overlap_and_legitimate_duplicates(self):
        a=self.page(0,[self.item(),self.item()]);b=self.page(1,[self.item(exp=35),self.item('y')]);d=merge_pages([a,b],3,800)
        self.assertEqual(d['status'],'complete_visual');self.assertEqual(len(d['entries']),3);self.assertEqual(d['entries'][1]['expires_in_days_at_capture'],35)
    def test_conflict(self):
        with self.assertRaises(ValueError):merge_pages([self.page(0,[self.item()]),self.page(0,[self.item('other')])],3,800)
    def test_gap(self):
        d=merge_pages([self.page(2,[self.item()])],3,800);self.assertEqual(d['missing_entries'],2);self.assertEqual(d['entries'][0]['entry_index'],2)
    def test_invalid_range(self):
        with self.assertRaises(ValueError):merge_pages([self.page(3,[self.item()])],3,800)
if __name__=='__main__':unittest.main()
