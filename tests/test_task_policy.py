import os
import sys
import tempfile
import unittest
from pathlib import Path

from core.task_policy import (PERMISSIONS, TaskPolicyError, agent_ceiling, check_scope, may_spawn, normalize,
                              resolve_permission)


class TaskPolicyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "Proje"
        self.root.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def reason(self, call, *args):
        with self.assertRaises(TaskPolicyError) as caught:
            call(*args)
        return caught.exception.reason

    def test_levels_are_ordered_narrow_to_broad(self):
        self.assertEqual(PERMISSIONS, ("read-only", "project", "full"))

    def test_inherit_takes_the_narrower_of_parent_and_ceiling(self):
        self.assertEqual(resolve_permission("full", None, "project"), "project")
        self.assertEqual(resolve_permission("project", "inherit", "full"), "project")

    def test_explicit_broader_than_parent_is_denied(self):
        self.assertEqual(self.reason(resolve_permission, "read-only", "project", "full"), "escalation_denied")

    def test_explicit_broader_than_agent_is_denied(self):
        self.assertEqual(self.reason(resolve_permission, "full", "full", "project"), "capability_denied")

    def test_narrower_request_is_kept(self):
        self.assertEqual(resolve_permission("full", "read-only", "full"), "read-only")

    def test_unknown_permission_is_read_only(self):
        self.assertEqual(normalize("admin"), "read-only")
        self.assertEqual(normalize(None), "read-only")
        self.assertEqual(resolve_permission("admin", None, "full"), "read-only")
        # An unknown request never widens anything either.
        self.assertEqual(resolve_permission("full", "admin", "full"), "read-only")

    def test_scope_inside(self):
        check_scope(str(self.root), str(self.root / "src"))
        check_scope(str(self.root), str(self.root) + os.sep)  # trailing separator of this platform
        check_scope(str(self.root), None)

    @unittest.skipUnless(sys.platform == "win32", "Windows paths ignore case")
    def test_scope_ignores_case_on_windows(self):
        check_scope(str(self.root), str(self.root).upper() + "\\src\\")

    def test_scope_outside_parent_dir_and_sibling_prefix(self):
        for target in (str(self.root / ".." / "x"), str(self.root) + "2", "D:\\baska" if sys.platform == "win32"
                       else "/baska"):
            self.assertEqual(self.reason(check_scope, str(self.root), target), "outside_scope", target)

    def test_only_the_lead_spawns(self):
        may_spawn("lead")
        self.assertEqual(self.reason(may_spawn, "worker"), "not_lead")

    def test_agent_ceiling(self):
        self.assertEqual(agent_ceiling("codex"), "full")
        self.assertEqual(self.reason(agent_ceiling, "grok"), "unknown_agent")

    def test_errors_are_turkish(self):
        with self.assertRaises(TaskPolicyError) as caught:
            resolve_permission("read-only", "full", "full")
        self.assertIn("yetki", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
