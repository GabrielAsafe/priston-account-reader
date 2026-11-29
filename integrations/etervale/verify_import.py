"""Read-only audit of a freshly applied staging DB against its native apply report.
Compare before playing: subsequent legal inventory/attribute changes invalidate the baseline.
"""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
import json
import os
from pathlib import Path
import re
import sqlite3


def item_code(key):
    if not re.fullmatch(r'[A-Z]{2}[A-Z0-9][0-9]{2}',key):raise ValueError('invalid catalog key')
    third=int(key[2]) if key[2].isdigit() else ord(key[2])-ord('A')+10
    return (((ord(key[0])-65)*26+ord(key[1])-65)*36+third+1)*256+int(key[3:])


def report_from_log(text):
    if 'Imported into staging database only; account has normal player permissions.' not in text:
        raise ValueError('successful apply marker missing')
    decoder=json.JSONDecoder()
    for m in re.finditer(r'\{\s*"mode"\s*:',text):
        try:r,_=decoder.raw_decode(text[m.start():])
        except ValueError:continue
        if r.get('mode')=='apply' and 'decisions' in r:return r
    raise ValueError('native apply report not found (plan is insufficient)')


def saved_items(text):
    d=json.loads(text)
    if d==[] or d=={}:return []
    if d['Version']!=1:raise ValueError('unsupported saved item version')
    return d['Items']


def audit(db, account, report):
    if report.get('mode')!='apply':raise ValueError('apply report required')
    expected=defaultdict(Counter); actual=defaultdict(Counter); errors=[]; ids=set(); details=[]
    spec_audit=report.get('reportVersion',1)>=2
    def signature(code,aging,mask=None):
        if not spec_audit:return (code,aging)
        if type(mask) is not int or not 0<=mask<=0xffffffff:raise ValueError('invalid or absent native specialization mask')
        return (code,aging,mask)
    chars={c['Name']:c for c in report['characters']}
    for d in report['decisions']:
        if d['Status']!='ready':continue
        dest=d['Destination']; owner=d['Id'].rsplit(':',1)[0] if dest=='character' else 'warehouse'
        if dest not in ('character','warehouse','overflow-warehouse') or (dest=='character' and owner not in chars):raise ValueError('unknown destination')
        expected[owner][signature(item_code(d['Key']),d['Aging'],d.get('JobSpecMask'))]+=d['Count']
    def collect(owner,items):
        for i in items:
            id=i['InstanceId']
            if id in ids:errors.append('duplicate instance ID')
            ids.add(id)
            if type(i['Count']) is not int or i['Count']<1:errors.append('invalid saved count')
            # SavedItem defaults JobSpecMask to zero; absent is legal only for saved data.
            actual[owner][signature(i['Code'],i['UpgradeLevel'],i.get('JobSpecMask',0))]+=i['Count']
    with closing(sqlite3.connect(Path(db).resolve(strict=True).as_uri()+'?mode=ro',uri=True)) as conn:
        conn.row_factory=sqlite3.Row;conn.execute('PRAGMA query_only=ON');conn.execute('BEGIN')
        a=conn.execute('SELECT id,gm_level,is_blocked FROM accounts WHERE user_id=?',(account,)).fetchone()
        if not a:raise ValueError('account missing')
        if a['gm_level'] or a['is_blocked']:errors.append('account not a normal unblocked player')
        rows=conn.execute('SELECT name,level,tier,stat_points,money,life,mana,stamina,inventory,equipment,skills FROM characters WHERE account_id=?',(a['id'],)).fetchall()
        if set(r['name'] for r in rows)!=set(chars):errors.append('character roster mismatch')
        for row in rows:
            name=row['name'];c=chars.get(name)
            if c is None:continue
            for column,field in [('level','Level'),('tier','Tier'),('stat_points','StatPoints'),('money','Money'),('life','Life'),('mana','Mana'),('stamina','Stamina')]:
                if row[column]!=c[field]:errors.append(f'{name}: {column} mismatch')
            if c['CarriedWeight']>c['MaxWeight'] or any(c[k]!=c['Max'+k] for k in ('Life','Mana','Stamina')):errors.append(f'{name}: invalid reported weight/vitals')
            skills=json.loads(row['skills'])
            if skills['Points']!=c['SkillPoints'] or skills['ElitePoints']!=c['EliteSkillPoints']:errors.append(f'{name}: skill points mismatch')
            items=saved_items(row['inventory'])+saved_items(row['equipment']);collect(name,items)
            details.append({'name':name,'saved_stacks':len(items),'planned_weight':c['CarriedWeight'],'planned_max_weight':c['MaxWeight']})
        wh=conn.execute('SELECT money,items FROM warehouses WHERE account_id=?',(a['id'],)).fetchone()
        w=report.get('warehouse')
        if (wh is None)!=(w is None):errors.append('warehouse presence mismatch')
        if wh is not None:
            items=saved_items(wh['items']);collect('warehouse',items)
            if w is not None and (wh['money']!=w['Money'] or len(items)!=w['Count'] or w['Weight']>w['MaxWeight'] or w['Count']>w['MaxItems']):errors.append('warehouse totals mismatch')
        conn.rollback()
    for owner in set(expected)|set(actual):
        if expected[owner]!=actual[owner]:errors.append(f'{owner}: item code/count/aging'+('/specialization' if spec_audit else '')+' mismatch')
    return {'schema':'etervale.import-audit/1','ok':not errors,'errors':errors,'characters':details,'saved_unique_instances':len(ids),'specialization_checked':spec_audit,'scope':'fresh DB vs apply report; aggregates by code/aging'+('/native specialization mask' if spec_audit else '')+'; not an in-game test or original specialization verification'}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--db',required=True,type=Path);p.add_argument('--account',required=True);p.add_argument('--apply-log',required=True,type=Path);p.add_argument('--out',required=True,type=Path);a=p.parse_args();os.umask(0o077)
    try:
        r=audit(a.db,a.account,report_from_log(a.apply_log.read_text()))
        with a.out.open('x',encoding='utf8') as f:json.dump(r,f,indent=2,ensure_ascii=False)
        print('PASS' if r['ok'] else 'FAIL',a.out);return 0 if r['ok'] else 1
    except (OSError,ValueError,KeyError,TypeError,sqlite3.Error) as e:p.exit(1,f'{e}\n')
if __name__=='__main__':raise SystemExit(main())
