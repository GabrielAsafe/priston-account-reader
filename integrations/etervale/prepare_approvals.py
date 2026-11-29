"""Prepare record-specific specialization proposals from a pending-review report.
Output is a review draft, not an import mapping. Apply only after inspection with
review_pending.py --approvals against the actual backup and catalogue.
"""
import argparse
import json
import os
from pathlib import Path


def proposals(report, include_mask_candidates=False):
    if report.get('schema') != 'etervale.pending-review/1':
        raise ValueError('unsupported review schema')
    result=[]
    seen=set()
    for row in report['records']:
        ident=row['id']
        if ident in seen:raise ValueError('duplicate record in report')
        seen.add(ident)
        if row['blocked_source']:continue
        dest=row['candidate']
        if not dest or dest['variant']!=0:continue
        key=dest['code'].upper()
        previous=row['current_override']
        # Never use a specialization observation to silently approve an item alias.
        identity_supported=(previous.get('key','').upper()==key or any(
            s['key'].upper()==key and s['reason']=='same legacy key and normalized catalog name'
            for s in row['suggestions']))
        if not identity_supported:continue
        s=row['specialization']; mask=s['mask']
        if s['conflicting_classes'] or type(mask) is not int or mask<=0:continue
        if s['status']=='direct_visual':
            cls=s['observed_class']; reason='direct per-record visual evidence; existing or exact-name identity'
        elif include_mask_candidates and s['status']=='mask_candidate_only' and previous.get('specClass')==0:
            cls=s['class_candidate'];reason='EXPERIMENTAL: infer class from another record with the same mask; replace prior no-spec override'
        else:continue
        if type(cls) is not int or not 1<=cls<=11 or report['mask_evidence'].get(str(mask))!=[cls]:
            raise ValueError('inconsistent specialization evidence')
        # Keep intentional nonzero overrides for separate human review.
        if previous.get('specClass') not in (None,0):continue
        # The two existing adapter defaults need no redundant override.
        if previous.get('specClass') is None and {3:4,262144:7}.get(mask)==cls:continue
        result.append({'id':ident,'source_code':row['source_code'],'mask':mask,'reason':reason,
                       'previous_mapping':previous,'mapping':{'key':key,'specClass':cls}})
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--review',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--include-mask-candidates',action='store_true',help='experimental, only replaces earlier explicit specClass=0')
    a=p.parse_args();os.umask(0o077)
    try:
        rows=proposals(json.loads(a.review.read_text()),a.include_mask_candidates)
        with a.out.open('x',encoding='utf8') as f:json.dump(rows,f,ensure_ascii=False,indent=2,allow_nan=False)
        print(f'{len(rows)} draft approvals; inspect before applying: {a.out}')
    except (ValueError,OSError,KeyError,TypeError) as e:p.exit(1,f'{e}\n')

if __name__=='__main__':main()
