#!/usr/bin/env python3
"""Check or reset a local staging account; never print password or password hash."""
import argparse, base64, getpass, hashlib, hmac, re, secrets, sqlite3
from contextlib import closing
from pathlib import Path


def encode(password):
    salt=secrets.token_bytes(16)
    key=hashlib.pbkdf2_hmac('sha256',password.encode(),salt,100000,32)
    return 'pbkdf2-sha256$100000$'+base64.b64encode(salt).decode()+'$'+base64.b64encode(key).decode()


def verify(password, encoded):
    scheme, rounds, salt, expected=encoded.split('$')
    if scheme!='pbkdf2-sha256': raise ValueError('Unsupported password scheme')
    expected=base64.b64decode(expected,validate=True)
    return hmac.compare_digest(expected,hashlib.pbkdf2_hmac('sha256',password.encode(),base64.b64decode(salt,validate=True),int(rounds),len(expected)))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=['check','reset']);p.add_argument('--db',type=Path,required=True);p.add_argument('--account',required=True)
    p.add_argument('--source-db',type=Path,help='original database, required for reset');a=p.parse_args()
    path=a.db.resolve(strict=True)
    if a.mode=='reset' and (a.source_db is None or path==a.source_db.resolve(strict=True) or path.samefile(a.source_db)):
        p.error('reset requires a separate staging DB and --source-db; stop server first')
    with closing(sqlite3.connect(path.as_uri()+'?mode='+('ro' if a.mode=='check' else 'rw'),uri=True)) as db:
        row=db.execute('SELECT id,user_id,password_hash,is_blocked FROM accounts WHERE user_id=?',(a.account,)).fetchone()
        if row is None: raise SystemExit('Conta não encontrada')
        print('Conta:',row[1], '\nBloqueada:',bool(row[3]))
        print('Personagens:',db.execute('SELECT name,level FROM characters WHERE account_id=?',(row[0],)).fetchall())
        password=getpass.getpass('Senha atual: ' if a.mode=='check' else 'Nova senha: ')
        compatible=bool(re.fullmatch(r'[A-Za-z0-9._-]{1,20}',password))
        print('Compatível com o cliente:',compatible)
        if a.mode=='check':
            ok=verify(password,row[2]);print('Senha válida:',ok);return 0 if ok else 1
        if not compatible or len(password)<8 or password!=getpass.getpass('Repetir senha: '): raise SystemExit('Senha incompatível ou confirmação divergente')
        with db:
            cursor=db.execute('UPDATE accounts SET password_hash=? WHERE id=?',(encode(password),row[0]))
            if cursor.rowcount!=1: raise RuntimeError('Unexpected row count')
        print('Conta atualizada; personagens intactas.')
    return 0

if __name__=='__main__': raise SystemExit(main())
