from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
import runpy
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class Install(unittest.TestCase):
    def run_install(self, home, source=ROOT, *args):
        return subprocess.run(
            [sys.executable, '-I', '-B', source / 'install.py', *args],
            cwd=home,
            env=dict(os.environ, CODEX_HOME=str(home)),
            capture_output=True,
        )

    def test_full_suite_with_resources_no_user_data(self):
        with TemporaryDirectory(prefix='한 글 ') as home:
            result = self.run_install(home)
            self.assertEqual(result.returncode, 0, result.stderr)
            root = Path(home) / 'skills'
            expected = (
                'jing-ot jing-setup jing-stack jing-plan jing-search jing-build jing-simplify '
                'jing-verify jing-evidence jing-review jing-ship jing-learn jing-retro jing-blog jing-harness'
            ).split()
            self.assertCountEqual([p.parent.name for p in root.rglob('SKILL.md')], expected)
            for name in expected:
                skill = root / name
                doc = (skill / 'SKILL.md').read_text(encoding='utf-8')
                self.assertTrue(doc.startswith(f'---\nname: {name}\ndescription: '), name)
                ui = (skill / 'agents/openai.yaml').read_text(encoding='utf-8')
                self.assertIn(f'display_name: "{name}"', ui)
                self.assertIn(f'default_prompt: "${name} ', ui)
            self.assertTrue((root / 'jing-stack/gate/review.md').is_file())
            self.assertTrue((root / 'jing-ot/scripts/ot.py').is_file())
            feature = root / 'jing-search/scripts/feature.py'
            example = root / 'jing-search/examples/draftmancer.json'
            self.assertTrue((root / 'jing-stack/upstream/rea/LICENSE').is_file())
            for name in ('traffic.py', 'LICENSE'):
                path = Path('jing-stack/upstream/rae') / name
                self.assertEqual((root / path).read_bytes(), (ROOT / 'skills' / path).read_bytes())
            for name in ('observe.mjs', 'public-ux.mjs', 'ui-reference.mjs'):
                self.assertTrue((root / 'jing-stack/evidence' / name).is_file())
            ui = subprocess.check_output(
                [sys.executable, '-I', '-B', '-S', feature.with_name('ui.py'), '--gap', 'narrow', 'empty'],
                cwd=home, timeout=10,
            )
            self.assertEqual(json.loads(ui)['references']['narrow']['ux'][0]['No'], '71')
            self.assertFalse((root / 'jing-integrate').exists())
            if shutil.which('node'):
                plan = subprocess.check_output(
                    [sys.executable, '-I', '-B', '-S', feature, example, '--focus', 'origin', '--plan'],
                    cwd=home, text=True, timeout=10,
                )
                self.assertEqual(json.loads(plan)['nodes'], ['transition', 'origin'])
            self.assertFalse((root / 'jing-stack/evidence/node_modules').exists())
            self.assertFalse((Path(home) / 'jing-stack/preferences.json').exists())

    def test_stack_uses_installed_skills_and_resolves_their_resources(self):
        with TemporaryDirectory() as home:
            result = self.run_install(home)
            self.assertEqual(result.returncode, 0, result.stderr)
            root = (Path(home) / 'skills').resolve()
            stack = root / 'jing-stack/SKILL.md'
            routes = re.findall(r'\[\$(jing-[a-z-]+)\]\(([^)]+)\)', stack.read_text(encoding='utf-8'))
            stages = {p.name for p in root.iterdir() if p.name != 'jing-stack'}
            self.assertEqual({name for name, _ in routes}, stages)
            for name, link in routes:
                self.assertEqual((stack.parent / link).resolve(), root / name / 'SKILL.md')
            for doc in root.glob('*/SKILL.md'):
                for link in re.findall(r'\]\(([^)]+)\)', doc.read_text(encoding='utf-8')):
                    target = (doc.parent / link.partition('#')[0]).resolve()
                    self.assertTrue(target.is_relative_to(root) and target.is_file(), (doc, link))

    def test_install_instructions_cover_the_same_skills(self):
        docs = (ROOT / 'README.md').read_text(encoding='utf-8')
        links = re.findall(r'\[\$(jing-[a-z-]+)\]\(skills/(jing-[a-z-]+)/SKILL.md\)', docs)
        expected = {p.parent.name for p in (ROOT / 'skills').glob('*/SKILL.md')}
        self.assertCountEqual(links, [(name, name) for name in expected])

    def test_incomplete_release_does_not_install_any_skill(self):
        with TemporaryDirectory() as home:
            release = Path(home) / 'release'
            release.mkdir()
            (release / 'install.py').write_bytes((ROOT / 'install.py').read_bytes())
            for source in (ROOT / 'skills').glob('*/SKILL.md'):
                dest = release / 'skills' / source.parent.name
                (dest / 'agents').mkdir(parents=True)
                (dest / 'SKILL.md').write_bytes(source.read_bytes())
                if source.parent.name != 'jing-verify':
                    (dest / 'agents/openai.yaml').touch()
            result = self.run_install(home, release)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b'jing-verify', result.stderr)
            self.assertFalse((Path(home) / 'skills').exists())

    def test_check_is_read_only_and_exposes_version_drift(self):
        with TemporaryDirectory() as home:
            result = self.run_install(home, ROOT, '--check')
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(len(json.loads(result.stdout)['missing']), 15)
            self.assertEqual(list(Path(home).iterdir()), [])
            self.assertEqual(self.run_install(home).returncode, 0)
            check = self.run_install(home, ROOT, '--check')
            self.assertEqual(check.returncode, 0)
            self.assertEqual(json.loads(check.stdout)['changed'], [])
            stale = Path(home) / 'skills/jing-stack/evidence/review-report.mjs'
            stale.write_text('old')
            check = self.run_install(home, ROOT, '--check')
            self.assertEqual(check.returncode, 1)
            self.assertEqual(json.loads(check.stdout)['changed'], [str(stale.relative_to(Path(home) / 'skills'))])
            self.assertEqual(stale.read_text(), 'old')

    def test_explicit_update_backs_up_old_suite_and_preserves_preferences(self):
        with TemporaryDirectory() as home:
            home = Path(home)
            prefs = home / 'jing-stack/preferences.json'
            prefs.parent.mkdir()
            prefs.write_text('my settings')
            self.assertEqual(self.run_install(home).returncode, 0)
            old = home / 'skills/jing-stack/evidence/review-report.mjs'
            old.write_text('custom')
            (home / 'skills/jing-blog').rename(home / 'not-installed')
            (home / 'skills/jing-harness').rename(home / 'not-installed-yet')
            other = home / 'skills/other'
            other.mkdir()
            update = self.run_install(home, ROOT, '--update')
            self.assertEqual(update.returncode, 0, update.stderr)
            backup = Path(json.loads(update.stdout)['backup'])
            self.assertEqual((backup / 'jing-stack/evidence/review-report.mjs').read_text(), 'custom')
            self.assertEqual(self.run_install(home, ROOT, '--check').returncode, 0)
            self.assertEqual(prefs.read_text(), 'my settings')
            self.assertTrue(other.exists())
            self.assertEqual(json.loads(self.run_install(home, ROOT, '--update').stdout)['backup'], None)
            restore = self.run_install(home, ROOT, '--restore', backup.name)
            self.assertEqual(restore.returncode, 0, restore.stderr)
            self.assertEqual(old.read_text(), 'custom')
            self.assertFalse((home / 'skills/jing-blog').exists())
            self.assertTrue(other.exists())
            self.assertEqual(prefs.read_text(), 'my settings')

    def test_fourteen_skill_upgrade_runs_installed_generator_and_restores_legacy(self):
        with TemporaryDirectory() as home:
            home = Path(home)
            self.assertEqual(self.run_install(home).returncode, 0)
            harness = home / 'skills/jing-harness'
            harness.rename(home / 'removed')
            updated = self.run_install(home, ROOT, '--update')
            self.assertEqual(updated.returncode, 0, updated.stderr)
            self.assertEqual(json.loads(updated.stdout)['installed'], 15)
            if shutil.which('git') and shutil.which('node'):
                repo = home / 'frontend'
                repo.mkdir()
                subprocess.run(['git', 'init', '-q'], cwd=repo, check=True)
                (repo / 'index.html').write_text('<main>test</main>')
                result = subprocess.check_output(['node', harness / 'scripts/create.mjs', 'apply'], cwd=repo)
                self.assertEqual(json.loads(result)['status'], 'created')
                self.assertTrue((repo / '.agent/scripts/harness.mjs').is_file())
            backup = Path(json.loads(updated.stdout)['backup'])
            restored = self.run_install(home, ROOT, '--restore', backup.name)
            self.assertEqual(restored.returncode, 0, restored.stderr)
            self.assertFalse(harness.exists())
            self.assertTrue((home / 'skills/jing-blog/SKILL.md').exists())

    def test_unknown_collisions_and_symlink_targets_are_never_replaced(self):
        with TemporaryDirectory() as home:
            home = Path(home)
            other = home / 'other'
            other.mkdir()
            try:
                (home / 'skills').symlink_to(other, target_is_directory=True)
            except OSError as exc:
                if getattr(exc, 'winerror', None) == 1314:
                    self.skipTest('Windows requires permission to create the test symlink')
                raise
            self.assertNotEqual(self.run_install(home, ROOT, '--update').returncode, 0)
            self.assertEqual(list(other.iterdir()), [])
            (home / 'skills').unlink()
            (home / 'skills').mkdir()
            (home / 'skills/jing-ot').symlink_to(other, target_is_directory=True)
            self.assertNotEqual(self.run_install(home, ROOT, '--update').returncode, 0)
            self.assertTrue((home / 'skills/jing-ot').is_symlink())
            self.assertNotEqual(self.run_install(home, ROOT, '--restore', '../../other').returncode, 0)
            self.assertEqual(list(other.iterdir()), [])

    def test_failed_upgrade_restores_the_previous_suite_automatically(self):
        module = runpy.run_path(str(ROOT / 'install.py'))
        with TemporaryDirectory() as directory:
            root = Path(directory)
            target, source = root / 'active', root / 'new'
            names = ['jing-ot', 'jing-stack']
            for parent in (source, target):
                for name in names:
                    (parent / name).mkdir(parents=True)
                    (parent / name / 'version').write_text(parent.name)
            rename = Path.rename

            def fail_second(path, new):
                if path == source / names[1]:
                    raise PermissionError('cannot install')
                return rename(path, new)

            with patch.object(Path, 'rename', fail_second), self.assertRaises(PermissionError):
                module['swap'](target, source, names, names, root / 'backup')
            for name in names:
                self.assertEqual((target / name / 'version').read_text(), 'active')
                self.assertEqual((source / name / 'version').read_text(), 'new')

    def test_no_partial_install_for_existing_target(self):
        with TemporaryDirectory() as home:
            dest = Path(home) / 'skills/jing-stack'
            dest.mkdir(parents=True)
            (dest / 'mine').touch()
            self.assertNotEqual(self.run_install(home).returncode, 0)
            self.assertTrue((dest / 'mine').exists())
            self.assertFalse((dest.parent / 'jing-ot').exists())
