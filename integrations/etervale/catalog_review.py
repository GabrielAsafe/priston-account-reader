#!/usr/bin/env python3
"""Read only Etervale's item catalog; compare a portable backup without importing it."""
import argparse
import collections
import contextlib
import json
from pathlib import Path
import sqlite3
import unicodedata


def fold(s):
    return ''.join(c.casefold() for c in unicodedata.normalize('NFKD', s or '') if c.isalnum())


def load_catalog(path):
    path = Path(path).resolve(strict=True)
    with contextlib.closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute('PRAGMA query_only=ON')
        conn.execute('BEGIN')  # consistent snapshot across catalog tables
        # Only public game-item tables; never query account, password or character tables.
        columns = {r['name'] for r in conn.execute('PRAGMA table_info(item_definitions)')}
        wanted = ['spec_class', 'required_level', 'req_level', 'level', 'max_stack', 'unique_item',
                  'weight', 'durability_min', 'durability_max', 'damage_min_min', 'damage_max_max',
                  'defence_min', 'defence_max', 'magic_mastery_min', 'magic_mastery_max']
        optional = ''.join(', d."' + col + '"' for col in wanted if col in columns)
        rows = conn.execute('SELECT d.id, d.item_code AS code, d.variant, d.variant_ordinal, '
                            'i.kind, i.grid_width, i.grid_height' + optional +
                            ' FROM item_definitions d JOIN items i ON i.code=d.item_code ORDER BY d.item_code,d.variant,d.variant_ordinal').fetchall()
        names = collections.defaultdict(dict)
        for r in conn.execute('SELECT definition_id, language, name FROM item_texts ORDER BY definition_id,language'):
            names[r['definition_id']][r['language']] = r['name']
        result = []
        for row in rows:
            item = dict(row)
            item['names'] = names[item.pop('id')]
            result.append(item)
        conn.rollback()
        if not result:
            raise ValueError('Catálogo vazio. Executa WorldImport primeiro.')
        return result


def review(backup, catalog):
    if backup.get('schema') != 'priston.universal/1':
        raise ValueError('Formato universal não suportado')
    regular = {x['code'].upper(): x for x in catalog if x['variant'] == 0}
    by_name = collections.defaultdict(set)
    for k, d in regular.items():
        for name in d['names'].values():
            if fold(name):
                by_name[fold(name)].add(k)
    items = [i for c in backup['characters'] for i in c['items']]
    items += (backup.get('warehouse') or {}).get('items', [])
    grouped = {}
    for item in items:
        k = (item.get('code'), item.get('legacyKey'), item.get('name'))
        group = grouped.setdefault(k, [])
        group.append(item)
    comparisons = []
    for (code, key, name), group in grouped.items():
        key = key.upper() if key else None
        candidate = regular.get(key)
        exact = sorted(by_name.get(fold(name), set())) if name else []
        family = [d for k,d in regular.items() if key and k[:3] == key[:3]]
        if key and key[-2:].isdigit():
            family.sort(key=lambda d: (abs(int(d['code'][-2:])-int(key[-2:])) if d['code'][-2:].isdigit() else 100, d['code']))
        comparisons.append({'source_code':code,'source_name':name,'legacy_key':key,
            'records': [{'id': i['id'], 'raw_count':i.get('rawCount'), 'count':i.get('count'),
                         'spec_mask':i.get('specMask'), 'spec_observed':(i.get('source',{}).get('visual_validation') or {}).get('specialization_label_observed'),
                         'aging':i.get('aging'), 'aging_candidate':i.get('agingCandidate'),
                         'mirror':i.get('mirror',False), 'partial':i.get('partial',False),
                         'source_required_level':((i.get('source',{}).get('stats_candidate') or {}).get('fields') or {}).get('required_level')}
                        for i in group],
            'status': 'candidate_exact_name' if key and key in exact else 'candidate_name_differs' if candidate else 'no_regular_candidate',
            'candidate':candidate, 'exact_name_matches':exact, 'nearby_family_keys':[d['code'] for d in family[:10]]})
    return {'format':'etervale.catalog-review/1','source_record_count':len(items),'regular_catalog_count':len(regular),
            'policy':'read-only; no mappings approved; no accounts or passwords read; catalog names are not identity proof',
            'comparisons':comparisons, 'catalog':catalog}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--db',required=True,type=Path)
    p.add_argument('--backup',required=True,type=Path)
    p.add_argument('--out',required=True,type=Path)
    a=p.parse_args()
    try:
        if a.out.resolve() in (a.db.resolve(),a.backup.resolve()):
            raise ValueError('O relatório não pode substituir a base ou o backup')
        data=review(json.loads(a.backup.read_text(encoding='utf8')),load_catalog(a.db))
        with a.out.open('x',encoding='utf8') as f:
            json.dump(data,f,ensure_ascii=False,indent=2,allow_nan=False)
        print(f"{data['regular_catalog_count']} definições regulares; {data['source_record_count']} registos; relatório: {a.out}")
        for row in data['comparisons']:
            if row['status'] != 'candidate_exact_name':
                dest=(row['candidate'] or {}).get('names',{})
                print(f"{row['source_name']!s:30} {row['legacy_key'] or '-':8} {dest}")
    except (ValueError,OSError,sqlite3.Error,KeyError) as e:
        p.exit(1,f'Erro: {e}\n')

if __name__ == '__main__':
    main()
