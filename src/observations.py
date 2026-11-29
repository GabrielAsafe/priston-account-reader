"""Attach operator-transcribed screenshots to a portable backup; never invent missing rows."""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
from visual_pages import merge_pages


def attach(backup, manifest, directory):
    if backup.get('schema')!='priston.universal/1': raise ValueError('unsupported backup')
    if manifest.get('schema')!='priston.visual-pages/1' or not manifest.get('snapshot'): raise ValueError('explicit snapshot required')
    result=copy.deepcopy(backup); kind=manifest['kind']; pages=manifest['pages']
    if not pages: raise ValueError('no pages')
    for page in pages:
        path=(directory/page['photo']).resolve()
        if not path.is_relative_to(directory.resolve()):raise ValueError('photo outside evidence directory')
        if hashlib.sha256(path.read_bytes()).hexdigest()!=page['sha256']:raise ValueError('photo hash mismatch')
    merged=merge_pages(pages,manifest['total'],manifest['capacity'])
    merged.update(snapshot=manifest['snapshot'],evidence=[{'photo':p['photo'],'sha256':p['sha256'],'start_index':p['start_index']} for p in pages],association='explicit_operator_selection')
    if kind=='distributor':
        char=next((c for c in result['characters'] if c['name']==manifest['character']),None)
        if char is None:raise ValueError('character not in backup')
        # Keep original observation separate; no automatic union of snapshots.
        existing=char.setdefault('distributorObservations',[])
        if any(x['snapshot']==merged['snapshot'] for x in existing):raise ValueError('snapshot already attached; supply all pages together')
        existing.append(merged)
    elif kind=='warehouse':
        if result.get('warehouse') is None:raise ValueError('no selected warehouse')
        # A complete visual list does not prove the binary records or gold complete.
        existing=result['warehouse'].setdefault('visualObservations',[])
        if any(x['snapshot']==merged['snapshot'] for x in existing):raise ValueError('snapshot already attached; supply all pages together')
        existing.append(merged)
    else:raise ValueError('unknown observation kind')
    return result,merged


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('backup','manifest','out'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args(); os.umask(0o077)
    try:
        result,merged=attach(json.loads(a.backup.read_text()),json.loads(a.manifest.read_text()),a.manifest.parent)
        with a.out.open('x',encoding='utf8') as f:json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
        print(f"{merged['status']}: {len(merged['entries'])}/{merged['displayed_total']} rows; {merged['missing_entries']} missing")
    except (OSError,ValueError,KeyError,TypeError) as e:p.exit(1,f'{e}\n')

if __name__=='__main__':main()
