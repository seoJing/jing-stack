"""Exercise goal-first discovery and the actual feature CLI with no provider or network."""

from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
SEARCH = ROOT / 'skills/jing-search'
SCRIPTS = SEARCH / 'scripts'
EXAMPLES = SEARCH / 'examples'
LICENSE = (EXAMPLES / 'LICENSE').read_bytes()


class WorkDir(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(prefix='서비스 확인 ')
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def call(self, script, *args, success=True):
        result = subprocess.run(
            [sys.executable, '-I', '-B', '-S', SCRIPTS / script, *args],
            cwd=self.folder,
            capture_output=True,
            text=True,
            timeout=12,
            env=dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1'),
        )
        self.assertEqual(result.returncode == 0, success, (args, result.stderr, result.stdout[:150]))
        self.assertNotIn('Traceback', result.stderr)
        return result


class Discovery(WorkDir):
    def search(self, *args, **kwargs):
        return self.call('discover.py', *args, **kwargs)

    def test_product_leads_before_library_duplicates_and_star_counts(self):
        repo = dict(full_name='tools/mixer', homepage='https://demo.mixer.dev/', description='Mix audio')
        rows = [
            dict(
                repo, full_name='tools/widget', description='Mix audio component', stargazers_count=999999
            ),
            dict(repo, full_name='tools/dormant', archived=True),
            dict(repo, full_name='tools/internal', visibility='private'),
            dict(repo, full_name='tools/irrelevant', description='Documents'),
            dict(repo, full_name='tools/without-site', homepage='https://github.com/tools/without-site'),
            dict(repo, full_name='tools/duplicate', description='Mix audio', homepage=None),
            repo,
            dict(repo, full_name='Tools/Mixer', homepage=None),
        ]
        catalog = self.folder / 'catalog.json'
        catalog.write_text(json.dumps(dict(items=rows, incomplete_results=True)))
        result = json.loads(self.search('audio mix', '--catalog', catalog).stdout)
        self.assertTrue(result['incomplete'])
        self.assertFalse(result['verified'])
        self.assertEqual(result['candidates'][0]['repo'], 'tools/mixer')
        matches = {row['repo']: row for row in result['candidates']}
        self.assertEqual(len(matches), 4)
        self.assertEqual(matches['tools/widget']['kind'], 'supporting-code')
        self.assertIsNone(matches['tools/without-site']['url'])

    def test_unsafe_addresses_are_never_promoted_or_fetched(self):
        urls = [
            'javascript:alert(1)',
            'https://localhost/',
            'https://127.0.0.1/',
            'https://user@safe.dev/',
            'https://dev.local/',
            'https://safe.dev/?key=token',
            'https://[::1]/',
            'http://some.dev/',
        ]
        rows = [dict(full_name=f'group/audio-{i}', homepage=url) for i, url in enumerate(urls)]
        (self.folder / 'offline').write_text(json.dumps(dict(items=rows)))
        run = self.search('audio', '--catalog', 'offline', '--limit', '12', '--out', 'results')
        self.assertEqual(run.stdout, '')
        result = json.loads((self.folder / 'results').read_text())
        self.assertEqual(len(result['candidates']), len(rows))
        self.assertTrue(all(r['url'] is None for r in result['candidates']))
        self.search('audio', '--catalog', 'offline', '--out', 'results', success=False)

    def test_no_unsolicited_network_or_non_generic_queries(self):
        self.search('export', success=False)
        self.search('export', '--catalog', 'file', '--github', success=False)
        for value in ['org/internal', 'x@y.dev', 'is:private', 'ghp_synthetic', 'https://some.dev', '  ']:
            self.search(value, '--catalog', 'missing', success=False)


@unittest.skipUnless(shutil.which('git') and shutil.which('node'), 'requires Git and Node')
class ProductFeature(WorkDir):
    def setUp(self):
        super().setUp()
        (self.folder / 'about.md').write_text('Demo <https://example.com/>\n')
        (self.folder / 'main.js').write_text('onClick(() => highlight(3))\n')
        (self.folder / 'layer.js').write_text('export function highlight(x) {\n  return x * 2\n}\n')
        (self.folder / 'LICENSE').write_bytes(LICENSE)
        self.git('init', '-q')
        self.git('add', '--', 'main.js', 'layer.js', 'about.md', 'LICENSE')
        self.git('commit', '-qm', 'fixture')
        rev = self.git('rev-parse', 'HEAD')
        self.spec = dict(
            service=dict(
                repo='local',
                revision=rev,
                url='https://example.com/',
                name='Demo',
                license='LICENSE',
                identity=dict(path='about.md'),
            ),
            features={
                'focus': dict(
                    entry='button',
                    stop=['layer'],
                    question='Where?',
                    local='One button',
                    observed='Multiply',
                    take='Offset',
                    leave='Storage',
                    revisit='Sync',
                    probe='Click',
                    unknown='Untested',
                )
            },
            nodes={
                'button': dict(path='main.js', role='caller', match='onClick('),
                'layer': dict(path='layer.js', role='implementation', match='function highlight(', after=2),
                'out': dict(path='never-read.js', role='implementation', match='other'),
            },
            links=[
                {'from': 'button', 'to': 'layer', 'via': 'highlight'},
                {'from': 'layer', 'to': 'out', 'via': 'shouldNotRead'},
            ],
        )

    def git(self, *args):
        return subprocess.check_output(
            [
                'git',
                '-c',
                'core.hooksPath=/dev/null',
                '-c',
                'user.name=Demo',
                '-c',
                'user.email=demo@example.test',
                *args,
            ],
            cwd=self.folder,
            text=True,
            env=dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1'),
        ).strip()

    def inspect(self, *args, **kwargs):
        (self.folder / 'map.json').write_text(json.dumps(self.spec))
        return self.call('feature.py', 'map.json', '--focus', 'focus', *args, **kwargs)

    def test_limits_before_io_then_checks_only_committed_lines(self):
        plan = json.loads(self.inspect('--plan').stdout)
        self.assertEqual(plan['nodes'], ['button', 'layer'])
        self.assertNotIn('never-read.js', plan['paths'])
        self.assertEqual(plan['omitted'], {'nodes': 1, 'edges': 1})
        (self.folder / 'layer.js').write_text('dirty')
        output = self.inspect('--show', '--out', 'report.json')
        self.assertIn('return x * 2', output.stdout)
        report = (self.folder / 'report.json').read_text()
        self.assertNotIn('return x * 2', report)
        self.assertNotIn('never-read', report)
        result = json.loads(report)['sources'][0]
        self.assertEqual(result['product']['tests'], 'not-located')
        self.assertEqual(result['product']['scope'], 'source-only')
        self.assertEqual(result['anchors'][1]['end'], 3)
        self.inspect('--out', 'report.json', success=False)
        self.spec['features']['focus']['stop'] = []
        self.inspect(success=False)

    def test_site_association_and_shared_identifiers_must_exist_in_selected_ranges(self):
        original = self.spec
        for field, change in [
            ('service', {'url': 'https://example.co'}),
            ('service', {'url': 'https://other.dev/'}),
            ('service', {'url': 'https://user@example.com/'}),
            ('service', {'revision': 'main'}),
            ('service', {'identity': {'path': '../about.md'}}),
        ]:
            self.spec = deepcopy(original)
            self.spec[field].update(change)
            self.inspect(success=False)
        self.spec = deepcopy(original)
        for via in ['light', 'return', 'highlighted', '.*', '']:
            self.spec['links'][0]['via'] = via
            self.inspect(success=False)

    def test_scoped_mit_copy_has_one_hash_notice_and_no_executable(self):
        digest = sha256(LICENSE).hexdigest()
        args = ['--into', 'slice', '--mit-sha256', digest]
        self.inspect('--extract', 'out', *args, success=False)
        self.inspect('--extract', 'button', *args, success=False)
        self.inspect('--extract', 'layer', *args[:-1], '0' * 64, success=False)
        dest = self.folder / 'slice'
        self.assertFalse(dest.exists())
        self.inspect('--extract', 'layer', *args)
        self.assertCountEqual([x.name for x in dest.iterdir()], ['excerpt.txt', 'LICENSE', 'origin.json'])
        self.assertEqual((dest / 'LICENSE').read_bytes(), LICENSE)
        origin = json.loads((dest / 'origin.json').read_text())
        payload = (dest / 'excerpt.txt').read_bytes()
        self.assertEqual(sha256(payload).hexdigest(), origin['anchor']['sha256'])
        self.assertNotIn(b'onClick', payload)
        self.assertEqual(origin['anchor']['id'], 'layer')
        if os.name == 'posix':
            self.assertEqual(dest.stat().st_mode & 0o777, 0o700)
            self.assertEqual((dest / 'excerpt.txt').stat().st_mode & 0o111, 0)
        self.inspect('--extract', 'layer', *args, success=False)

    def test_missing_or_different_license_prevents_copy_only(self):
        self.spec['service']['license'] = None
        report = json.loads(self.inspect().stdout)
        self.assertNotIn('licenseSha256', report['sources'][0])
        self.inspect('--extract', 'layer', '--into', 'out', '--mit-sha256', '0' * 64, success=False)
        self.spec['service']['license'] = 'about.md'
        digest = sha256((self.folder / 'about.md').read_bytes()).hexdigest()
        self.inspect('--extract', 'layer', '--into', 'out', '--mit-sha256', digest, success=False)
        self.assertFalse((self.folder / 'out').exists())

    def test_all_real_service_maps_plan_from_an_empty_private_folder(self):
        for file, focuses in [('draftmancer', ['pool', 'reveal', 'origin']), ('pack-forge', ['draw'])]:
            spec = EXAMPLES / (file + '.json')
            for focus in focuses:
                args = [spec, '--focus', focus]
                plan = json.loads(self.call('feature.py', *args, '--plan').stdout)
                ref = json.loads((EXAMPLES / (focus + '.verified.json')).read_bytes())['sources'][0]
                self.assertEqual(plan['revision'], ref['revision'])
                self.assertEqual(plan['nodes'], [a['id'] for a in ref['anchors']])
                self.assertEqual(len(plan['paths']), ref['product']['files'])
                self.assertEqual(plan['omitted'], ref['product']['omitted'])
                if focus in ['origin', 'reveal']:
                    self.assertNotIn('src/Session.ts', plan['paths'])
                self.assertIn('cache miss', self.call('feature.py', *args, success=False).stderr)

    def test_refuses_disconnected_anchors_and_invalid_ranges(self):
        (self.folder / 'duplicate.json').write_text('{"features": {}, "features": {}}')
        duplicate = self.call('feature.py', 'duplicate.json', '--focus', 'focus', '--plan', success=False)
        self.assertIn('Duplicate field', duplicate.stderr)
        source = deepcopy(self.spec)
        for edit in [
            dict(role='test'),
            dict(path='../layer.js'),
            dict(start=1, end=66),
            dict(before=-1),
            dict(after=True),
            dict(match='absent'),
        ]:
            self.spec = deepcopy(source)
            self.spec['nodes']['layer'].update(edit)
            self.inspect(success=False)
        self.spec = deepcopy(source)
        self.spec['features']['focus']['stop'] = ['button']
        self.inspect('--plan', success=False)


@unittest.skipUnless(shutil.which('git'), 'requires Git')
class DirectEvent(WorkDir):
    def setUp(self):
        super().setUp()
        (self.folder / 'views').mkdir()
        for path, body in {
            'views/Panel.vue': '<div @enter="spread" />\nimport { spread } from "../ui";\n',
            'views/Outside.vue': '<div @enter="spread" />\nimport { spread } from "../../ui";\n',
            'ui.ts': 'export function spread(card: Element) {\n  if (card) {\n    move(card)\n  }\n}\n',
            'Main.tsx': (
                '  const reveal = () => {\n    advance()\n  };\n'
                '  <button onClick={reveal}/>\n  <button onClick={again}/>\n'
            ),
        }.items():
            (self.folder / path).write_text(body)
        for args in [
            ('init', '-q'),
            ('add', 'views', 'ui.ts', 'Main.tsx'),
            ('commit', '-qm', 'demo'),
            ('rev-parse', 'HEAD'),
        ]:
            self.rev = subprocess.check_output(
                [
                    'git',
                    '-c',
                    'core.hooksPath=/dev/null',
                    '-c',
                    'user.name=Demo',
                    '-c',
                    'user.email=demo@example.test',
                    *args,
                ],
                cwd=self.folder,
                text=True,
                env=dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1'),
            ).strip()

    def follow(self, path, *args, **kwargs):
        return self.call('follow.py', 'local', self.rev, path, *args, **kwargs)

    def test_vue_follows_only_a_direct_relative_named_import(self):
        args = ['--event', '@enter', '--ext', '.ts']
        raw = self.follow('views/Panel.vue', *args).stdout
        result = json.loads(raw)
        self.assertNotIn('move(card)', raw)
        self.assertEqual(result['status'], 'candidate')
        self.assertEqual(result['links'][0]['via'], 'spread')
        self.assertEqual(result['nodes']['handler']['path'], 'ui.ts')
        self.assertEqual(result['nodes']['handler']['end'], 5)
        self.follow('views/Outside.vue', *args, success=False)
        self.follow('views/Panel.vue', '--event', '@enter', success=False)

    def test_jsx_multiple_handlers_require_selection_and_never_guess(self):
        result = json.loads(self.follow('Main.tsx').stdout)
        self.assertEqual([r['line'] for r in result['bindings']], [4, 5])
        self.follow('Main.tsx', '--event', 'onClick', success=False)
        self.follow('Main.tsx', '--event', 'onClick', '--line', '5', success=False)
        selected = self.follow('Main.tsx', '--event', 'onClick', '--line', '4').stdout
        self.assertEqual(json.loads(selected)['nodes']['handler']['start'], 1)
