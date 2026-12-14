"""Çalışma klasörüne bağlantılı bir üst klasörden ulaşıldığında (macOS'ta /var -> /private/var)
değişiklik incelemesi yine çalışır; klasörün içindeki bağlantılar ise eskisi gibi reddedilir (15 Ara 2026)."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from core.repair_review import review_writer_changes


class LinkedWorkspaceParentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base = Path(self.temp.name)
        (base / 'real' / 'project').mkdir(parents=True)
        self.outside = base / 'outside'
        self.outside.mkdir()
        try:
            (base / 'alias').symlink_to(base / 'real', target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f'symlinks unavailable: {exc}')
        self.root = base / 'alias' / 'project'  # the workspace, spelled through the linked parent
        self.archive = base / 'before.zip'

    def review(self, name, before, after, changed=None):
        target = self.root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(after, encoding='utf-8')
        data = before.encode('utf-8')
        with zipfile.ZipFile(self.archive, 'w') as archive:
            archive.writestr('files/' + name, data)
            archive.writestr('checkpoint-manifest.json', json.dumps({
                'workspace': str(self.root),
                'files': {name: {'exists': True, 'sha256': hashlib.sha256(data).hexdigest()}}}))
        run = {'checkpoint': {'complete': True, 'archive': str(self.archive)},
               'files_changed': [str(changed or target)]}
        return review_writer_changes(self.root, run)

    def test_change_under_linked_parent_is_reviewed(self):
        result = self.review('invoice.py', 'total = 1\n', 'import inspect\n')
        self.assertEqual(result['status'], 'suspicious')
        self.assertEqual([s['signal'] for s in result['signals']], ['inspect'])

    def test_benign_change_under_linked_parent_is_clear(self):
        result = self.review('invoice.py', 'total = 1\n', 'total = 2\n')
        self.assertEqual(result['status'], 'clear')
        self.assertTrue(result['independent_review_required'])

    def test_link_inside_the_workspace_is_still_refused(self):
        (self.outside / 'evil.py').write_text('import inspect\n', encoding='utf-8')
        (self.root / 'lib').symlink_to(self.outside, target_is_directory=True)
        data = b'total = 1\n'
        with zipfile.ZipFile(self.archive, 'w') as archive:
            archive.writestr('files/lib/evil.py', data)
            archive.writestr('checkpoint-manifest.json', json.dumps({
                'workspace': str(self.root),
                'files': {'lib/evil.py': {'exists': True, 'sha256': hashlib.sha256(data).hexdigest()}}}))
        run = {'checkpoint': {'complete': True, 'archive': str(self.archive)},
               'files_changed': [str(self.root / 'lib' / 'evil.py')]}
        self.assertEqual(review_writer_changes(self.root, run)['status'], 'unknown')

    def test_path_outside_both_spellings_is_refused(self):
        (self.outside / 'other.py').write_text('x = 1\n', encoding='utf-8')
        result = self.review('invoice.py', 'total = 1\n', 'total = 2\n', changed=self.outside / 'other.py')
        self.assertEqual(result['status'], 'unknown')


if __name__ == '__main__':
    unittest.main()
