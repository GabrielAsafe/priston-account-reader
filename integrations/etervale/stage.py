"""Never mutates source DB. Creates a fresh SQLite snapshot and runs native import."""
import argparse, getpass, os, sqlite3, subprocess, sys, re
from contextlib import closing
from pathlib import Path

def copy_database(source, target):
    source=Path(source).resolve();target=Path(target).resolve()
    if not source.is_file() or target.exists() or source==target: raise ValueError('source must exist and staging path must be new')
    target.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(target,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
    try:
        with closing(sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)) as src, closing(sqlite3.connect(target)) as dst: src.backup(dst)
    except BaseException:
        target.unlink(missing_ok=True);raise
    return target

def main():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['plan','apply']);p.add_argument('--repo',type=Path,required=True);p.add_argument('--db',type=Path,required=True);p.add_argument('--stage',type=Path,required=True);p.add_argument('--backup',type=Path,required=True);p.add_argument('--account',required=True);p.add_argument('--mapping',type=Path,required=True);p.add_argument('--allow-partial',action='store_true');p.add_argument('--accept-aging-candidates',action='store_true');p.add_argument('--accept-raw-counts',action='store_true');p.add_argument('--accept-recreated-stats',action='store_true');p.add_argument('--overflow-to-warehouse',action='store_true',help='relocate complete records that exceed bag space or weight');a=p.parse_args()
    if a.mode=='apply' and not a.accept_recreated_stats:p.error('apply requires --accept-recreated-stats')
    if not re.fullmatch(r'[A-Za-z0-9._-]{1,20}',a.account):p.error('account: 1–20 ASCII letters, numbers, dot, hyphen or underscore')
    password=None
    if a.mode=='apply':
        password=getpass.getpass('New Etervale password: ')
        if not re.fullmatch(r'[A-Za-z0-9._-]{8,20}',password):p.error('password: 8–20 ASCII letters, numbers, dot, hyphen or underscore')
        if password!=getpass.getpass('Repeat password: '):p.error('password mismatch')
    project=a.repo.resolve()/'tools/PristonTale.DevAccounts/PristonTale.DevAccounts.csproj'
    if not project.is_file():p.error('Etervale DevAccounts not found')
    target=copy_database(a.db,a.stage)
    env=os.environ.copy();env.pop('PT_PG_CONN',None)
    env.update(PRISTON_IMPORT_STAGE='1',PRISTON_OVERFLOW_TO_WAREHOUSE=str(int(a.overflow_to_warehouse)),PRISTON_ALLOW_PARTIAL=str(int(a.allow_partial)),PRISTON_ACCEPT_CANDIDATES=str(int(a.accept_aging_candidates)),PRISTON_ACCEPT_RAW_COUNTS=str(int(a.accept_raw_counts)),PRISTON_ACCEPT_RECREATED_STATS=str(int(a.accept_recreated_stats)))
    args=['dotnet','run','--project',str(project),'-c','Release','--no-build','--','--sqlite',str(target),'import-universal',a.mode,str(a.backup.resolve()),a.account,str(a.mapping.resolve())]
    try: result=subprocess.run(args,cwd=a.repo,env=env,input=(password+'\n') if password is not None else '',text=True,check=False)
    except OSError as ex: print(f'FAILED stage {target}: {ex}',file=sys.stderr);return 1
    if result.returncode: print(f'FAILED stage {target}; discard it; original DB untouched',file=sys.stderr)
    else: print(f'Staging copy: {target}; original DB untouched')
    return result.returncode
if __name__=='__main__':sys.exit(main())
