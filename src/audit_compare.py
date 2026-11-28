#!/usr/bin/env python3
"""Summarize the six original file inventories without printing paths/IDs."""
import argparse,collections,json,tarfile
from pathlib import Path

def compare(path):
    old=None; rows=[]
    with tarfile.open(path,'r:gz') as t:
        for i in range(6):
            d=json.load(t.extractfile(f'T{i}.json')); new={f['id']:f for f in d['files']}
            added=new.keys()-old.keys() if old is not None else set()
            removed=old.keys()-new.keys() if old is not None else set()
            changed=[k for k in new.keys()&old.keys() if new[k]!=old[k]] if old is not None else []
            rows.append(dict(phase=i,files=len(new),root_count=d['root_count'],access_errors=d['access_errors'],signatures=sum(bool(f['signature']) for f in new.values()),added=len(added),removed=len(removed),changed=len(changed),added_extensions=dict(collections.Counter(new[k]['extension'] for k in added))))
            old=new
    return rows
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive',type=Path);a=p.parse_args();print(json.dumps(compare(a.archive),indent=2))
