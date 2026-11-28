import importlib.util, json, pathlib, sqlite3, sys, tempfile, unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from universal import build,legacy_key
spec=importlib.util.spec_from_file_location('stage',ROOT/'integrations/etervale/stage.py');stage=importlib.util.module_from_spec(spec);spec.loader.exec_module(stage)
class UniversalTests(unittest.TestCase):
    def historical(self, index=0):
        path=ROOT/"validation-v7/account.json"
        if not path.is_file(): self.skipTest("private historical fixture not installed")
        return json.loads(path.read_text())["characters"][index]["name"]
    def warehouse_fixture(self):
        path=ROOT/"validation-v10/warehouse.json"
        if not path.is_file(): self.skipTest("private warehouse fixture not installed")
        return path
    def test_legacy_ordinal(self):
        self.assertEqual(legacy_key('0x01042A00'),'WM126');self.assertEqual(legacy_key('0x02350D00'),'OS113');self.assertIsNone(legacy_key('0x08110800'));self.assertIsNone(legacy_key('0x02120100'));self.assertIsNone(legacy_key('0x01041A00'));self.assertIsNone(legacy_key('0x01040101'))
    def test_source_103(self):
        d=build(ROOT/'validation-v7/account.json',[self.historical(0)]);c=d['characters'][0]; self.assertEqual(len(c['items']),103);self.assertIsNone(d['warehouse']);self.assertEqual(c['level'],122);self.assertEqual(c['gold'],8000000);self.assertTrue(any(i['aging']==10 and i['agingConfirmed'] for i in c['items']));self.assertTrue(any(i['mirror'] for i in c['items']));self.assertEqual(len(c['source']['skills']['entries']),20)
    def test_other_account(self):
        d=build(ROOT/'validation-v7/account.json',[self.historical(1)]);self.assertEqual(len(d['characters'][0]['items']),14);self.assertFalse(d['completeAccount'])
    def test_no_automatic_warehouse(self):
        with self.assertRaises(ValueError):build(ROOT/'validation-v7/account.json',[self.historical(0)],self.warehouse_fixture())
    def test_warehouse_observation(self):
        d=build(ROOT/'validation-v7/account.json',[self.historical(0)],self.warehouse_fixture(),0);w=d['warehouse'];self.assertEqual(len(w['items']),51);self.assertFalse(w['complete']);self.assertIsNone(w['gold']);self.assertTrue(w['items'][-1]['partial']);self.assertEqual(next(i for i in w['items'] if i['name']=='Cajado do Dragão')['agingCandidate'],11)
    def test_reject_unknown(self):
        self.historical()
        with self.assertRaises(ValueError):build(ROOT/'validation-v7/account.json',['notthere'])
    def test_copy_wal(self):
        with tempfile.TemporaryDirectory() as t:
            a=pathlib.Path(t)/'a.db';b=pathlib.Path(t)/'b.db';src=sqlite3.connect(a);src.execute('pragma journal_mode=wal');src.execute('create table sample(x)');src.execute('insert into sample values(7)');src.commit();stage.copy_database(a,b); dst=sqlite3.connect(b);self.assertEqual(dst.execute('select x from sample').fetchone(),(7,));dst.execute('delete from sample');dst.commit();self.assertEqual(src.execute('select x from sample').fetchone(),(7,));dst.close();src.close()
    def test_reject_overwrite(self):
        with tempfile.TemporaryDirectory() as t:
            a=pathlib.Path(t)/'a.db';a.touch();
            with self.assertRaises(ValueError):stage.copy_database(a,a)
if __name__=='__main__':unittest.main()
