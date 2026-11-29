import copy
import hashlib
import tempfile
import unittest
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'integrations/etervale')]
from visual_pages import merge_stacks
from tooltip_evidence import match_tooltips
from observations import attach
from review_pending import review_distributor

class StackedEvidenceTests(unittest.TestCase):
    def page(self,start,items,visible=True):
        return {'start_index':start,'displayed_total':48 if visible else None,'capacity':800 if visible else None,'items':[{'name':n,'quantity':q} for n,q in items]}
    def test_counter_independent_and_overlap(self):
        pages=[self.page(0,[('Potion',40),('Gem',5)]),self.page(1,[('Gem',5),('Staff',1)],False)]
        r=merge_stacks(pages,48,800,expected_stacks=3,operator_confirmed_end=True)
        self.assertEqual((r['observed_stacks'],r['observed_units'],r['displayed_total'],r['missing_entries']),(3,46,48,0))
        self.assertEqual(r['status'],'complete_visual_operator_confirmed');self.assertFalse(r['binary_complete'])
    def test_gap_unknown_and_conflict(self):
        pages=[self.page(0,[('Gem',2)]),self.page(2,[('Gem',2)])]
        r=merge_stacks(pages,48,800,expected_stacks=3,operator_confirmed_end=True)
        self.assertEqual(r['missing_entries'],1);self.assertEqual(r['observed_stacks'],2);self.assertEqual(r['status'],'partial_visual')
        self.assertIsNone(merge_stacks(pages,48,800)['missing_entries'])
        with self.assertRaises(ValueError):merge_stacks(pages+[self.page(0,[('Gem',3)])],48,800)
    def test_tooltip_unique_and_ambiguous(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t); photo=root/'p.jpg';photo.write_bytes(b'synthetic')
            i={'id':'warehouse:0','code':'0x12340000','name':'Example','specMask':5,'source':{'stats_candidate':{'fields':{'life_regen':2.18,'required_level':50,'required_spirit':70}}}}
            b={'schema':'priston.universal/1','characters':[],'warehouse':{'items':[i]}}
            m={'schema':'priston.tooltip-fingerprints/1','observations':[{'photo':'p.jpg','sha256':hashlib.sha256(photo.read_bytes()).hexdigest(),'owner':'warehouse','name':'Example','label':'Mago','fields':{'life_regen':{'truncated_tenth':2.1},'required_level':50,'required_spirit':70}}]}
            evidence,d=match_tooltips(b,m,root);self.assertEqual(evidence[0]['mask'],5);self.assertEqual(d[0]['status'],'unique_match')
            b['warehouse']['items'].append({**i,'id':'warehouse:1'});evidence,d=match_tooltips(b,m,root);self.assertEqual(evidence,[]);self.assertEqual(d[0]['status'],'ambiguous')
            m['observations'][0]['sha256']='wrong'
            with self.assertRaises(ValueError):match_tooltips(b,m,root)
    def test_attach_v2_review_only(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);photo=root/'p.jpg';photo.write_bytes(b'test')
            page={**self.page(0,[('Gem',5)]),'photo':'p.jpg','sha256':hashlib.sha256(photo.read_bytes()).hexdigest()}
            backup={'schema':'priston.universal/1','characters':[{'name':'Hero','items':[]}],'warehouse':None}
            manifest={'schema':'priston.visual-pages/2','kind':'distributor','character':'Hero','snapshot':'snapshot','total':48,'capacity':800,'expected_stacks':1,'operator_confirmed_end':True,'pages':[page]}
            result,obs=attach(backup,manifest,root)
            rows=review_distributor(result,[{'code':'OS101','variant':0,'names':{'en':'Gem'}}]);self.assertEqual(rows[0]['suggestions'][0]['key'],'OS101');self.assertEqual(rows[0]['status'],'review_only_not_imported');self.assertEqual(result['characters'][0]['items'],[])

if __name__=='__main__':unittest.main()
