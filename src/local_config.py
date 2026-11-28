#!/usr/bin/env python3
"""Read explicit local configuration; export only account and server name."""
import argparse,json,re
from pathlib import Path

def read_config(path):
    with Path(path).open('rb') as f:b=f.read(65537)
    if len(b)>65536:raise ValueError('configuration too large')
    out={}
    for line in b.decode('cp1252',errors='replace').splitlines():
        m=re.fullmatch(r'\s*"(Account|ServerName)"\s+"([^"\r\n]*)"\s*',line,re.I)
        if m:out[m[1].lower()]=m[2]
    return out
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('file',type=Path);a=p.parse_args();print(json.dumps(read_config(a.file),ensure_ascii=False,indent=2))
