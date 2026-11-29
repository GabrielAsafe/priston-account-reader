"""Generate review-only proposals from a real catalog and per-item visual evidence.
No mapping is automatically approved; no source records are edited.
"""
import argparse
import json
import os
from collections import defaultdict
from pathlib import Path
from catalog_review import fold, load_catalog, review

# Candidates from the previous catalogue comparison; not equivalence assertions.
ALIASES = {
    'colar encantado +3': ('OA116', 'Rune Amulet +3'),
    'cajado negro': ('WM127', 'Astral Staff'),
    'asa extrema': ('QW106', 'Lost wing'),
    'core': ('EC104', 'Ether Core'),
    'força mágica tera(3h)': ('FO163', 'Magic Tera Force(3H) lvl-100'),
    'alma negra': ('OM122', 'Ebony Manes'),
}
ALIASES = {fold(k):v for k,v in ALIASES.items()}
CLASSES = {fold(k):v for k,v in {'Fighter':1,'Lutador':1,'Mechanician':2,'Mecânico':2,'Archer':3,'Arqueira':3,'Pikeman':4,'Pike':4,'Atalanta':5,'Knight':6,'Cavaleiro':6,'Magician':7,'Mago':7,'Priestess':8,'Sacerdotisa':8,'Assassin':9,'Assassina':9,'Shaman':10,'Xamã':10,'Martial Artist':11}.items()}


def propose(backup, catalog, mapping, evidence=()):
    comparisons = review(backup, catalog)['comparisons']
    items = {i['id']:i for c in backup['characters'] for i in c['items']}
    items.update({i['id']:i for i in (backup.get('warehouse') or {}).get('items',[])})
    regular = {d['code'].upper():d for d in catalog if d['variant']==0}
    observed = defaultdict(set)
    labels = {}
    def observe(i, label):
        cls = CLASSES.get(fold(label))
        mask = i.get('specMask')
        if cls is None or type(mask) is not int or mask<=0: raise ValueError('unknown class label or missing raw mask')
        observed[mask].add(cls)
        if i['id'] in labels and labels[i['id']] != cls: raise ValueError('conflicting item specialization evidence')
        labels[i['id']] = cls
    for i in items.values():
        label=(i.get('source',{}).get('visual_validation') or {}).get('specialization_label_observed')
        if label and fold(label) in CLASSES and i.get('specMask'): observe(i,label)
    for e in evidence:
        i=items[e['id']]
        if e['code']!=i.get('code') or e['mask']!=i.get('specMask') or not e.get('reference'):
            raise ValueError('specialization evidence does not match source record')
        observe(i,e['label'])
    proposals=[]
    for group in comparisons:
        for row in group['records']:
            i=items[row['id']]; key=group['legacy_key']; override=mapping.get(i['id'],mapping.get(i.get('code'),{})); key=override.get('key',key)
            key=key.upper() if key else None
            dest=regular.get(key); exact=group['exact_name_matches']; suggestions=[]
            if dest and key in exact: suggestions.append({'key':key,'reason':'same legacy key and normalized catalog name'})
            if len(exact)==1 and exact[0]!=key: suggestions.append({'key':exact[0],'reason':'unique normalized name; different code; verify identity'})
            alias=ALIASES.get(fold(i.get('name')))
            if dest and ((alias and alias[0]==key and alias[1] in dest['names'].values()) or (fold(i.get('name'))=='core' and key in ('EC101','EC104') and 'Ether Core' in dest['names'].values())):
                suggestions.append({'key':key,'reason':'historical bilingual candidate; inspect level, variant and function before approval'})
            mask=i.get('specMask'); known=observed.get(mask,set())
            spec={'mask':mask,'existing_override':override.get('specClass'),'observed_class':labels.get(i['id']),
                  'class_candidate':next(iter(known)) if len(known)==1 else None,'conflicting_classes':sorted(known) if len(known)>1 else [],
                  'status':'direct_visual' if i['id'] in labels else 'mask_candidate_only' if len(known)==1 else 'conflict' if known else 'unknown'}
            if i.get('mirror') or i.get('partial'): suggestions=[]
            proposals.append({'id':i['id'],'source_code':i.get('code'),'source_name':i.get('name'),'source_level':row['source_required_level'],
                              'current_override':override,'candidate':dest,'suggestions':suggestions,'specialization':spec,
                              'blocked_source':bool(i.get('mirror') or i.get('partial'))})
    return {'schema':'etervale.pending-review/1','policy':'review only; no mapping generated or approved; mask candidates are not proven across items',
            'mask_evidence':{str(k):sorted(v) for k,v in sorted(observed.items())},'records':proposals,
            'distributor_records':review_distributor(backup,catalog)}



