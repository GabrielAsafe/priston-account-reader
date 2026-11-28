#!/usr/bin/env python3
"""Cross-check manually transcribed tooltips against offline decoded items."""
import argparse, csv, json, math, tempfile
from pathlib import Path
import exporter, revalidate
from item_layout import SPECIAL

RESISTANCE = {'resistance_organic':0,'resistance_fire':2,'resistance_ice':3,'resistance_lightning':4,'resistance_poison':5}
# Photos indicate truncation, not rounding, for these specific spec fields.
DECIMAL_DISPLAY = {'spec_absorption','spec_movement_speed','spec_mana_regen'}

def display_value(key, raw):
    if raw is None:return None
    if key in DECIMAL_DISPLAY or key=='spec_magic_bonus':
        if not isinstance(raw,(int,float)) or not math.isfinite(raw):return None
        # Compensate for float32 representation at decimal boundaries only.
        scale=1 if key=='spec_magic_bonus' else 10
        return math.trunc(round(raw,5)*scale+1e-8)/scale
    return raw

def equal(a,b):
    if a is None:return False
    if isinstance(a,(int,float)) and isinstance(b,(int,float)):
        return math.isclose(a,b,rel_tol=0,abs_tol=0.00005)
    return a==b

def compare(data, evidence):
    observations=exporter.load(evidence)
    chars={c['name']:c for c in data['characters']}; report=[];seen=set()
    for o in observations:
        if Path(o['photo']).name!=o['photo'] or exporter.digest(evidence.parent/o['photo'])!=o['sha256']:
            raise ValueError('photo hash mismatch')
        key=(o['character'],o['record_index'])
        if key in seen:raise ValueError('duplicate item observation')
        seen.add(key)
        i=chars[key[0]]['inventory']['items'][key[1]]
        if i['record_index']!=key[1] or i['name_candidate']!=o['name']:raise ValueError('item identity mismatch')
        fields=i['stats_candidate']['fields'];spec=i['specialization_candidate'];checks=[]
        for group,expected in [('base',o['observed_base']),('specialization',o['observed_specialization'])]:
            for k,v in expected.items():
                if group=='specialization':raw=spec.get(k)
                elif k in RESISTANCE:raw=fields['resistance'][RESISTANCE[k]]
                else:raw=fields.get(k)
                shown=display_value(k,raw)
                checks.append(dict(group=group,field=k,observed=v,binary_raw=raw,display_candidate=shown,match=equal(shown,v)))
        mask=spec.get('spec_job_mask_raw'); mask_matches=mask==o['expected_mask_candidate']
        status='visual_match' if all(c['match'] for c in checks) and mask_matches else 'discrepancy'
        item_report=dict(character=key[0],record_index=key[1],name=o['name'],photo=o['photo'],photo_sha256=o['sha256'],status=status,specialization_label_observed=o['specialization_label'],specialization_mask_candidate=mask,mask_matches_reference=mask_matches,checks=checks)
        i['visual_validation']=item_report;report.append(item_report)
    data['schema_version']='6.0'; data['confidence_note']='Only individually compared fields are visually corroborated; other binary fields and specialization masks remain candidates. Aging and mixing are unknown.'
    return dict(items=report,items_matched=sum(r['status']=='visual_match' for r in report),checks_total=sum(len(r['checks']) for r in report),checks_matched=sum(c['match'] for r in report for c in r['checks']),note='Manual transcription. Matching class-mask values are observations, not a general class decoding rule.')

def run(captures,manifest,backup,evidence,client,out):
    if out.exists():raise FileExistsError(out)
    with tempfile.TemporaryDirectory() as t:
        data,_=revalidate.run(captures,manifest,backup,Path(t)/'revalidated',client)
    report=compare(data,evidence)
    exporter.write_export(data,out)
    (out/'visual-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    with (out/'specialization.csv').open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['character','record_index','name','visual_status']+list(SPECIAL))
        for c in data['characters']:
            for i in c['inventory']['items']:
                vals=i.get('specialization_candidate') or {};name=i['name_candidate'] or ''
                safe=lambda s:"'"+s if s.lstrip().startswith(('=','+','-','@')) else s
                w.writerow([safe(c['name']),i['record_index'],safe(name),i.get('visual_validation',{}).get('status','not_observed')]+[json.dumps(vals[k],ensure_ascii=False) if k in vals and vals[k] is not None else '' for k in SPECIAL])
    revalidate.write_stats(data,out/'item-stats.csv')
    (out/'SHA256SUMS.txt').write_text(''.join(f'{exporter.digest(p)}  {p.name}\n' for p in sorted(out.iterdir()) if p.name!='SHA256SUMS.txt'),encoding='utf-8')
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--captures',type=Path,required=True);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--client',required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--backup',type=Path,default=Path('results/personagens-recuperadas.json'));p.add_argument('--evidence',type=Path,default=Path('evidence/visual-v6/observations.json'));a=p.parse_args()
    r=run(a.captures,a.manifest,a.backup,a.evidence,a.client,a.out);print(f"{r['items_matched']}/{len(r['items'])} items; {r['checks_matched']}/{r['checks_total']} fields")
    return int(r['checks_matched']!=r['checks_total'] or r['items_matched']!=len(r['items']))
if __name__=='__main__':raise SystemExit(main())
