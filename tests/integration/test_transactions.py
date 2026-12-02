import fcntl
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('transaction_agent', ROOT / 'scripts/deploy/target_agent.py')
a = importlib.util.module_from_spec(spec); spec.loader.exec_module(a)
REAL_RELOAD = a.reload_components


class TransactionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='hypr-test-home-')
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.worker = a.Worker(self.home)
        self.addCleanup(patch.stopall)
        patch.object(a.Worker, 'compatible', return_value='mock 0.57.2').start()
        patch.object(a.Worker, 'staged_validation', side_effect=self.validate_bytes).start()
        patch.object(a, 'reload_components', return_value=['No active graphical session; runtime skipped']).start()

    def validate_bytes(self, stage, manifest):
        for name, info in manifest['files'].items():
            a.need(a.digest(a.safe(stage / 'files', name)) == info['sha256'], 'Staged checksum mismatch')
        return ['Mock staged semantic validation; checksums verified']

    def stage(self, files=None):
        files = files or {'waybar/config.json':b'{"layer":"top"}\n'}
        info = self.worker.dispatch(dict(action='prepare'))
        directory = Path(info['path'])
        manifest = dict(schema=1, profile='vm', files={})
        for name, data in files.items():
            path = directory / 'files' / name
            path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(data)
            manifest['files'][name] = dict(component='waybar', mode=0o644, sha256=hashlib.sha256(data).hexdigest())
        (directory / 'manifest.json').write_text(json.dumps(manifest))
        return dict(stage=info['stage'], target='test', profile='vm', git={'commit':None,'dirty':True}), directory, manifest

    def deploy(self, files=None):
        request, _, _ = self.stage(files)
        return self.worker.apply(request)

    def test_initial_incremental_and_preserve_unrelated(self):
        unrelated = self.home / '.config/waybar/private.txt'
        unrelated.parent.mkdir(parents=True); unrelated.write_text('private')
        first = self.deploy()
        self.assertEqual(first['changes'], {'waybar/config.json':'create'})
        second = self.deploy()
        self.assertEqual(second['changes'], {})
        result = self.deploy({'waybar/config.json':b'{"layer":"bottom"}\n', 'waybar/new.css':b'* {}\n'})
        self.assertEqual(result['changes']['waybar/new.css'],'create')
        result = self.deploy({'waybar/config.json':b'{"layer":"bottom"}\n'})
        self.assertEqual(result['changes']['waybar/new.css'],'delete')
        self.assertEqual(unrelated.read_text(),'private')

    def test_existing_file_backup_metadata_and_rollback(self):
        path = self.home / '.config/waybar/config.json'
        path.parent.mkdir(parents=True); path.write_bytes(b'old settings')
        path.chmod(0o640)
        result = self.deploy()
        directory = self.worker.backups()[0]
        metadata = a.load(directory / 'metadata.json')
        self.assertEqual(metadata['target'],'test')
        self.assertEqual(metadata['profile'],'vm')
        self.assertEqual(metadata['git'],{'commit':None,'dirty':True})
        self.assertEqual(metadata['before']['waybar/config.json']['mode'],0o640)
        self.worker.rollback({'backup':result['id']})
        self.assertEqual(path.read_bytes(),b'old settings')
        self.assertEqual(path.stat().st_mode & 0o777,0o640)

    def test_rollback_removes_created_files_only(self):
        self.deploy()
        extra = self.home / '.config/waybar/extra'
        extra.write_text('preserve')
        self.worker.rollback({'backup':'latest'})
        self.assertFalse((extra.parent / 'config.json').exists())
        self.assertTrue(extra.exists())

    def test_dry_plan_does_not_create_any_files(self):
        request, directory, manifest = self.stage()
        # Remove staging to compare a clean read-only target.
        import shutil
        shutil.rmtree(self.worker.state)
        before = list(self.home.rglob('*'))
        preview = self.worker.dispatch(dict(action='plan', manifest=manifest))
        self.assertEqual(preview['changes']['waybar/config.json'],'create')
        self.assertEqual(before,list(self.home.rglob('*')))

    def test_failed_transfer_or_checksum_never_applies(self):
        request, directory, _ = self.stage()
        (directory / 'files/waybar/config.json').write_text('truncated')
        with self.assertRaises(ValueError):
            self.worker.apply(request)
        self.assertFalse((self.home / '.config/waybar/config.json').exists())
        self.assertEqual(self.worker.backups(),[])

    def test_failed_staged_validation_preserves_existing(self):
        self.deploy()
        original = (self.home / '.config/waybar/config.json').read_bytes()
        request, _, _ = self.stage({'waybar/config.json':b'bad'})
        with patch.object(self.worker,'staged_validation',side_effect=a.ConfigFailure('invalid')):
            with self.assertRaises(a.ConfigFailure):
                self.worker.apply(request)
        self.assertEqual((self.home / '.config/waybar/config.json').read_bytes(),original)

    def test_runtime_config_failure_automatically_restores(self):
        self.deploy()
        old = self.worker.previous()
        request, _, _ = self.stage({'waybar/config.json':b'new'})
        with patch.object(a,'reload_components',side_effect=[a.ConfigFailure('bad'),['restored']]):
            with self.assertRaises(a.ConfigFailure):
                self.worker.apply(request)
        self.assertEqual(self.worker.previous(),old)
        self.assertEqual(a.load(self.worker.backups()[0]/'metadata.json')['status'],'auto-restored')

    def test_runtime_failure_keeps_journal_for_manual_recovery(self):
        self.deploy()
        request, _, _ = self.stage({'waybar/config.json':b'new'})
        with patch.object(a,'reload_components',side_effect=OSError('disconnected')):
            with self.assertRaises(OSError):
                self.worker.apply(request)
        self.assertTrue(self.worker.pending())
        with self.assertRaises(ValueError):
            self.deploy()
        self.worker.rollback({'backup':'latest'})
        self.assertFalse(self.worker.pending())

    def test_concurrent_apply_and_rollback_lock(self):
        request, _, _ = self.stage()
        with self.worker.lock():
            with self.assertRaises(ValueError):
                self.worker.apply(request)
            with self.assertRaises(ValueError):
                self.worker.rollback({'backup':'latest'})

    def test_symlinks_and_traversal_are_rejected(self):
        outside = self.home / 'outside'; outside.mkdir()
        (self.home / '.config').symlink_to(outside, target_is_directory=True)
        with self.assertRaises(ValueError):
            a.Worker(self.home)
        for name in ('../x','/tmp/x','a//b','a/./b'):
            with self.assertRaises(ValueError):
                a.safe(self.home,name)

    def test_managed_drift_preserved(self):
        self.deploy()
        path = self.home / '.config/waybar/config.json'
        path.write_text('local edit')
        with self.assertRaises(ValueError):
            self.deploy({'waybar/new.css':b'new'})
        with self.assertRaises(ValueError):
            self.worker.rollback({'backup':'latest'})
        self.assertEqual(path.read_text(),'local edit')

    def test_retention_and_non_head_restore(self):
        ids = []
        for i in range(4):
            request, _, _ = self.stage({'waybar/config.json':str(i).encode()})
            request['retain'] = 2
            ids.append(self.worker.apply(request)['id'])
        self.assertEqual(len(self.worker.backups()),2)
        with self.assertRaises(ValueError):
            self.worker.rollback({'backup':ids[-2]})
        self.worker.rollback({'backup':'latest'})
        self.assertEqual((self.home/'.config/waybar/config.json').read_bytes(),b'2')

    def test_corrupt_backup_does_not_modify_configuration(self):
        path = self.home / '.config/waybar/config.json'
        path.parent.mkdir(parents=True); path.write_text('before')
        self.deploy()
        directory = self.worker.backups()[0]
        (directory/'files/waybar/config.json').write_text('corrupt')
        data = path.read_bytes()
        with self.assertRaises(ValueError):
            self.worker.rollback({'backup':'latest'})
        self.assertEqual(path.read_bytes(),data)

    def test_interrupted_rollback_can_resume(self):
        self.deploy()
        self.deploy({'waybar/config.json':b'new','waybar/new.css':b'created'})
        original=a.atomic
        failed=[False]
        def interrupt(path,data,mode=0o600):
            if path==self.home/'.config/waybar/config.json' and not failed[0]:
                failed[0]=True
                original(path,data,mode)
                raise OSError('interrupted during restore')
            return original(path,data,mode)
        with patch.object(a,'atomic',side_effect=interrupt):
            with self.assertRaises(OSError):self.worker.rollback({'backup':'latest'})
        self.assertTrue(self.worker.pending())
        self.worker.rollback({'backup':'latest'})
        self.assertFalse(self.worker.pending())
        self.assertFalse((self.home/'.config/waybar/new.css').exists())
        self.assertEqual((self.home/'.config/waybar/config.json').read_bytes(),b'{"layer":"top"}\n')

    def test_identical_initial_file_is_adopted_and_later_owned(self):
        path=self.home/'.config/waybar/config.json';path.parent.mkdir(parents=True)
        path.write_bytes(b'{"layer":"top"}\n');path.chmod(0o644)
        result=self.deploy()
        self.assertIn('waybar/config.json',result['changes'])
        self.assertIn('waybar/config.json',self.worker.previous()['manifest']['files'])
        self.deploy({'waybar/new.css':b'new'})
        self.assertFalse(path.exists())

    def test_removed_source_for_missing_managed_file_updates_ownership(self):
        self.deploy({'waybar/config.json':b'old','waybar/delete.css':b'delete'})
        (self.home/'.config/waybar/delete.css').unlink()
        result=self.deploy({'waybar/config.json':b'old'})
        self.assertEqual(result['changes']['waybar/delete.css'],'delete')
        self.assertNotIn('waybar/delete.css',self.worker.previous()['manifest']['files'])

    def test_partial_apply_recovers_from_journal(self):
        self.deploy({'waybar/config.json':b'old','waybar/style.css':b'old css'})
        request,_,_=self.stage({'waybar/config.json':b'new','waybar/style.css':b'new css'})
        original=a.atomic
        def fail_second(path,data,mode=0o600):
            if path==self.home/'.config/waybar/style.css':raise OSError('disk write interrupted')
            return original(path,data,mode)
        with patch.object(a,'atomic',side_effect=fail_second):
            with self.assertRaises(OSError):self.worker.apply(request)
        self.assertEqual((self.home/'.config/waybar/config.json').read_bytes(),b'new')
        self.assertEqual((self.home/'.config/waybar/style.css').read_bytes(),b'old css')
        self.worker.rollback({'backup':'latest'})
        self.assertEqual((self.home/'.config/waybar/config.json').read_bytes(),b'old')
        self.assertEqual((self.home/'.config/waybar/style.css').read_bytes(),b'old css')

    def test_ambiguous_session_deploys_without_graphical_commands(self):
        with patch.object(a,'reload_components',side_effect=REAL_RELOAD),patch.object(a,'session',return_value=(None,'Multiple Hyprland instances; set INSTANCE; reload skipped')),patch.object(a,'run') as command:
            result=self.deploy()
        command.assert_not_called()
        self.assertTrue((self.home/'.config/waybar/config.json').is_file())
        self.assertTrue(any('Multiple' in m for m in result['messages']))