def review_distributor(backup, catalog):
    """Name-only proposals for visual stacks; never convert them to inventory items."""
    by_name=defaultdict(set)
    regular={d['code'].upper():d for d in catalog if d['variant']==0}
    for key,d in regular.items():
        for name in d['names'].values():
            if fold(name):by_name[fold(name)].add(key)
    result=[]
    for c in backup['characters']:
        for snapshot in c.get('distributorObservations',[]):
            for item in snapshot['entries']:
                name=item['name']; exact=sorted(by_name[fold(name)])
                alias=ALIASES.get(fold(name)); suggestions=[{'key':k,'reason':'normalized name only'} for k in exact]
                if alias and alias[0] in regular and alias[1] in regular[alias[0]]['names'].values() and alias[0] not in exact:
                    suggestions.append({'key':alias[0],'reason':'bilingual candidate; effect and duration must be verified'})
                result.append({'character':c['name'],'snapshot':snapshot['snapshot'],'entry_index':item['entry_index'],
                               'name':name,'quantity':item['quantity'],'expires_in_days_at_capture':item.get('expires_in_days_at_capture'),
                               'suggestions':suggestions,'status':'review_only_not_imported'})
    return result


def approve(backup, catalog, mapping, approvals):
    """Merge explicit record-specific approvals into a new mapping, retaining old fields."""
    items = {i['id']:i for c in backup['characters'] for i in c['items']}
    items.update({i['id']:i for i in (backup.get('warehouse') or {}).get('items',[])})
    keys={d['code'].upper() for d in catalog if d['variant']==0}
    result=dict(mapping); seen=set()
    for a in approvals:
        ident=a['id']; i=items[ident]
        if ident in seen or i.get('partial') or i.get('mirror') or a['source_code']!=i.get('code') or a['mask']!=i.get('specMask') or not a.get('reason'):
            raise ValueError('duplicate, incomplete or mismatched approval')
        seen.add(ident)
        previous=result.get(ident,result.get(i.get('code'),{}))
        if 'previous_mapping' in a and a['previous_mapping']!=previous:
            raise ValueError('stale previous mapping; regenerate review')
        override={**previous,**a['mapping']}
        if override.get('key') not in keys or set(override)-{'key','count','aging','specClass'}:
            raise ValueError('invalid mapping key or fields')
        for field,lo,hi in [('count',1,10000),('aging',0,20),('specClass',0,11)]:
            if field in override and (type(override[field]) is not int or not lo<=override[field]<=hi):raise ValueError('invalid '+field)
        result[ident]=override
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('db','backup','mapping','out'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--spec-evidence',type=Path);p.add_argument('--approvals',type=Path,help='explicit per-record decisions; output a new mapping instead of proposals')
    a=p.parse_args(); os.umask(0o077)
    try:
        backup=json.loads(a.backup.read_text());catalog=load_catalog(a.db);mapping=json.loads(a.mapping.read_text())
        data=approve(backup,catalog,mapping,json.loads(a.approvals.read_text())) if a.approvals else propose(backup,catalog,mapping,json.loads(a.spec_evidence.read_text()) if a.spec_evidence else [])
        with a.out.open('x',encoding='utf8') as f:json.dump(data,f,ensure_ascii=False,indent=2,allow_nan=False)
        print(f"New approved mapping: {a.out}" if a.approvals else f"{len(data['records'])} records; {len(data['mask_evidence'])} visually observed masks; review only: {a.out}")
    except (OSError,ValueError,KeyError,TypeError) as e:p.exit(1,f'{e}\n')

if __name__=='__main__':main()
