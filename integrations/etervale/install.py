"""Install the isolated native adapter into a local Etervale checkout."""
import argparse, shutil
from pathlib import Path
p=argparse.ArgumentParser(); p.add_argument('repo',type=Path);a=p.parse_args()
root=a.repo/'tools/PristonTale.DevAccounts'; program=root/'Program.cs'; adapter=root/'UniversalImport.cs'; source=Path(__file__).with_name('UniversalImport.cs')
s=program.read_text(); anchor='        "gm-audit" => await ShowAudit(argv),'; line='        "import-universal" => await UniversalImport.Run(argv, provider, accounts, characters, classes),'
if line in s:
    if adapter.read_bytes()!=source.read_bytes(): raise SystemExit('adapter differs; inspect manually')
    print('Already installed');raise SystemExit(0)
if s.count(anchor)!=1 or adapter.exists(): raise SystemExit('Unexpected DevAccounts source; inspect manually')
backup=program.with_suffix('.cs.original');
if backup.exists(): raise SystemExit('Backup already exists')
shutil.copyfile(program,backup);shutil.copyfile(source,adapter);program.write_text(s.replace(anchor,anchor+'\n'+line));print('Installed; build DevAccounts before running. Original saved in Program.cs.original')
