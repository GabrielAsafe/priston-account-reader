import copy
import hashlib
import json
from pathlib import Path
import sqlite3
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'integrations/etervale')]
import review_pending as review
import observations
import coverage
import verify_import as verify

class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.i={'id':'Hero:0','code':'0x01042B00','legacyKey':'WM127','name':'Cajado Negro','specMask':4,'source':{}}
        self.b={'schema':'priston.universal/1','characters':[{'name':'Hero','items':[self.i]}],'warehouse':None}
        self.catalog=[{'code':'WM127','variant':0,'names':{'en':'Astral Staff'}}]
    def test_alias_is_not_approval(self):
        r=review.propose(self.b,self.catalog,{})
        self.assertEqual(r['records'][0]['suggestions'][0]['key'],'WM127');self.assertEqual(r['records'][0]['specialization']['status'],'unknown')
        self.assertEqual(r['records'][0]['current_override'],{})
    def test_spec_observation_scoped(self):
        e=[{'id':'Hero:0','code':self.i['code'],'mask':4,'label':'Mago','reference':'photo'}]
        r=review.propose(self.b,self.catalog,{},e)
        self.assertEqual(r['records'][0]['specialization']['observed_class'],7)
        self.assertEqual(r['mask_evidence'],{'4':[7]})
        e[0]['mask']=3
        with self.assertRaises(ValueError):review.propose(self.b,self.catalog,{},e)
    def test_conflicting_masks(self):
        self.i['source']['visual_validation']={'specialization_label_observed':'Mago'}
        i=copy.deepcopy(self.i);i['id']='Hero:1';i['source']['visual_validation']['specialization_label_observed']='Pike';self.b['characters'][0]['items'].append(i)
        r=review.propose(self.b,self.catalog,{})
        self.assertEqual(r['mask_evidence'],{'4':[4,7]});self.assertIsNone(r['records'][0]['specialization']['class_candidate'])
    def test_approval_explicit_and_inherits(self):
        a={'id':'Hero:0','source_code':self.i['code'],'mask':4,'reason':'reviewed','mapping':{'specClass':7}}
        before={self.i['code']:{'key':'WM127','aging':2}}
        r=review.approve(self.b,self.catalog,before,[a]);self.assertEqual(r['Hero:0'],{'key':'WM127','aging':2,'specClass':7});self.assertNotIn('Hero:0',before)
        self.i['partial']=True
        with self.assertRaises(ValueError):review.approve(self.b,self.catalog,before,[a])
    def test_visual_observations(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);(root/'photo.jpg').write_bytes(b'synthetic evidence')
            p={'photo':'photo.jpg','sha256':hashlib.sha256(b'synthetic evidence').hexdigest(),'start_index':0,'displayed_total':2,'capacity':800,'items':[{'name':'Example','quantity':1}]}
            m={'schema':'priston.visual-pages/1','snapshot':'s1','kind':'distributor','character':'Hero','total':2,'capacity':800,'pages':[p]}
            r,v=observations.attach(self.b,m,root);self.assertEqual(v['missing_entries'],1);self.assertNotIn('distributorObservations',self.b['characters'][0]);self.assertEqual(r['characters'][0]['distributorObservations'][0]['status'],'partial_visual')
            m['kind']='warehouse';self.b['warehouse']={'complete':False,'gold':None,'items':[]};r,v=observations.attach(self.b,m,root);self.assertFalse(r['warehouse']['complete']);self.assertIsNone(r['warehouse']['gold'])
            p['sha256']='bad'
            with self.assertRaises(ValueError):observations.attach(self.b,m,root)
    def test_coverage_no_payload_export(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'game.pcapng';p.touch();frame=struct.pack('<II',8,0x90010F5F)
            with patch.object(coverage.reader,'incoming',return_value={1:[]}),patch.object(coverage.reader,'reassemble',return_value=(frame,0)):
                r=coverage.inspect([p],'192.0.2.1')
            self.assertEqual(r['captures'][0]['streams'][0]['frame_count'],1);self.assertEqual(r['captures'][0]['streams'][0]['warehouse_observations'],[])
    def test_verify_fresh_db(self):
        with tempfile.TemporaryDirectory() as t:
            db=Path(t)/'test.db'; c=sqlite3.connect(db)
            c.executescript('CREATE TABLE accounts(id,user_id,gm_level,is_blocked);CREATE TABLE characters(account_id,name,level,tier,stat_points,money,life,mana,stamina,inventory,equipment,skills);CREATE TABLE warehouses(account_id,money,items);INSERT INTO accounts VALUES(1,"demo",0,0);')
            item={'InstanceId':'synthetic','Code':verify.item_code('WM127'),'Count':1,'UpgradeLevel':10}
            c.execute('INSERT INTO characters VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(1,'Hero',122,4,605,8,50,50,50,json.dumps({'Version':1,'Items':[item]}),'[]',json.dumps({'Points':57,'ElitePoints':32})));c.commit();c.close()
            char={'Name':'Hero','Level':122,'Tier':4,'StatPoints':605,'Money':8,'Life':50,'MaxLife':50,'Mana':50,'MaxMana':50,'Stamina':50,'MaxStamina':50,'CarriedWeight':10,'MaxWeight':100,'SkillPoints':57,'EliteSkillPoints':32}
            report={'mode':'apply','characters':[char],'warehouse':None,'decisions':[{'Status':'ready','Destination':'character','Id':'Hero:0','Key':'WM127','Aging':10,'Count':1}]}
            self.assertTrue(verify.audit(db,'demo',verify.report_from_log('log\n'+json.dumps(report)+'\nImported into staging database only; account has normal player permissions.'))['ok'])
            report['decisions'][0]['Aging']=9;self.assertFalse(verify.audit(db,'demo',report)['ok'])
            char['CarriedWeight']=101;self.assertIn('Hero: invalid reported weight/vitals',verify.audit(db,'demo',report)['errors'])
if __name__=='__main__':unittest.main()
