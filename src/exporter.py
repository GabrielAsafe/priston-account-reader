"""Offline, versioned export of previously decoded character JSON. No network."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
from collections import Counter
from item_layout import SLOTS, EARLY, TAIL_SUMMIT, SPECIAL
from visual_pages import merge_pages

ATTRS=('strength','spirit','talent','agility','health')

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def load(path):
    return json.loads(path.read_text(encoding='utf-8'))

def normalized_item(item):
    code=item.get('item_code_candidate')
    pos=item['position_code']
    name=item.get('name_candidate') or None
    group=item['group']
    # A blank offhand record may be a two-hand mirror. Retain it without deduction.
    mirror=pos==2 and name is None
    candidate=item.get('stats_candidate')
    stats=None
    if candidate:
        fields=candidate['fields']
        stats={'profile':candidate['profile'],'confidence':'candidate',
               'fields':{k:fields[k] for k in EARLY if k in fields},
               'nonfinite_fields':[k for k in candidate.get('nonfinite_fields',[]) if k in EARLY]}
    return {'record_index':item['record_index'],'slot_index':item['slot_index'],
            'group':group,'x':item['x'],'y':item['y'],'position_code':pos,
            'slot_candidate':SLOTS.get(pos),'placement_confidence':'candidate',
            'possible_two_hand_mirror':mirror,'code_candidate':code,'name_candidate':name,
            'weight_candidate':item.get('weight_candidate'),'price_candidate':item.get('price_candidate'),
            'potion_count_raw_candidate':item.get('potion_count_candidate'),
            'quantity':None,'stats_candidate':stats,
            'specialization_candidate':({k:candidate['fields'][k] for k in SPECIAL if k in candidate['fields']} or None) if candidate else None,
            'aging':None,'mixing':None,
            'aging_mixing_candidate':({k:candidate['fields'][k] for k in TAIL_SUMMIT if k in candidate['fields']} or None) if candidate else None,
            'decoded_bytes':item['decoded_bytes'],'compressed_bytes':item['compressed_bytes']}

def normalize_distributor(d):
    if d is None:return {'status':'unknown','entries':None,'displayed_total':None,'capacity':None}
    total,capacity=map(int,d['displayed_counter'].split('/'))
    merged=merge_pages([{'start_index':0,'displayed_total':total,'capacity':capacity,'items':d['items']}],total,capacity)
    if d.get('complete') is not True and merged['status']=='complete_visual':merged['status']='partial_visual'
    return {**merged,'source':'archived visual transcription'}

def normalize(c, sources):
    inv=c['inventory']; raw=inv['items']; count=inv['record_count']; primary=inv['primary_records']
    if len(raw)!=count or not 0<=primary<=count or inv['secondary_records']!=count-primary:
        raise ValueError('inventory count mismatch')
    for i,item in enumerate(raw):
        if item['record_index']!=i or item['group']!=('primary' if i<primary else 'secondary'):
            raise ValueError('inventory order/group mismatch')
    if sum(i['compressed_bytes'] for i in raw)!=inv['compressed_bytes']:
        raise ValueError('inventory compressed size mismatch')
    declared=c['declared_record_bytes']; recovered=c.get('recovered_record_bytes',declared)
    if not 0<=recovered<=declared or c.get('missing_tail_bytes',declared-recovered)!=declared-recovered or inv['end_offset_exclusive']>recovered:
        raise ValueError('inconsistent record length')
    items=[normalized_item(i) for i in raw]
    skills=c.get('skills',{}); levels=skills.get('levels_candidate'); mastery=skills.get('mastery_raw_candidate')
    if levels is not None and (len(levels)!=20 or (mastery is not None and len(mastery)!=20)):
        raise ValueError('unexpected skills length')
    quests=c.get('quests',{}); hist=quests.get('history_codes_candidate'); mappings=quests.get('mapping_candidates',{})
    if hist is not None and len(hist)!=quests['history_count_candidate']:raise ValueError('quest count mismatch')
    positions=[{'record_index':i['record_index'],'group':i['group'],'position_code':i['position_code'],'slot_candidate':i['slot_candidate']} for i in items if i['position_code']!=0]
    return {'name':c['name'],'job_code':c['job_code'],'level':c['level'],'gold':c['gold'],
            'attributes':{k:c['attributes'][k] for k in ATTRS},'sources':sources,
            'record':{'format':c['format'],'declared_bytes':declared,'recovered_bytes':recovered,
                      'missing_tail_bytes':declared-recovered,'complete':declared==recovered},
            'inventory':{'record_count':count,'primary_records':primary,'secondary_records':count-primary,
                         'items':items,'positioned_records_candidate':positions,
                         'possible_mirror_count':sum(i['possible_two_hand_mirror'] for i in items),
                         'record_counts_by_group':dict(Counter(i['group'] for i in items))},
            'skills':{'confidence':'user_confirmed_levels' if skills.get('levels_user_confirmed') else 'candidate',
                      'entries':None if levels is None else [{'slot':i+1,'tier_candidate':i//4+1,'name':None,'level':l,
                                   'mastery_raw_candidate':None if mastery is None else mastery[i]} for i,l in enumerate(levels)]},
            'quests':{'history':None if hist is None else [{'code':code,'name_candidate':mappings.get(str(code))} for code in hist],
                      'active_codes_candidate':quests.get('active_codes_candidate'),
                      'active_words_candidate':quests.get('active_words_candidate'),
                      'level_mask_candidate':quests.get('level_mask_candidate'),
                      'mapping_candidates':mappings,'user_reference':quests.get('user_reference'),
                      'progress':None,'confidence':'candidate'},
            'warehouse':{'status':'unknown','items':None},'distributor':normalize_distributor(c.get('distributor')),
            'experimental':{k:c.get('experimental',{}).get(k) for k in ('statpoints','life','mana','stamina','experience_if_64bit','change_job')}}

def comparison_projection(c):
    """Remove historical annotations, but compare every field actually decoded before."""
    out={k:c.get(k) for k in ('name','job_code','level','gold','attributes','format','declared_record_bytes','recovered_record_bytes','missing_tail_bytes','experimental','fragments_recovered')}
    out['inventory']={**c['inventory'],'items':[{k:v for k,v in i.items() if k!='stats_candidate'} for i in c['inventory']['items']]}
    out['skills']={k:v for k,v in c.get('skills',{}).items() if k.endswith('_candidate')}
    out['quests']={k:v for k,v in c.get('quests',{}).items() if k.endswith('_candidate')}
    return out

def import_session(backup, captures, visual_files=()):
    data=load(backup)
    if data.get('schema')!=3:raise ValueError('expected schema 3 backup')
    known={c['name'].casefold():c for c in data['characters']}
    if len(known)!=len(data['characters']):raise ValueError('duplicate backup character')
    sources={k:[{'file':backup.name,'sha256':digest(backup),'kind':'archived_backup'}] for k in known}
    enriched={}
    observations=[]
    for p in captures:
        d=load(p); observation={'file':p.name,'sha256':digest(p),'capture_sha256':d.get('sha256'),'character_count':len(d['characters']),'matches':[]}
        for c in d['characters']:
            key=c['name'].casefold()
            if key not in known:raise ValueError('capture character absent from backup: '+c['name'])
            match=comparison_projection(c)==comparison_projection(known[key])
            observation['matches'].append({'name':c['name'],'matches_archived_fields':match})
            if not match:continue # do not overwrite a different snapshot
            sources[key].append({'file':p.name,'sha256':digest(p),'kind':'decoded_capture_json','capture_sha256':d.get('sha256')})
            if any(i.get('stats_candidate') for i in c['inventory']['items']):
                if key in enriched and enriched[key]!=c['inventory']:raise ValueError('conflicting candidate item stats')
                enriched[key]=c['inventory']
        observations.append(observation)
    visual={}
    for p in visual_files:
        doc=load(p); key=doc['character'].casefold()
        if key not in known:raise ValueError('visual character absent from backup')
        if key in visual:raise ValueError('only one visual document per character; combine same-session pages in it')
        # User explicitly identifies a session; never automatically combine different sessions.
        if not isinstance(doc.get('session'),str) or not doc['session'].strip():raise ValueError('visual session required')
        result=merge_pages(doc['pages'],doc['displayed_total'],doc['capacity'])
        visual[key]={**result,'source':'manual visual transcription','session':doc['session'],'file':p.name,'sha256':digest(p)}
    chars=[]
    for key,c in known.items():
        if key in enriched:c={**c,'inventory':enriched[key]}
        normalized=normalize(c,sources[key])
        if key in visual:
            normalized['archived_distributor']=normalized['distributor']
            normalized['distributor']=visual[key]
        chars.append(normalized)
    return {'schema_version':'5.0','complete_account':False,'playable_save':False,
            'confidence_note':'Basic fields historically user-confirmed; slot and binary item mappings remain candidates. Original capture validation is documented separately when available.',
            'observations':observations,'characters':chars}

CSV_FIELDS=('character','record_index','group','slot_index','x','y','position_code','slot_candidate','possible_two_hand_mirror','code_candidate','name_candidate','weight_candidate','price_candidate','potion_count_raw_candidate','quantity','decoded_bytes','compressed_bytes')

def write_export(data, out):
    os.umask(0o077)
    out.mkdir(parents=True,exist_ok=False)
    with (out/'account.json').open('x',encoding='utf-8') as f:json.dump(data,f,indent=2,ensure_ascii=False,allow_nan=False);f.write('\n')
    with (out/'inventory.csv').open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=CSV_FIELDS);w.writeheader()
        for c in data['characters']:
            for i in c['inventory']['items']:
                row={k:i.get(k) for k in CSV_FIELDS};row['character']=c['name']
                # CSV opened in a spreadsheet must not evaluate untrusted text.
                for k,v in row.items():
                    if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')):row[k]="'"+v
                w.writerow(row)
    with (out/'distributor.csv').open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['character','entry_index','name','quantity','expires_in_days_at_capture'])
        for c in data['characters']:
            for e in c['distributor']['entries'] or []:
                name=e['name'];char=c['name'];safe=lambda x:"'"+x if x.lstrip().startswith(('=','+','-','@')) else x
                w.writerow([safe(char),e['entry_index'],safe(name),e['quantity'],e['expires_in_days_at_capture']])
    manifest=''.join(f'{digest(p)}  {p.name}\n' for p in sorted(out.iterdir()))
    (out/'SHA256SUMS.txt').write_text(manifest,encoding='utf-8')

def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='cmd',required=True)
    a=sub.add_parser('import-session');a.add_argument('--backup',type=Path,required=True);a.add_argument('--capture-json',type=Path,action='append',default=[]);a.add_argument('--visual-pages',type=Path,action='append',default=[]);a.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    try:
        data=import_session(args.backup,args.capture_json,args.visual_pages);write_export(data,args.out)
    except (OSError,ValueError,KeyError,TypeError) as e:p.exit(1,f'Erro: {e}\n')
    print(f"{len(data['characters'])} personagens; {sum(c['inventory']['record_count'] for c in data['characters'])} records; {args.out}")
if __name__=='__main__':main()
