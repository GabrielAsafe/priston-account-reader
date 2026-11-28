import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'integrations/etervale'))
import install
import stage


class AdapterUpgradeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name)
        self.root = self.repo / 'tools/PristonTale.DevAccounts'
        self.root.mkdir(parents=True)
        self.program = self.root / 'Program.cs'
        self.adapter = self.root / 'UniversalImport.cs'
        self.source = self.repo / 'new.cs'
        self.source.write_text('new adapter')
        self.program.write_text(install.ANCHOR + '\n')

    def test_install_idempotent(self):
        before = self.program.read_bytes()
        install.install(self.repo, self.source)
        self.assertEqual(self.program.with_suffix('.cs.original').read_bytes(), before)
        self.assertEqual(install.install(self.repo, self.source), 'Already installed')
        self.assertEqual(self.adapter.read_text(), 'new adapter')

    def test_upgrade_known_adapter(self):
        import hashlib
        old = b'previous adapter'
        self.program.write_text(install.LINE)
        self.adapter.write_bytes(old)
        with patch.object(install, 'PREVIOUS', {hashlib.sha256(old).hexdigest()}):
            install.install(self.repo, self.source)
        self.assertEqual(self.adapter.with_suffix('.cs.original').read_bytes(), old)
        self.assertEqual(self.adapter.read_text(), 'new adapter')
        self.assertEqual(self.program.read_text(), install.LINE)

    def test_refuse_modified_adapter(self):
        self.program.write_text(install.LINE)
        self.adapter.write_text('local edits')
        with self.assertRaises(ValueError):
            install.install(self.repo, self.source)
        self.assertEqual(self.adapter.read_text(), 'local edits')
        self.assertFalse(self.adapter.with_suffix('.cs.original').exists())

    def test_overflow_flag_explicit_and_inherited_env_ignored(self):
        (self.root / 'PristonTale.DevAccounts.csproj').touch()
        args = ['stage.py', 'plan', '--repo', str(self.repo), '--db', str(self.repo/'src.db'),
                '--stage', str(self.repo/'stage.db'), '--backup', str(self.repo/'backup.json'),
                '--account', 'demo', '--mapping', str(self.repo/'map.json')]
        for enabled in (False, True):
            with self.subTest(enabled=enabled), patch.object(sys, 'argv', args + (['--overflow-to-warehouse'] if enabled else [])), \
                    patch.object(stage, 'copy_database', return_value=self.repo/'stage.db'), \
                    patch.object(stage.subprocess, 'run') as run, \
                    patch.dict(os.environ, {'PRISTON_OVERFLOW_TO_WAREHOUSE': '1'}):
                run.return_value.returncode = 0
                self.assertEqual(stage.main(), 0)
                self.assertEqual(run.call_args.kwargs['env']['PRISTON_OVERFLOW_TO_WAREHOUSE'], str(int(enabled)))
