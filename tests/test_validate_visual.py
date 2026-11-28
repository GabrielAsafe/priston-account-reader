import copy, json, struct, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
import validate_visual as v
from item_layout import decode_candidates

class VisualEquipmentTests(unittest.TestCase):
    def setUp(self):
        if not (ROOT/'evidence/visual-v6/observations.json').is_file(): self.skipTest("private historical fixture not installed")
        self.data=json.loads((ROOT/'validation-v6/account.json').read_text())
        self.evidence=ROOT/'evidence/visual-v6/observations.json'
    def test_real_evidence(self):
        r=v.compare(self.data,self.evidence)
        self.assertEqual((r['items_matched'],r['checks_matched'],r['checks_total']),(6,79,79))
        self.assertEqual(sum(c['inventory']['record_count'] for c in self.data['characters']),117)
    def test_spec_offsets(self):
        b=bytearray(548);struct.pack_into('<Ifi',b,260,0x40000,1.66,45);struct.pack_into('<f',b,344,3.77)
        d=decode_candidates(b)['fields'];self.assertEqual(d['spec_job_mask_raw'],0x40000);self.assertEqual(d['spec_defense'],45);self.assertAlmostEqual(d['spec_absorption'],1.66,5);self.assertAlmostEqual(d['spec_mana_regen'],3.77,5)
    def test_display_truncation(self):
        for field,raw,want in [('spec_absorption',1.65999997,1.6),('spec_mana_regen',2.99,2.9),('spec_magic_bonus',16.69,16),('spec_movement_speed',1.35,1.3),('spec_absorption',1.0,1.0)]:
            self.assertEqual(v.display_value(field,raw),want)
    def test_disagreement_not_overwritten(self):
        item=self.data['characters'][0]['inventory']['items'][5];item['stats_candidate']['fields']['defense']=402
        r=v.compare(self.data,self.evidence);self.assertEqual(r['checks_matched'],78);self.assertEqual(r['items_matched'],5);self.assertEqual(item['stats_candidate']['fields']['defense'],402)
    def test_unknown_aging_and_mixing(self):
        for c in self.data['characters']:
            for i in c['inventory']['items']:
                self.assertIsNone(i['aging']);self.assertIsNone(i['mixing'])
        self.assertNotIn('visual_validation',self.data['characters'][0]['inventory']['items'][101])
    def test_identity_mismatch(self):
        self.data['characters'][0]['inventory']['items'][5]['name_candidate']='Wrong'
        with self.assertRaisesRegex(ValueError,'identity'):v.compare(self.data,self.evidence)
    def test_photo_hash(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);obs=json.loads(self.evidence.read_text());(p/'observations.json').write_text(json.dumps(obs));(p/obs[0]['photo']).write_bytes(b'wrong')
            with self.assertRaisesRegex(ValueError,'photo hash'):v.compare(self.data,p/'observations.json')
