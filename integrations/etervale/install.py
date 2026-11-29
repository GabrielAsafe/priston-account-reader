"""Install or safely upgrade the isolated adapter in a local Etervale checkout."""
import argparse
import hashlib
import shutil
from pathlib import Path

ANCHOR = '        "gm-audit" => await ShowAudit(argv),'
LINE = '        "import-universal" => await UniversalImport.Run(argv, provider, accounts, characters, classes),'
# Only the previously published adapters are eligible for automatic replacement.
PREVIOUS = {'6a6152c256b6e45d146f0be6903b072280c5518742a179a3bba04f4f7ad95218',
            'd99ac66074e72a71a867122da4acca4cf1f73116b35123a53d80cf397bcb80e9'}


def install(repo, source=None):
    source = source or Path(__file__).with_name('UniversalImport.cs')
    root = Path(repo) / 'tools/PristonTale.DevAccounts'
    program, adapter = root / 'Program.cs', root / 'UniversalImport.cs'
    s = program.read_text()
    payload = source.read_bytes()
    if LINE in s:
        if s.count(LINE) != 1 or not adapter.is_file():
            raise ValueError('unexpected installed command; inspect manually')
        existing = adapter.read_bytes()
        if existing == payload:
            return 'Already installed'
        if hashlib.sha256(existing).hexdigest() not in PREVIOUS:
            raise ValueError('adapter differs; inspect manually')
        backup = adapter.with_suffix('.cs.original')
        if backup.exists():
            backup = adapter.with_name('UniversalImport.cs.' + hashlib.sha256(existing).hexdigest() + '.original')
        if backup.exists():
            if backup.read_bytes() != existing:
                raise ValueError('adapter backup differs; inspect manually')
        else:
            with backup.open('xb') as f:
                f.write(existing)
        adapter.write_bytes(payload)
        return f'Upgraded; previous adapter saved in {backup.name}; rebuild DevAccounts'
    if s.count(ANCHOR) != 1 or adapter.exists():
        raise ValueError('Unexpected DevAccounts source; inspect manually')
    backup = program.with_suffix('.cs.original')
    if backup.exists():
        raise ValueError('Backup already exists')
    shutil.copyfile(program, backup)
    shutil.copyfile(source, adapter)
    program.write_text(s.replace(ANCHOR, ANCHOR + '\n' + LINE))
    return 'Installed; build DevAccounts before running. Original saved in Program.cs.original'


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('repo', type=Path)
    a = p.parse_args()
    try:
        print(install(a.repo))
    except (ValueError, OSError) as ex:
        p.exit(1, f'{ex}\n')
