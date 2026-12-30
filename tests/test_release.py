"""Exercise the archives a new user receives, without an installed skill or account."""

from hashlib import sha256
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
FILES = (ROOT / 'tools/release-files.txt').read_text(encoding='utf-8').splitlines()


class PackageInputs(unittest.TestCase):
    def test_bundled_ui_hashes_and_repository_only_exclusions(self):
        catalog = json.loads((ROOT / 'skills/jing-stack/upstreams.json').read_bytes())
        for key in ('uipro', 'openui'):
            entry = catalog[key]
            self.assertRegex(entry['rev'], r'^[0-9a-f]{40}$')
            base = f'skills/jing-stack/upstream/{key}/'
            self.assertIn('LICENSE', entry['files'])
            self.assertEqual({p[len(base):] for p in FILES if p.startswith(base)}, set(entry['files']))
            for name, digest in entry['files'].items():
                self.assertEqual(sha256((ROOT / base / name).read_bytes()).hexdigest(), digest)
        self.assertNotIn('files', catalog['transitions'])
        self.assertFalse(any(p.startswith('.agents/') or 'jing-integrate/' in p or 'menu-dropdown.md' in p for p in FILES))

    def test_one_pinned_traffic_adapter_and_notice_without_an_extra_skill(self):
        ref = json.loads((ROOT / 'skills/jing-stack/upstreams.json').read_bytes())['rae']
        self.assertEqual(ref['repo'], 'kalil0321/reverse-api-engineer')
        self.assertRegex(ref['rev'], r'^[0-9a-f]{40}$')
        self.assertEqual(ref['license'], 'MIT')
        self.assertRegex(ref['originalFiles']['src/reverse_api/isolation/traffic.py'], r'^[0-9a-f]{64}$')
        base = 'skills/jing-stack/upstream/rae/'
        self.assertEqual({p[len(base):] for p in FILES if p.startswith(base)}, {'traffic.py', 'LICENSE'})
        for name in ('traffic.py', 'LICENSE'):
            data = (ROOT / base / name).read_bytes()
            self.assertEqual(sha256(data).hexdigest(), ref['files'][name])
        self.assertEqual(sum(name.endswith('/SKILL.md') for name in FILES), 15)

    def test_local_manual_links_resolve_in_the_distributed_tree(self):
        for name in FILES:
            if not name.endswith('.md') or '/upstream/' in name:
                continue
            for link in re.findall(r'\]\(([^) \n]+)\)', (ROOT / name).read_text(encoding='utf-8')):
                if link.startswith(('https://', 'http://', '#')):
                    continue
                target = ((ROOT / name).parent / link.partition('#')[0]).resolve()
                self.assertTrue(target.is_relative_to(ROOT), (name, link))
                self.assertIn(target.relative_to(ROOT).as_posix(), FILES, (name, link))

    def test_template_and_runtime_versions(self):
        version = (ROOT / 'skills/jing-stack/version.txt').read_text(encoding='utf-8').strip()
        for name in ['tools/ui', 'skills/jing-stack/evidence']:
            package = json.loads((ROOT / name / 'package.json').read_bytes())
            lock = json.loads((ROOT / name / 'package-lock.json').read_bytes())
            self.assertEqual(package['version'], version)
            self.assertEqual(lock['packages']['']['version'], version)
            self.assertEqual(lock['version'], version)
        ui = json.loads((ROOT / 'skills/jing-stack/evidence/shadcn.json').read_bytes())
        for key in ('status', 'accent', 'panel', 'frame', 'filter', 'metric'):
            self.assertEqual(ui[key].count('%%JING_CONTENT%%'), 1)
        self.assertNotIn('http://localhost', ui['css'])
        self.assertNotIn('@import', ui['css'])


