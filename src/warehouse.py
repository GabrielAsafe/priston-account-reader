"""Offline extraction of the observed plaintext warehouse fragment, not a full account backup."""
import argparse
import csv
import hashlib
import json
import os
from collections import Counter
from pathlib import Path
import struct
import reader
from item_layout import decode_candidates, decode_rc300_prefix

OPCODE = 0x48470047
STRIDE = 788
INFO_OFFSET = 256

def frames(stream):
    p = 0
    while p < len(stream):
        if p+8 > len(stream):
            raise ValueError('truncated message header')
        size, op = struct.unpack_from('<II',stream,p)
        if not 8 <= size <= len(stream)-p:
            raise ValueError('invalid message size')
        yield op,stream[p:p+size]
        p += size

def item(r,index,complete):
    if len(r)<332 or (complete and len(r)!=STRIDE):
        raise ValueError('short warehouse item')
    code=reader.u32(r,0)
    if not code or code!=reader.u32(r,280) or reader.i32(r,204)!=1:
        raise ValueError('warehouse record code/flag mismatch')
    name=reader.fixed(r[284:316])
    if not name or not name.isprintable() or b'\0' not in r[284:316]:
        raise ValueError('invalid warehouse name')
    result={'record_index':index,'name':name,'item_code':f'0x{code:08X}',
            'category_candidate':reader.fixed(r[60:76]),'x':reader.i32(r,208),'y':reader.i32(r,212),
            'potion_count_raw':reader.i32(r,328),'record_bytes':len(r),
            'status':'structurally_consistent' if complete else 'partial_record',
            'stats_candidate':decode_candidates(bytes(16)+r[INFO_OFFSET:]) if complete else None}
    if not complete:
        result['partial_stats_candidate'] = decode_rc300_prefix(bytes(16)+r[INFO_OFFSET:])
    return result

def first_fragment(m):
    # Only this exact observed format is supported. No attempt to decode opaque frames.
    if len(m)!=8192 or struct.unpack_from('<IIiii',m)!=(8192,OPCODE,0,2,7936):
        raise ValueError('unsupported warehouse fragment layout')
    if reader.u32(m,56)!=OPCODE or reader.u32(m,64)!=4:
        raise ValueError('unrecognized inner warehouse header')
    declared=reader.u32(m,96)
    if declared!=reader.u32(m,100) or not 7884<declared<=100000:
        raise ValueError('inconsistent compressed length candidate')
    raw=reader.decompress(m[104:52+7936],limit=100000)
    count,tail=divmod(len(raw),STRIDE)
    if not 1<=count<=100:
        raise ValueError('unexpected warehouse record count')
    items=[]; empty=[]
    for i in range(count):
        r=raw[i*STRIDE:(i+1)*STRIDE]
        if not any(r):
            empty.append(i)
        else:
            items.append(item(r,i,True))
    partial=None
    if tail>=332:
        partial=item(raw[count*STRIDE:],count,False)
    return {'status':'partial','complete_warehouse':False,'account':None,'warehouse_gold':None,
            'fragment_count_expected':2,'fragment_count_decoded':1,
            'compressed_bytes_observed':7884,'compressed_bytes_declared_candidate':declared,
            'decompressed_bytes':len(raw),'record_stride_candidate':STRIDE,'full_record_slots':count,
            'empty_record_slots':empty,'complete_item_records':len(items),'partial_record_bytes':tail,
            'partial_item':partial,'items':items,
            'name_counts_complete_records':dict(sorted(Counter(i['name'] for i in items).items())),
            'confidence_note':'Structural checks only; item stats and layout candidates; no account or gold attribution; remaining fragment not identified.'}

def inspect(path,client):
    path=Path(path)
    if path.suffix.lower()!='.pcapng' or path.stem.lower().startswith('login'):
        raise ValueError('select a gameplay PCAPNG')
    result={'schema_version':'10.0','file':path.name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
            'frame_count':sum(1 for _ in reader.packets(path)),'observations':[],'unsupported_warehouse_messages':0}
    for _,segments in reader.incoming(path,client).items():
        stream,_=reader.reassemble(segments)
        for op,m in frames(stream):
            if op!=OPCODE:continue
            try: result['observations'].append(first_fragment(m))
            except ValueError: result['unsupported_warehouse_messages']+=1
    result['status']='partial' if result['observations'] else 'unknown'
    return result

def export(path,client,out):
    report=inspect(path,client);out=Path(out)
    os.umask(0o077);out.mkdir(parents=True,exist_ok=False)
    (out/'warehouse.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    fields=['observation','record_index','name','item_code','category_candidate','x','y','potion_count_raw','record_bytes','status','damage','defense','absorption','durability','required_level','item_kind_code','aging_num']
    with (out/'warehouse.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for j,o in enumerate(report['observations']):
            for i in o['items']+([o['partial_item']] if o['partial_item'] else []):
                row={k:i.get(k) for k in fields};row['observation']=j
                stats=(i.get('stats_candidate') or {}).get('fields',{})
                row.update({k:stats[k] for k in fields if k in stats});w.writerow(row)
    (out/'SHA256SUMS.txt').write_text(''.join(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n' for p in sorted(out.iterdir())),encoding='utf-8')
    return report
