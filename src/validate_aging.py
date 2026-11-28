#!/usr/bin/env python3
"""V7: offline visual corroboration of the aging level for individual items."""
import argparse,csv,json,tempfile
from pathlib import Path
import exporter,revalidate,validate_visual
from item_layout import SPECIAL

DEFAULT_EVIDENCE=Path('evidence/visual-v7/observations.json')

def compare(data,evidence):
    # Recompute, never carry forward a previous aging claim without its evidence.
    chars={c['name']:c for c in data['characters']}
    for c in chars.values():
        for item in c['inventory']['items']:
            item['aging']=None
            item.pop('aging_validation',None)
            item.pop('visual_validation',None)
    report=validate_visual.compare(data,evidence)
    obs=exporter.load(evidence)
    aging_checks=[]
    for o,r in zip(obs,report['items']):
        i=chars[o['character']]['inventory']['items'][o['record_index']]
        if o.get('unreadable_fields'):
            r['unreadable_fields']=o['unreadable_fields']
        if 'observed_aging_level' not in o:continue
        level=o['observed_aging_level']
        if type(level) is not int or level<=0:raise ValueError('invalid observed aging level')
        tail=i.get('aging_mixing_candidate') or {}
        nums=tail.get('aging_num'); actual=nums[0] if isinstance(nums,list) and len(nums)==2 else None
        kind=tail.get('item_kind_code')
        match=actual==level and kind==2 and r['status']=='visual_match'
        check=dict(character=o['character'],record_index=o['record_index'],name=o['name'],photo=o['photo'],photo_sha256=o['sha256'],observed_level=level,binary_level=actual,kind_candidate=kind,level_offset=492,kind_offset=484,status='visual_match' if match else 'discrepancy')
        i['aging_validation']=check; aging_checks.append(check)
        if match:i['aging']=level
    report['aging_checks']=aging_checks
    report['aging_matched']=sum(c['status']=='visual_match' for c in aging_checks)
    report['aging_total']=len(aging_checks)
    data['schema_version']='7.0'
    data['confidence_note']='Only individually compared fields are visually corroborated. Aging is confirmed only for explicitly photographed matching items; other aging, mixing, and unobserved fields remain unknown. Not a playable save.'
    return report

def write(data,report,out):
    exporter.write_export(data,out)
    (out/'visual-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    revalidate.write_stats(data,out/'item-stats.csv')
    with (out/'aging.csv').open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['character','record_index','name','aging_confirmed','aging_candidate','kind_candidate','aging_status','mixing'])
        for c in data['characters']:
            for i in c['inventory']['items']:
                t=i.get('aging_mixing_candidate') or {}; a=t.get('aging_num'); candidate=a[0] if t.get('item_kind_code')==2 and a else None
                safe=lambda s:"'"+s if s.lstrip().startswith(('=','+','-','@')) else s
                w.writerow([safe(c['name']),i['record_index'],safe(i['name_candidate'] or ''),i['aging'],candidate,t.get('item_kind_code'),i.get('aging_validation',{}).get('status','not_observed'),i['mixing']])
    with (out/'specialization.csv').open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['character','record_index','name','visual_status']+list(SPECIAL))
        for c in data['characters']:
            for i in c['inventory']['items']:
                vals=i.get('specialization_candidate') or {}
                safe=lambda s:"'"+s if s.lstrip().startswith(('=','+','-','@')) else s
                w.writerow([safe(c['name']),i['record_index'],safe(i['name_candidate'] or ''),i.get('visual_validation',{}).get('status','not_observed')]+[json.dumps(vals[k],ensure_ascii=False) if vals.get(k) is not None else '' for k in SPECIAL])
    (out/'SHA256SUMS.txt').write_text(''.join(f'{exporter.digest(p)}  {p.name}\n' for p in sorted(out.iterdir()) if p.name!='SHA256SUMS.txt'),encoding='utf-8')

def run(captures,manifest,backup,evidence,client,out):
    if out.exists():raise FileExistsError(out)
    with tempfile.TemporaryDirectory() as t:
        data,_=revalidate.run(captures,manifest,backup,Path(t)/'revalidated',client)
    report=compare(data,evidence);write(data,report,out);return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--captures',type=Path,required=True);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--client',required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--backup',type=Path,default=Path('results/personagens-recuperadas.json'));p.add_argument('--evidence',type=Path,default=DEFAULT_EVIDENCE);a=p.parse_args()
    r=run(a.captures,a.manifest,a.backup,a.evidence,a.client,a.out)
    print(f"{r['items_matched']}/{len(r['items'])} items; {r['checks_matched']}/{r['checks_total']} fields; {r['aging_matched']}/{r['aging_total']} aging")
    return int(r['items_matched']!=len(r['items']) or r['aging_matched']!=r['aging_total'])
if __name__=='__main__':raise SystemExit(main())
