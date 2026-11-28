import sys
from pathlib import Path
import unittest
import struct
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import warehouse

class WarehouseTests(unittest.TestCase):
    def record(self):
        r=bytearray(788)
        struct.pack_into('<I',r,0,0x03070100)
        struct.pack_into('<i',r,204,1)
        struct.pack_into('<I',r,280,0x03070100)
        r[284:289]=b'Jera\0'
        return r
    def test_complete(self):
        x=warehouse.item(self.record(),0,True)
        self.assertEqual(x['name'],'Jera')
        self.assertIsNotNone(x['stats_candidate'])
    def test_partial(self):
        x=warehouse.item(self.record()[:500],0,False)
        self.assertIsNone(x['stats_candidate'])
        self.assertIn('required_level',x['partial_stats_candidate']['fields'])
        self.assertIn('spec_job_mask_raw',x['partial_stats_candidate']['missing_fields'])
        self.assertNotIn('spec_job_mask_raw',x['partial_stats_candidate']['fields'])
    def test_wrong_code(self):
        r=self.record();r[0]=1
        with self.assertRaises(ValueError):warehouse.item(r,0,True)
    def test_short(self):
        with self.assertRaises(ValueError):warehouse.item(b'\0'*10,0,False)
    def test_wrong_message(self):
        with self.assertRaises(ValueError):warehouse.first_fragment(b'\0'*8192)
    def test_frame_boundaries(self):
        b=struct.pack('<II',8,warehouse.OPCODE)
        self.assertEqual(list(warehouse.frames(b)),[(warehouse.OPCODE,b)])
        with self.assertRaises(ValueError):list(warehouse.frames(b+b'\0'))
