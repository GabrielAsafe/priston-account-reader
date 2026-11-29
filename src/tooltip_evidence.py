"""Match transcribed tooltip fingerprints against an unchanged universal backup.
Only unique matches generate per-record specialization evidence; no mask propagation.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path


def matches(raw, expected):
    if isinstance(expected, dict):
        # The legacy tooltip truncates certain positive floats to tenths.
        if set(expected) != {'truncated_tenth'}:
            raise ValueError('unsupported tooltip comparison')
        value = expected['truncated_tenth']
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError('invalid tooltip value')
        return type(raw) in (int, float) and math.isfinite(raw) and value-1e-6 <= raw < value+0.1-1e-6
    return raw == expected


def match_tooltips(backup, manifest, directory):
    if backup.get('schema') != 'priston.universal/1' or manifest.get('schema') != 'priston.tooltip-fingerprints/1':
        raise ValueError('unsupported evidence schema')
    owners = {c['name']:c['items'] for c in backup['characters']}
    if backup.get('warehouse') is not None:
        owners['warehouse'] = backup['warehouse']['items']
    decisions, evidence, seen = [], [], set()
    for row in manifest['observations']:
        path = (directory / row['photo']).resolve()
        if not path.is_relative_to(directory.resolve()) or hashlib.sha256(path.read_bytes()).hexdigest() != row['sha256']:
            raise ValueError('invalid photo path or hash')
        if row['owner'] not in owners or len(row['fields']) < 3 or not row['name'] or not row['label']:
            raise ValueError('missing owner, name, label or fingerprint fields')
        candidates = []
        for i in owners[row['owner']]:
            if i.get('name') != row['name'] or i.get('mirror') or i.get('partial'):
                continue
            fields = (i.get('source',{}).get('stats_candidate') or {}).get('fields',{})
            if all(k in fields and matches(fields[k], v) for k,v in row['fields'].items()):
                candidates.append(i)
        status = 'unique_match' if len(candidates)==1 else 'ambiguous' if candidates else 'no_match'
        decisions.append({'photo':row['photo'],'status':status,'ids':[i['id'] for i in candidates]})
        if len(candidates)==1:
            i = candidates[0]
            if type(i.get('specMask')) is not int or i['specMask'] <= 0:
                decisions[-1]['status']='no_nonzero_mask';continue
            if i['id'] in seen:
                raise ValueError('duplicate matched record; reconcile observations first')
            seen.add(i['id'])
            evidence.append({'id':i['id'],'code':i['code'],'mask':i['specMask'],'label':row['label'],
                             'reference':row['photo']+' sha256:'+row['sha256']})
    return evidence, decisions


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('backup','manifest','out'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();os.umask(0o077)
    try:
        evidence, decisions=match_tooltips(json.loads(a.backup.read_text()),json.loads(a.manifest.read_text()),a.manifest.parent)
        with a.out.open('x',encoding='utf8') as f:json.dump(evidence,f,ensure_ascii=False,indent=2)
        print(json.dumps(decisions,ensure_ascii=False,indent=2))
        print(f'{len(evidence)} uniquely matched specialization observations')
    except (ValueError,OSError,KeyError,TypeError) as e:p.exit(1,f'{e}\n')

if __name__=='__main__':main()
