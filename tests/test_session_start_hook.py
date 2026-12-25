import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / 'skills' / 'taskboard'
HOOK = SKILL / 'hooks' / 'session_start.py'
CLI = SKILL / 'scripts' / 'taskboard'


class SessionStartTest(unittest.TestCase):
    def invoke(self, cwd, payload=None):
        data = json.dumps({'cwd': str(cwd), 'hook_event_name': 'SessionStart',
                           'source': 'startup'}) if payload is None else payload
        result = subprocess.run([sys.executable, str(HOOK)], input=data,
                                text=True, capture_output=True, check=True)
        self.assertEqual(result.stderr, '')
        if not result.stdout:
            return ''
        return json.loads(result.stdout)['hookSpecificOutput']['additionalContext']

    def init(self, d):
        subprocess.run([sys.executable, str(CLI), 'init'], cwd=d, check=True,
                       capture_output=True, text=True)

    def test_uninitialized_project_is_silent_and_read_only(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / 'TASKS.md').write_text('not a board')
            self.assertEqual(self.invoke(root), '')
            self.assertFalse((root / '.taskboard').exists())

    def test_snapshot_matches_cli_root_and_only_generated_region(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.init(root)
            subprocess.run([sys.executable, str(CLI), 'add', 'Important task'],
                           cwd=root, check=True, capture_output=True)
            taskfile = root / 'TASKS.md'
            taskfile.write_text('Unrelated text before\n' + taskfile.read_text()
                                + '\nUnrelated text after')
            nested = root / 'subdir'
            nested.mkdir()
            before = taskfile.read_bytes()
            context = self.invoke(nested)
            self.assertIn('Important task', context)
            self.assertIn('project initialized', context)
            self.assertNotIn('Unrelated text', context)
            self.assertEqual(taskfile.read_bytes(), before)
            self.assertFalse((nested / '.taskboard').exists())

    def test_missing_snapshot_hint_no_regeneration(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.init(root)
            (root / 'TASKS.md').unlink()
            self.assertIn('snapshot unavailable', self.invoke(root))
            self.assertFalse((root / 'TASKS.md').exists())

    def test_disabled_or_alternate_target_skips_stale_snapshot(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.init(root)
            cfg = root / '.taskboard' / 'config.json'
            original = json.loads(cfg.read_text())
            for override in ({'auto_sync': False}, {'context_file': ['OTHER.md']}):
                cfg.write_text(json.dumps({**original, **override}))
                self.assertEqual(self.invoke(root), '')

    def test_bad_input_and_oversized_snapshot_do_not_block(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.init(root)
            self.assertEqual(self.invoke(root, 'invalid json'), '')
            self.assertEqual(self.invoke(root, '{}'), '')
            (root / 'TASKS.md').write_text('x' * 70000)
            self.assertIn('snapshot unavailable', self.invoke(root))

    def test_bundled_templates(self):
        for name in ('claude-code', 'codex'):
            template = json.loads((HOOK.parent / (name + '.json')).read_text())
            entry = template['hooks']['SessionStart'][0]
            self.assertIn('startup', entry['matcher'])
            self.assertIn('resume', entry['matcher'])
            self.assertIn('compact', entry['matcher'])
            self.assertEqual(entry['hooks'][0]['type'], 'command')
            self.assertEqual(entry['hooks'][0]['command'], '__TASKBOARD_SESSION_START_COMMAND__')


if __name__ == '__main__':
    unittest.main()
