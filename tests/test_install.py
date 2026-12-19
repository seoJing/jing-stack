from pathlib import Path
from tempfile import TemporaryDirectory
import os
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Install(unittest.TestCase):
    def run_install(self, home, source=ROOT):
        return subprocess.run([sys.executable, '-I', '-B', source/'install.py'], cwd=home,
                              env=dict(os.environ, CODEX_HOME=home), capture_output=True)

    def test_full_suite_with_resources_no_user_data(self):
        with TemporaryDirectory(prefix='한 글 ') as home:
            result = self.run_install(home)
            self.assertEqual(result.returncode, 0, result.stderr)
            root = Path(home)/'skills'
            expected = ('jing-ot jing-setup jing-stack jing-plan jing-search jing-build jing-simplify '
                        'jing-verify jing-evidence jing-review jing-ship jing-learn jing-retro').split()
            self.assertCountEqual([p.parent.name for p in root.rglob('SKILL.md')], expected)
            for name in expected:
                skill = root/name
                doc = (skill/'SKILL.md').read_text(encoding='utf-8')
                self.assertTrue(doc.startswith(f'---\nname: {name}\ndescription: '), name)
                ui = (skill/'agents/openai.yaml').read_text(encoding='utf-8')
                self.assertIn(f'display_name: "{name}"', ui)
                self.assertIn(f'default_prompt: "${name} ', ui)
            self.assertTrue((root/'jing-stack/gate/review.md').is_file())
            self.assertTrue((root/'jing-ot/scripts/ot.py').is_file())
            self.assertFalse((root/'jing-stack/evidence/node_modules').exists())
            self.assertFalse((Path(home)/'jing-stack/preferences.json').exists())

    def test_stack_uses_installed_skills_and_resolves_their_resources(self):
        with TemporaryDirectory() as home:
            result = self.run_install(home)
            self.assertEqual(result.returncode, 0, result.stderr)
            root = (Path(home)/'skills').resolve()
            stack = root/'jing-stack/SKILL.md'
            routes = re.findall(r'\[\$(jing-[a-z-]+)\]\(([^)]+)\)', stack.read_text(encoding='utf-8'))
            stages = {p.name for p in root.iterdir() if p.name != 'jing-stack'}
            self.assertEqual({name for name, _ in routes}, stages)
            for name, link in routes:
                self.assertEqual((stack.parent/link).resolve(), root/name/'SKILL.md')
            for doc in root.glob('*/SKILL.md'):
                for link in re.findall(r'\]\(([^)]+)\)', doc.read_text(encoding='utf-8')):
                    target = (doc.parent/link).resolve()
                    self.assertTrue(target.is_relative_to(root) and target.is_file(), (doc, link))

    def test_install_instructions_cover_the_same_skills(self):
        docs = (ROOT/'README.md').read_text(encoding='utf-8')
        links = re.findall(r'\[\$(jing-[a-z-]+)\]\(skills/(jing-[a-z-]+)/SKILL.md\)', docs)
        expected = {p.parent.name for p in (ROOT/'skills').glob('*/SKILL.md')}
        self.assertCountEqual(links, [(name, name) for name in expected])

    def test_incomplete_release_does_not_install_any_skill(self):
        with TemporaryDirectory() as home:
            release = Path(home)/'release'
            release.mkdir()
            (release/'install.py').write_bytes((ROOT/'install.py').read_bytes())
            for source in (ROOT/'skills').glob('*/SKILL.md'):
                dest = release/'skills'/source.parent.name
                (dest/'agents').mkdir(parents=True)
                (dest/'SKILL.md').write_bytes(source.read_bytes())
                if source.parent.name != 'jing-verify':
                    (dest/'agents/openai.yaml').touch()
            result = self.run_install(home, release)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b'jing-verify', result.stderr)
            self.assertFalse((Path(home)/'skills').exists())

    def test_no_partial_install_for_existing_target(self):
        with TemporaryDirectory() as home:
            dest = Path(home)/'skills/jing-stack'
            dest.mkdir(parents=True)
            (dest/'mine').touch()
            self.assertNotEqual(self.run_install(home).returncode, 0)
            self.assertTrue((dest/'mine').exists())
            self.assertFalse((dest.parent/'jing-ot').exists())
