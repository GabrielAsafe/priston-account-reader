import copy
import hashlib
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'integrations/etervale'))
import prepare_approvals as prepare
import review_pending as review
import verify_import as verify
import install

class SpecializationTests(unittest.TestCase):
    def row(self,ident,status='direct_visual',previous=None):
        return {'id':ident,'source_code':'0x12340000','blocked_source':False,
                'candidate':{'code':'OS101','variant':0},'current_override':previous or {},
                'suggestions':[{'key':'OS101','reason':'same legacy key and normalized catalog name'}],
                'specialization':{'mask':4,'status':status,'observed_class':3 if status=='direct_visual' else None,
                                  'class_candidate':3,'conflicting_classes':[]}}
    def report(self,rows):
        return {'schema':'etervale.pending-review/1','mask_evidence':{'4':[3]},'records':rows}
    def test_direct_only_and_opt_in(self):
        a=self.row('Hero:0');b=self.row('Hero:1','mask_candidate_only',{'key':'OS101','specClass':0});c=self.row('Hero:2','mask_candidate_only')
        r=self.report([a,b,c]);self.assertEqual([x['id'] for x in prepare.proposals(r)],['Hero:0'])
        self.assertEqual([x['id'] for x in prepare.proposals(r,True)],['Hero:0','Hero:1'])
    def test_no_silent_identity_approval(self):
        row=self.row('Hero:0');row['suggestions']=[{'key':'OS101','reason':'historical bilingual candidate'}]
        self.assertEqual(prepare.proposals(self.report([row])),[])
        row['current_override']={'key':'OS101'};self.assertEqual(len(prepare.proposals(self.report([row]))),1)
        row['blocked_source']=True;self.assertEqual(prepare.proposals(self.report([row])),[])
    def test_conflict_and_stale(self):
        row=self.row('Hero:0');row['specialization']['conflicting_classes']=[3,5]
        self.assertEqual(prepare.proposals(self.report([row])),[])
        row=self.row('Hero:0');approvals=prepare.proposals(self.report([row]))
        b={'characters':[{'items':[{'id':'Hero:0','code':'0x12340000','specMask':4}]}]}
        catalog=[{'code':'OS101','variant':0}]
        self.assertEqual(review.approve(b,catalog,{},approvals)['Hero:0']['specClass'],3)
        with self.assertRaisesRegex(ValueError,'stale'):review.approve(b,catalog,{'Hero:0':{'key':'OS101','aging':1}},approvals)
    def test_native_mask_audit(self):
        with tempfile.TemporaryDirectory() as t:
            db=Path(t)/'audit.db';c=sqlite3.connect(db)
            c.executescript('CREATE TABLE accounts(id,user_id,gm_level,is_blocked);CREATE TABLE characters(account_id,name,level,tier,stat_points,money,life,mana,stamina,inventory,equipment,skills);CREATE TABLE warehouses(account_id,money,items);INSERT INTO accounts VALUES(1,"demo",0,0);')
            item={'InstanceId':'synthetic','Code':verify.item_code('OS101'),'Count':1,'UpgradeLevel':0,'JobSpecMask':8}
            c.execute('INSERT INTO characters VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(1,'Hero',100,4,5,8,50,50,50,json.dumps({'Version':1,'Items':[item]}),'[]',json.dumps({'Points':1,'ElitePoints':2})));c.commit();c.close()
            char={'Name':'Hero','Level':100,'Tier':4,'StatPoints':5,'Money':8,'Life':50,'MaxLife':50,'Mana':50,'MaxMana':50,'Stamina':50,'MaxStamina':50,'CarriedWeight':10,'MaxWeight':100,'SkillPoints':1,'EliteSkillPoints':2}
            report={'mode':'apply','reportVersion':2,'characters':[char],'warehouse':None,'decisions':[{'Status':'ready','Destination':'character','Id':'Hero:0','Key':'OS101','Aging':0,'Count':1,'JobSpecMask':8}]}
            self.assertTrue(verify.audit(db,'demo',report)['ok'])
            self.assertTrue(verify.audit(db,'demo',report)['specialization_checked'])
            report['decisions'][0]['JobSpecMask']=4
            self.assertFalse(verify.audit(db,'demo',report)['ok'])
            del report['decisions'][0]['JobSpecMask']
            with self.assertRaises(ValueError):verify.audit(db,'demo',report)
    def test_second_upgrade_retains_backups(self):
        with tempfile.TemporaryDirectory() as t:
            repo=Path(t);root=repo/'tools/PristonTale.DevAccounts';root.mkdir(parents=True)
            (root/'Program.cs').write_text(install.LINE);adapter=root/'UniversalImport.cs';adapter.write_bytes(b'v2')
            original=adapter.with_suffix('.cs.original');original.write_bytes(b'v1');new=repo/'new.cs';new.write_bytes(b'v3')
            digest=hashlib.sha256(b'v2').hexdigest()
            with patch.object(install,'PREVIOUS',{digest}):install.install(repo,new)
            self.assertEqual(original.read_bytes(),b'v1');self.assertEqual(adapter.with_name('UniversalImport.cs.'+digest+'.original').read_bytes(),b'v2')
            self.assertEqual(adapter.read_bytes(),b'v3')

if __name__=='__main__':unittest.main()
