"""Portable, credential-free source observations. No destination imports."""
import argparse, hashlib, json, re
from pathlib import Path

FAMILIES = dict(zip('0101 0102 0103 0104 0105 0106 0107 0108 0201 0202 0203 0204 0205 0206 0207 0210 0211 0213 0301 0302 0303 0304 0305 0235 0236 0306 0307 0308 0309 030A 0310 0311 0401 0402 0403 0601 0701 0801 0802 0803 0804 0806 0807 0808 0809 080A 080B 080C 080D 080E 080F 081A 081B 081C 081D 0901 0902'.split(), 'WA1 WC1 WH1 WM1 WP1 WS1 WS2 WT1 DA1 DB1 DG1 DS1 DA2 CA1 CA2 CA5 CA6 DA4 OA1 OA2 OM1 OR1 OR2 OS1 LL1 FO1 SE1 PR1 PR2 OE1 PR3 PR4 PM1 PL1 PS1 EC1 QT1 SP1 GP1 QW1 GF1 PZ1 PZ2 CH1 SD2 BC1 BI1 BI2 GP2 GB1 BI3 SK1 SK2 SK3 SK4 MA1 MA2'.split()))

def legacy_key(code):
    try: n=int(code,16)
    except (ValueError,TypeError): return None
    if not 0<=n<=0xffffffff or n&255: return None
    family=FAMILIES.get(f'{n>>16:04X}'); raw=(n>>8)&255
    ordinal=raw if 1<=raw<=25 else raw-16 if 42<=raw<=115 else None
    return f'{family}{ordinal:02d}' if family and ordinal is not None else None

def read(path):
    b=Path(path).read_bytes(); return json.loads(b), hashlib.sha256(b).hexdigest()

def normalize_item(item, owner, warehouse=False):
    code=item.get('item_code' if warehouse else 'code_candidate'); name=item.get('name' if warehouse else 'name_candidate')
    raw=item.get('potion_count_raw' if warehouse else 'potion_count_raw_candidate')
    fields=(item.get('stats_candidate') or {}).get('fields',{})
    spec=(item.get('specialization_candidate') or {}).get('spec_job_mask_raw', fields.get('spec_job_mask_raw'))
    age=item.get('aging'); tail=item.get('aging_mixing_candidate') or fields
    confirmed=age is not None
    return {'id':f"{owner}:{item['record_index']}", 'code':code,'legacyKey':legacy_key(code),'name':name,
            'count':item.get('quantity'),'rawCount':raw,'specMask':spec,'aging':age,'agingConfirmed':confirmed,
            'agingCandidate':tail.get('aging_num',[None])[0] if tail.get('item_kind_code')==2 else None,
            'mirror':bool(item.get('possible_two_hand_mirror')),'partial':item.get('status')=='partial_record',
            'source':item}

def build(backup, names, warehouse=None, observation=None):
    data,digest=read(backup); rows=data['characters']; names=set(names)
    if not names or names != {c['name'] for c in rows if c['name'] in names}: raise ValueError('select explicit existing character names')
    if len(names)>6: raise ValueError('maximum six characters')
    chars=[]
    for c in rows:
        if c['name'] not in names: continue
        inv=c['inventory']; items=[normalize_item(i,c['name']) for i in inv['items']]
        if len(items)!=inv['record_count'] or len({i['id'] for i in items})!=len(items): raise ValueError('inventory record count or identity mismatch')
        chars.append({'name':c['name'],'jobCode':c['job_code'],'level':c['level'],'gold':c['gold'],'items':items,'source':{k:v for k,v in c.items() if k!='inventory'},'inventoryMetadata':{k:v for k,v in inv.items() if k!='items'}})
    wh=None
    if warehouse:
        d,h=read(warehouse)
        if observation is None or not 0<=observation<len(d['observations']): raise ValueError('explicit warehouse observation required; association is user supplied')
        w=d['observations'][observation]; items=[normalize_item(i,'warehouse',True) for i in w['items']]
        if w.get('partial_item'): items.append(normalize_item(w['partial_item'],'warehouse',True))
        wh={'gold':w.get('warehouse_gold'),'items':items,'sourceSha256':h,'association':'explicit_operator_selection','complete':w.get('complete_warehouse',False),'source':{k:v for k,v in w.items() if k not in ('items','partial_item')}}
    return {'schema':'priston.universal/1','sourceFormat':'RC 3.00','sourceSha256':digest,'completeAccount':False,'characters':chars,'warehouse':wh,'policy':'reset allocation; retain original attributes, skills and quests as evidence; no credentials'}

def main():
    p=argparse.ArgumentParser();p.add_argument('backup');p.add_argument('--character',action='append',required=True);p.add_argument('--warehouse');p.add_argument('--observation',type=int);p.add_argument('--out',required=True);a=p.parse_args()
    d=build(a.backup,a.character,a.warehouse,a.observation)
    with open(a.out,'x',encoding='utf8') as f: json.dump(d,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(f"{len(d['characters'])} personagens; {sum(len(c['items']) for c in d['characters'])} registos; {a.out}")
if __name__=='__main__': main()
