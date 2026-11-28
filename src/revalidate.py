#!/usr/bin/env python3
"""Verify historical PCAPs and export gameplay candidates only; offline, no authentication."""
import argparse
from collections import Counter
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import struct

import exporter
import reader
from item_layout import EARLY, TAIL_RC300

CAPTURES = ('completa1','entrarnomundo','pcap','abrirWarehouse','abrirMochilaQuestsStatus','distribuidor','login1','login2')
LOGIN = {'login1','login2'}

def resolve_inputs(directory, manifest):
    expected = {}
    for line in manifest.read_text(encoding='utf-8').splitlines():
        if not line.strip(): continue
        m = re.fullmatch(r'([0-9a-fA-F]{64})\s+\*?(?:\./)?([A-Za-z0-9]+)\.pcapng',line.strip())
        if not m or m[2] not in CAPTURES or m[2] in expected:
            raise ValueError('invalid capture manifest')
        expected[m[2]] = m[1].lower()
    if set(expected) != set(CAPTURES): raise ValueError('manifest must contain eight captures')
    found = {}
    for p in directory.glob('*.pcapng'):
        key = re.sub(r'\(\d+\)$','',p.stem)
        if key not in expected: continue
        if key in found: raise ValueError('ambiguous capture: '+key)
        if exporter.digest(p) != expected[key]: raise ValueError('SHA-256 mismatch: '+key)
        found[key] = p
    if set(found) != set(expected): raise ValueError('missing captures: '+','.join(sorted(set(expected)-set(found))))
    return found, expected

def frame_summary(b):
    """Length framing only. No payload content or opaque header values exported."""
    p=0; counts=Counter(); fragment_headers=[]; legacy_warehouse=0
    while p+8<=len(b):
        n,op=struct.unpack_from('<II',b,p)
        if not 8<=n<=len(b)-p: break
        counts[n]+=1
        if op==0x48470047: legacy_warehouse+=1
        if op==0x48470081 and n>=20:
            fragment_headers.append(list(struct.unpack_from('<iii',b,p+8)))
        p+=n
    return {'bytes':len(b),'framed_bytes':p,'message_count':sum(counts.values()),
            'length_counts':dict(sorted(counts.items())), 'legacy_warehouse_code_count':legacy_warehouse,
            'record_fragment_headers':fragment_headers}

def block_fingerprints(rec):
    """Internal comparison only; do not persist original blocks or individual hashes."""
    inv=reader.inventory(rec,5860,len(rec),548)
    p=5876; hashes=[]
    for i in inv['items']:
        n=i['compressed_bytes']; raw=reader.decompress(rec[p+4:p+n]);p+=n
        hashes.append(hashlib.sha256(raw).digest())
    return hashes

def write_stats(data,path):
    fields=['character','record_index','group','position_code','name_candidate','code_candidate','confidence']+list(EARLY)+list(TAIL_RC300)+['aging_level_candidate','mix_type']
    with path.open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for c in data['characters']:
            for i in c['inventory']['items']:
                stats=i['stats_candidate'] or {}; tail=i['aging_mixing_candidate'] or {}; raw=stats.get('fields',{})
                row={k:i.get(k) for k in ('record_index','group','position_code','name_candidate','code_candidate')}
                row.update(character=c['name'],confidence='binary_candidate' if stats else 'unknown')
                for k,v in {**raw,**tail}.items():
                    if k not in fields:continue
                    row[k]=json.dumps(v,separators=(',',':')) if isinstance(v,list) else round(v,5) if isinstance(v,float) else v
                row['aging_level_candidate']=tail['aging_num'][0] if tail.get('item_kind_code')==2 and tail.get('aging_num') else None
                # No RC300 mix offset is verified; do not infer normal/mixed from zero.
                for k,v in row.items():
                    if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')):row[k]="'"+v
                w.writerow(row)

def run(directory,manifest,backup,out,client):
    files,expected=resolve_inputs(directory,manifest)
    names=[c['name'] for c in exporter.load(backup)['characters']]
    allowed={n.casefold() for n in names}
    os.umask(0o077);out.mkdir(parents=True,exist_ok=False)
    decoded=out/'decoded';decoded.mkdir()
    results=[]; observations=[]; fingerprints={}; pairs=[]
    for key in CAPTURES:
        p=files[key]; entry={'capture':key+'.pcapng','sha256':expected[key],'integrity':'pass'}
        if key in LOGIN:
            entry['analysis']='hash_only';observations.append(entry);continue
        result=reader.capture(p,client,names)
        frames=[]
        for segs in reader.incoming(p,client).values():
            b,_=reader.reassemble(segs)
            if not b:continue
            frames.append(frame_summary(b))
            for rec,_ in reader.fragments(b,allowed):
                name=reader.fixed(rec[16:48]); current=block_fingerprints(rec)
                if name in fingerprints:
                    prev_key,prev=fingerprints[name]
                    pairs.append({'character':name,'captures':[prev_key,key], 'first_count':len(prev),'second_count':len(current),'identical_blocks_same_index':sum(a==b for a,b in zip(prev,current)),'all_identical':prev==current})
                else:fingerprints[name]=(key,current)
        # Keep only safe summary and parsed gameplay data, no endpoints.
        entry.update(analysis='offline_received_game_records',frame_count=result['frame_count'],received_bytes=sum(f['received_bytes'] for f in result['flows']),flow_framing=frames,characters=[{'name':c['name'],'inventory_records':c['inventory']['record_count'],'missing_tail_bytes':c['missing_tail_bytes']} for c in result['characters']]);observations.append(entry)
        safe={k:result[k] for k in ('sha256','frame_count','characters')};safe['file']=key+'.pcapng'
        target=decoded/(key+'.json');target.write_text(json.dumps(safe,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8');results.append(target)
    data=exporter.import_session(backup,results)
    matches=[m for o in data['observations'] for m in o['matches']]
    if not matches or {m['name'].casefold() for m in matches}!=allowed or not all(m['matches_archived_fields'] for m in matches):raise ValueError('archived comparison missing or mismatch')
    if not pairs or not all(p['all_identical'] for p in pairs):raise ValueError('missing or divergent repeated inventory snapshot')
    data['capture_validation']={'verified_files':len(expected),'analyzed_files':len(expected)-len(LOGIN),'block_comparisons':pairs}
    exporter.write_export(data,out/'export')
    write_stats(data,out/'export'/'item-stats.csv')
    exp=out/'export';(exp/'SHA256SUMS.txt').write_text(''.join(f'{exporter.digest(p)}  {p.name}\n' for p in sorted(exp.iterdir()) if p.name!='SHA256SUMS.txt'),encoding='utf-8')
    report={'captures':observations,'block_comparisons':pairs,'archived_field_matches':sum(len(o['matches']) for o in data['observations']),'all_archived_fields_match':True,'warehouse_status':'unknown','distributor_binary_status':'unknown','note':'Length framing is not message semantic decoding. Login files checked by hash only.'}
    (out/'validation.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    return data,report

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--captures',type=Path,required=True);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--backup',type=Path,default=Path('results/personagens-recuperadas.json'));p.add_argument('--client',required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    try:d,r=run(a.captures,a.manifest,a.backup,a.out,a.client)
    except (OSError,ValueError,KeyError,struct.error) as e:p.exit(1,f'Erro: {e}\n')
    print(f"8 hashes; {r['archived_field_matches']} observações concordantes; {sum(c['inventory']['record_count'] for c in d['characters'])} registos; {a.out}")
if __name__=='__main__':main()
