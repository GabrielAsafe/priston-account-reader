#!/usr/bin/env python3
"""Temporary, reversible authentication diagnostic for local Etervale only."""
import argparse
from pathlib import Path

CHANGES=[
 ('if (string.IsNullOrWhiteSpace(account)', 'System.Console.Error.WriteLine($"[LOGIN DEBUG] ID length={account?.Length ?? 0} Password length={password?.Length ?? 0}");\n        if (string.IsNullOrWhiteSpace(account)'),
 ('if (record is null)', 'System.Console.Error.WriteLine($"[LOGIN DEBUG] Conta encontrada={record is not null}");\n        if (record is null)'),
 ('if (!PasswordHasher.Verify(password, record.PasswordHash))','var passwordOk = PasswordHasher.Verify(password, record.PasswordHash);\n        System.Console.Error.WriteLine($"[LOGIN DEBUG] Senha valida={passwordOk}");\n        if (!passwordOk)')]

def patched(s):
    for old,new in CHANGES:
        if s.count(old)!=1: raise ValueError('Unexpected AuthAppService source')
        s=s.replace(old,new,1)
    return s

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=['install','restore']);p.add_argument('repo',type=Path);a=p.parse_args()
    path=a.repo/'Shared/PristonTale.Application/Services/AuthAppService.cs';backup=path.with_suffix('.cs.login-backup')
    if a.mode=='install':
        s=path.read_text();new=patched(s)
        with backup.open('xb') as f: f.write(path.read_bytes())
        path.write_text(new)
    else:
        if path.read_text()!=patched(backup.read_text()): raise SystemExit('Source changed: restore manually after review')
        path.write_bytes(backup.read_bytes());backup.unlink()
    print('Done; rebuild the local server.')
if __name__=='__main__':main()
