from pathlib import Path
from tempfile import TemporaryDirectory
import os
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Install(unittest.TestCase):
    def run_install(self, home):
        return subprocess.run([sys.executable,'-I','-B',ROOT/'install.py'], cwd=home,
                              env=dict(os.environ, CODEX_HOME=home), capture_output=True)

    def test_two_skills_with_resources_no_user_data(self):
        with TemporaryDirectory(prefix='한 글 ') as home:
            result = self.run_install(home)
            self.assertEqual(result.returncode, 0, result.stderr)
            root = Path(home)/'skills'
            self.assertEqual(sorted(p.parent.name for p in root.rglob('SKILL.md')), ['jing-ot','jing-stack'])
            self.assertTrue((root/'jing-stack/gate/review.md').is_file())
            self.assertTrue((root/'jing-ot/scripts/ot.py').is_file())
            self.assertFalse((root/'jing-stack/evidence/node_modules').exists())
            self.assertFalse((Path(home)/'jing-stack/preferences.json').exists())

    def test_no_partial_install_for_existing_target(self):
        with TemporaryDirectory() as home:
            dest = Path(home)/'skills/jing-stack'
            dest.mkdir(parents=True)
            (dest/'mine').touch()
            self.assertNotEqual(self.run_install(home).returncode, 0)
            self.assertTrue((dest/'mine').exists())
            self.assertFalse((dest.parent/'jing-ot').exists())
