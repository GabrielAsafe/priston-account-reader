import json,sys,tempfile,unittest,csv
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
import validate_aging as v

class AgingTests(unittest.TestCase):
    def setUp(self):
        if not (ROOT/'evidence/visual-v7/observations.json').is_file(): self.skipTest("private historical fixture not installed")
        self.data=json.loads((ROOT/'validation-v6/account.json').read_text());self.evidence=ROOT/'evidence/visual-v7/observations.json';self.wand=self.data['characters'][0]['inventory']['items'][101]
    def test_all_real(self):
        r=v.compare(self.data,self.evidence);self.assertEqual((r['items_matched'],r['checks_matched'],r['checks_total'],r['aging_matched'],r['aging_total']),(8,105,105,1,1));self.assertEqual(self.wand['aging'],10)
    def test_wrong_level(self):
        self.wand['aging_mixing_candidate']['aging_num'][0]=9;r=v.compare(self.data,self.evidence);self.assertEqual(r['aging_matched'],0);self.assertIsNone(self.wand['aging'])
    def test_wrong_kind(self):
        self.wand['aging_mixing_candidate']['item_kind_code']=1;r=v.compare(self.data,self.evidence);self.assertEqual(r['aging_matched'],0);self.assertIsNone(self.wand['aging'])
    def test_identity_stats_conflict(self):
        self.wand['stats_candidate']['fields']['damage']=[74,91];r=v.compare(self.data,self.evidence);self.assertEqual(r['aging_matched'],0);self.assertIsNone(self.wand['aging'])
    def test_unknown_preserved(self):
        v.compare(self.data,self.evidence);items=[i for c in self.data['characters'] for i in c['inventory']['items']];self.assertEqual(len(items),117);self.assertEqual([i['name_candidate'] for i in items if i['aging'] is not None],['Varinha Freyja']);self.assertTrue(all(i['mixing'] is None for i in items))
    def test_cropped_field(self):
        r=v.compare(self.data,self.evidence);alma=r['items'][-1];self.assertIn('required_spirit',alma['unreadable_fields']);self.assertNotIn('required_spirit',[c['field'] for c in alma['checks']]);self.assertEqual(self.data['characters'][0]['inventory']['items'][102]['stats_candidate']['fields']['required_spirit'],187)
    def test_csv(self):
        r=v.compare(self.data,self.evidence)
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'export';v.write(self.data,r,p)
            with (p/'aging.csv').open(encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
            self.assertEqual(len(rows),117);self.assertEqual([(x['name'],x['aging_confirmed']) for x in rows if x['aging_confirmed']],[('Varinha Freyja','10')]);self.assertTrue(all(not x['mixing'] for x in rows))
    def test_no_stale_confirmation(self):
        v.compare(self.data,self.evidence);v.compare(self.data,ROOT/'evidence/visual-v6/observations.json');self.assertIsNone(self.wand['aging']);self.assertNotIn('aging_validation',self.wand)