@unittest.skipUnless(
    os.name == 'posix' and shutil.which('node') and shutil.which('git'),
    'the release workshop requires POSIX, Git and Node',
)
class Bundles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory(prefix='배포 확인 ')
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name).resolve()
        cls.home = cls.root / 'home'
        cls.home.mkdir()
        cls.env = dict(
            PATH=os.environ['PATH'],
            HOME=str(cls.home),
            CODEX_HOME=str(cls.home / 'profile'),
            LANG='en_US.UTF-8',
        )
        for target in ['a', 'b']:
            result = subprocess.run(
                [sys.executable, '-I', '-B', ROOT / 'tools/build_release.py', cls.root / target],
                cwd=cls.root,
                env=cls.env,
                text=True,
                capture_output=True,
                timeout=140,
            )
            if result.returncode:
                raise AssertionError(result.stderr)
        cls.zips = sorted((cls.root / 'a').glob('*.zip'))

    def test_standalone_skill_has_no_suite_runtime_and_bootstraps_a_git_root(self):
        output = self.root / 'standalone'
        subprocess.run([sys.executable, '-I', '-B', ROOT / 'tools/build_release.py', '--harness-only', output],
                       check=True, capture_output=True, env=self.env, cwd=self.root)
        archive, = output.glob('*.zip')
        with ZipFile(archive) as bundle:
            names = [name.removeprefix(archive.stem + '/') for name in bundle.namelist()]
            self.assertEqual([n for n in names if n.endswith('/SKILL.md')], ['skills/jing-harness/SKILL.md'])
            self.assertFalse(any(n.startswith(('skills/jing-stack/', 'demo/', '.agents/')) for n in names))
            self.assertIn('tests/test_harness.py', names)
            self.assertIn('docs/harness-evals.md', names)
            bundle.extractall(self.root)
        project = self.root / archive.stem
        for name in names:
            if not name.endswith('.md'):
                continue
            body = (project / name).read_text(encoding='utf-8')
            for link in re.findall(r'\]\(([^) \n]+)\)', body):
                if link.startswith(('https://', 'http://', '#')):
                    continue
                target = ((project / name).parent / link.partition('#')[0]).resolve()
                self.assertTrue(target.is_relative_to(project) and target.is_file(), (name, link))
        tool = project / 'skills/jing-harness/scripts/create.mjs'
        repo = self.root / 'try-it'
        repo.mkdir()
        subprocess.run(['git', 'init', '-q'], cwd=repo, env=self.env, check=True)
        (repo / 'index.html').write_text('<main>sample</main>')
        result = json.loads(subprocess.check_output(['node', tool, 'apply'], cwd=repo, env=self.env))
        self.assertEqual(result['status'], 'created')
        check = ['node', '.agent/scripts/harness.mjs']
        self.assertEqual(json.loads(subprocess.check_output(check, cwd=repo, env=self.env))['issues'], [])
        self.assertEqual(json.loads(subprocess.check_output(['node', tool, 'apply'], cwd=repo, env=self.env))['created'], [])

    def test_rebuild_identical_and_checksums_complete(self):
        self.assertEqual(len(self.zips), 2)
        records = (self.root / 'a/SHA256SUMS').read_text().splitlines()
        for z in self.zips:
            self.assertEqual(z.read_bytes(), (self.root / 'b' / z.name).read_bytes())
            self.assertIn(sha256(z.read_bytes()).hexdigest() + '  ' + z.name, records)
            with ZipFile(z) as source:
                rows = source.read(z.stem + '/CONTENTS.sha256').decode().splitlines()
                names = set()
                for row in rows:
                    digest, rel = row.split('  ', 1)
                    self.assertTrue(not rel.startswith('/') and '..' not in PurePosixPath(rel).parts)
                    item = z.stem + '/' + rel
                    self.assertEqual(sha256(source.read(item)).hexdigest(), digest)
                    names.add(item)
                self.assertEqual(len(names), len(rows))
                self.assertCountEqual(source.namelist(), [*names, z.stem + '/CONTENTS.sha256'])
                self.assertEqual(sum(p.endswith('/SKILL.md') for p in names), 15)
                self.assertFalse(any('/.agents/skills/' in p or '/jing-integrate/' in p for p in source.namelist()))
                self.assertFalse(
                    any(
                        set(PurePosixPath(p).parts)
                        & {
                            '.git',
                            '.env',
                            '__pycache__',
                            'node_modules',
                            'private',
                            'voice.json',
                            'preferences.json',
                        }
                        for p in names
                    )
                )

    def test_offline_examples_are_real_and_same_in_both_bundles(self):
        def demos(z):
            with ZipFile(z) as source:
                prefix = z.stem + '/demo/'
                return {n[len(prefix) :]: source.read(n) for n in source.namelist() if n.startswith(prefix)}

        first = demos(self.zips[0])
        self.assertEqual(first, demos(self.zips[1]))
        self.assertEqual(
            first,
            {p.removeprefix('demo/'): (ROOT / p).read_bytes() for p in FILES if p.startswith('demo/')},
        )
        for page in ['feature', 'card-qa', 'origin', 'reveal', 'pool', 'draw']:
            self.assertIn(page + '.html', first)
        for link in re.findall('href="([^"]+)"', first['feature.html'].decode()):
            if not link.startswith('https://'):
                self.assertIn(link, first)
        self.assertIn(b'Copyright (c) 2020 Yoann Maret-Verdant', first['feature.html'])
        self.assertIn(b'react-card-flip', first['reveal.html'])
        self.assertIn(b'Draw Next', first['draw.html'])
        for link in re.findall('href="([^"]+)"', first['index.html'].decode()):
            self.assertIn(link, first)
        a, b, pr = [json.loads(first[n + '.json']) for n in ('qa-1', 'qa-2', 'pr')]
        self.assertEqual(a['base'], b['base'])
        self.assertNotEqual(a['candidate'], b['candidate'])
        self.assertEqual(pr['candidate'], b['candidate'])
        self.assertEqual(pr['review']['rounds'], 2)
        self.assertEqual(pr['review']['original'], a['candidate'])
        self.assertTrue(pr['example'])
        self.assertEqual(a['scope']['max_rounds'], 3)
        self.assertEqual(b['cases'][-1]['observed'], 'False')
        self.assertNotIn(b'%%JING_CONTENT%%', b''.join(first.values()))

    def test_card_evidence_belongs_to_the_packaged_example(self):
        with ZipFile(self.zips[0]) as archive:
            prefix = self.zips[0].stem + '/demo/'
            feature = archive.read(prefix + 'feature.html')
            report = archive.read(prefix + 'card-qa.html').decode()
        spec = json.loads((ROOT / 'docs/examples/card-qa.json').read_bytes())
        self.assertIn(b'href="card-qa.html"', feature)
        self.assertEqual(sha256(feature).hexdigest(), spec['candidate'])
        self.assertIn('name="jing-candidate" content="' + spec['candidate'] + '"', report)
        self.assertEqual(report.count('src="data:image/png;base64,'), 4)
        self.assertIn('data-total="not-run">1<', report)
        self.assertNotIn('name="jing-plan"', report)

    def test_local_plugin_targets_the_same_skills_and_resources(self):
        z = next(p for p in self.zips if 'marketplace' in p.name)
        with ZipFile(z) as source:
            catalog = json.loads(source.read(z.stem + '/.agents/plugins/marketplace.json'))
            (item,) = catalog['plugins']
            self.assertEqual(item['source'], {'source': 'local', 'path': './plugins/jing-stack'})
            start = z.stem + '/plugins/jing-stack/'
            manifest = json.loads(source.read(start + 'plugin.json'))
            legacy = json.loads(source.read(start + '.codex-plugin/plugin.json'))
            self.assertEqual(legacy['name'], manifest['name'])
            self.assertEqual(legacy['interface'], manifest['extensions']['com.openai']['interface'])
            for name in FILES:
                if name.startswith('skills/'):
                    self.assertEqual(source.read(start + name), (ROOT / name).read_bytes(), name)

    def test_stale_github_demo_stops_release_before_writing_archives(self):
        z = next(p for p in self.zips if 'marketplace' not in p.name)
        with ZipFile(z) as source:
            source.extractall(self.root / 'stale')
        checkout = self.root / 'stale' / z.stem
        target = self.root / 'unpublished'
        for name, message in [
            ('demo/feature.html', 'Rebuild and review the offline demo: demo/feature.html'),
            ('tools/ui/feature.template', 'Card demo changed.'),
            ('docs/assets/card-390-after.png', 'Review the changed workshop image: card-390-after.png'),
        ]:
            with self.subTest(name=name):
                file = checkout / name
                original = file.read_bytes()
                file.write_bytes(b'outdated sample')
                result = subprocess.run(
                    [sys.executable, '-I', '-B', checkout / 'tools/build_release.py', target],
                    cwd=self.root,
                    env=self.env,
                    text=True,
                    capture_output=True,
                    timeout=140,
                )
                file.write_bytes(original)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)
                self.assertFalse(target.exists())

    def test_install_packaged_files_only_and_reject_changed_release(self):
        z = next(p for p in self.zips if 'marketplace' not in p.name)
        with ZipFile(z) as source:
            source.extractall(self.root)
        folder = self.root / z.stem

        def install(*args):
            return subprocess.run(
                [sys.executable, '-I', '-B', folder / 'install.py', *args],
                cwd=self.root,
                env=self.env,
                capture_output=True,
                text=True,
                timeout=20,
            )

        (folder / 'skills/jing-blog/personal.md').write_text('private fixture')
        self.assertEqual(install().returncode, 0)
        check = install('--check')
        self.assertEqual(check.returncode, 0, check.stderr)
        self.assertTrue(json.loads(check.stdout)['matches'])
        self.assertFalse((self.home / 'profile/skills/jing-blog/personal.md').exists())
        (folder / 'skills/jing-blog/SKILL.md').write_text(
            (folder / 'skills/jing-blog/SKILL.md').read_text() + '\n'
        )
        changed = install('--update')
        self.assertNotEqual(changed.returncode, 0)
        self.assertIn('checksum mismatch', changed.stderr)
        self.assertFalse((self.home / 'profile/jing-stack/backups').exists())


if __name__ == '__main__':
    unittest.main()
