import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock

import gui
from core.source_verification import verify_changed_python
from core.task_outcome import stop_summary


class PassiveEvidenceTests(unittest.TestCase):
    def test_parsing_never_executes_project_code(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'sample.py'
            path.write_text('raise RuntimeError("must never execute")\n', encoding='utf-8')
            result = verify_changed_python(folder, [str(path)])
            self.assertEqual(result['status'], 'VERIFIED')
            self.assertEqual(result['level'], 'SOURCE/STATIC')
            self.assertFalse(result['tests_executed']); self.assertFalse(result['goal_accepted'])

    def test_invalid_syntax_is_failed_without_copying_source_into_error(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'bad.py'; path.write_text('private_value = (\n', encoding='utf-8')
            result = verify_changed_python(folder, [str(path)])
            self.assertEqual(result['status'], 'FAILED')
            self.assertNotIn('private_value', json.dumps(result))
            self.assertEqual(result['files'][0]['line'], 1)

    def test_incomplete_removed_large_or_outside_files_never_pass(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); (root/'good.py').write_text('x = 1\n')
            for paths, options in ((['removed.py'], {}), (['good.py'], {'warning':'inventory incomplete'}),
                                    ([str(root.parent/'outside.py')], {}), (['good.py'], {'max_bytes':2})):
                with self.subTest(paths=paths):
                    self.assertEqual(verify_changed_python(folder, paths, **options)['status'], 'NOT TESTED')

    def test_writer_host_receipt_detects_invalid_python_and_releases_lock(self):
        from tests.test_multi_agent_service import MultiAgentServiceTests
        from core.workspace_checkpoint import snapshot_workspace_files
        service, runtime, _ = MultiAgentServiceTests().make_service()
        runtime.get.return_value = {'id':'run', 'status':'completed', 'files_changed':[]}
        with tempfile.TemporaryDirectory() as folder:
            before = snapshot_workspace_files(folder)
            (Path(folder)/'bad.py').write_text('broken = (\n')
            service._writers['key'] = {'owner':'run'}
            service._watch_writer('key', 'run', runtime, folder, before)
            result = service.get_run('run')
            self.assertEqual(result['source_validation']['status'], 'FAILED')
            self.assertNotIn('key', service._writers)

    def test_human_summary_keeps_internal_reason_out_of_primary_text(self):
        text = stop_summary('blocked: foreground changed (user takeover)')
        self.assertIn('odağı', text); self.assertNotIn('foreground', text)
        self.assertIn('anlamına gelmez', stop_summary('completed'))


class ActualJavaScriptTests(unittest.TestCase):
    def node(self, source):
        result = subprocess.run(['node', '-e', source], capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
