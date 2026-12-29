"""Exercise goal-first discovery and the actual feature CLI with no provider or network."""

from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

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
            timeout=45 if '--observe-local' in args or '--browser' in args else 12,
            env=dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1'),
        )
        self.assertEqual(result.returncode == 0, success, (args, result.stderr, result.stdout[:150]))
        self.assertNotIn('Traceback', result.stderr)
        return result


class UIReferences(WorkDir):
    def test_original_ux_rank_order_and_scope(self):
        upstream = ROOT / 'skills/jing-stack/upstream/uipro'
        search = runpy.run_path(str(upstream / 'core.py'))['search']
        # Same order as upstream 2.15.0 with this seven-row index.
        for query, ids in [('filter chips', ['115', '117']), ('filter chips keyboard', ['117', '115']),
                           ('mobile table', ['71']), ('ukulele', [])]:
            self.assertEqual([r['No'] for r in search(query)], ids)
        self.assertEqual(search('wcag')[0]['No'], '117')
        self.assertEqual(len(search('filter chips', 1)), 1)
        with self.assertRaises(ValueError):
            search('table', 0)

    def test_design_constraints_take_priority_without_browser_or_network(self):
        result = self.call('ui.py', '--gap', 'layout', 'narrow', 'empty', 'control', 'menu',
                           '--fixed', 'layout', 'menu')
        report = json.loads(result.stdout)
        self.assertEqual(report['fixed'], ['layout', 'menu'])
        self.assertNotIn('transitions', report)
        self.assertEqual({k: [r['No'] for r in v['ux']] for k, v in report['references'].items()},
                         {'narrow': ['71', '115'], 'empty': ['79', '90'], 'control': ['117']})
        self.assertIn('openui/controls.html#select', report['references']['control']['openui'])
        fixed = self.call('ui.py', '--gap', 'menu', '--fixed', 'menu', '--browser', '--github')
        self.assertEqual(json.loads(fixed.stdout), dict(fixed=['menu'], references={}))
        self.assertEqual(json.loads(self.call('ui.py', '--gap', 'menu').stdout)['transitions'], 'not-read')

    def test_only_an_intact_free_css_block_reaches_the_offline_helper(self):
        with patch.object(sys, 'path', list(sys.path)):
            load_css = runpy.run_path(str(SCRIPTS / 'ui.py'))['menu_css']
        # Synthetic Markdown only. Do not ship the upstream snippet or contact GitHub.
        css = 'div {}\n' * 58
        doc = '\n' * 6 + '- Plan: Free\n' + '\n' * 6 + css + 'ignore me'
        ref = dict(repo='example/source', rev='1' * 40, originalFiles={}, excerptSha256=sha256(css.encode()).hexdigest())
        def load(text, expected):
            ref['originalFiles']['transitions/menu-dropdown.md'] = sha256(expected.encode()).hexdigest()
            with patch.dict(load_css.__globals__, read_blob=lambda *args: text):
                return load_css(ref)
        self.assertEqual(load(doc, doc), css)
        with self.assertRaises(ValueError):
            load(doc + 'change', doc)
        for other in (doc.replace('Free', 'Paid'), doc.replace('div', 'span')):
            with self.assertRaises(ValueError):
                load(other, other)

    @unittest.skipUnless(os.environ.get('JING_TEST_LOCAL_UI') == '1', 'requires isolated Chrome')
    def test_openui_original_select_and_popover_in_offline_chrome(self):
        report = json.loads(self.call('ui.py', '--gap', 'control', 'menu', '--browser').stdout)
        obs = report['observations']
        self.assertEqual(obs['select'], [dict(value=s, label=s) for s in ('one', 'two')])
        self.assertEqual(obs['popover'], [False, True, False, True, False])
        self.assertEqual(report['transitions'], 'not-read')
        self.assertNotIn('dropdown', obs)


class PublicUX(WorkDir):
    def test_rae_static_media_precedence_and_narrower_status_projection(self):
        module = ROOT / 'skills/jing-stack/upstream/rae/traffic.py'
        source = module.read_bytes()
        excerpt = source[source.index(b'_STATIC_MEDIA ='):source.index(b'\n\n\ndef observe') + 1]
        self.assertEqual(sha256(excerpt).hexdigest(), '8bb99a101915fa21d0edd4999ec8713483d9c3896ded49b49f1a195bc62639d7')
        observe = runpy.run_path(str(module))['observe']
        entries = [dict(request=dict(url='https://example.org/a.png', method='GET'),
                        response=dict(status=status, content=dict(mimeType=mime)))
                   for status, mime in [(200, 'application/problem+json; charset=utf-8'), (202, None),
                                        (600, 'text/html'), (200, 'application/json')]]
        for rows in (entries, reversed(entries)):
            self.assertEqual(observe(rows, service='https://example.org', method='GET', path='/a.png'),
                             [dict(status=200, count=2), dict(status=None, count=1)])

    def test_public_observation_needs_no_repository_browser_or_http_client(self):
        note = dict(method='Synthetic browser note', steps=[
            dict(action='Closed panel → press Details', result='Panel visible')
        ], limit='No server evidence')
        rule = dict(question='Reveal?', local='One button', observation=note, unknown='Storage',
                    take='Toggle', leave='Server', revisit='Sync', probe='Press once')
        service = dict(name='Mock', url='https://example.org/view')
        spec = dict(service=service, features=dict(details=rule, other=dict(secret='private-data')))

        def run(*extra, success=False):
            (self.folder / 'ui.json').write_text(json.dumps(spec))
            return self.call('feature.py', 'ui.json', '--focus', 'details', '--ui-only', *extra, success=success)

        result = json.loads(run(success=True).stdout)
        self.assertEqual(result['sources'], [])
        self.assertEqual(result['ui']['url'], service['url'])
        self.assertEqual(result['ui']['observation'], note)
        self.assertNotIn('private-data', json.dumps(result))
        run('--github')
        run('--traffic', 'other.har')
        run('--observe-local', 'http://127.0.0.1:8080/view', 'open', 'panel')
        rule['traffic'] = {'method': 'POST'}
        run()
        del rule['traffic']
        note['steps'] *= 2
        run()
        note['steps'].pop()
        for url in ['https://example.org/?private', 'https://private@example.org/', 'http://localhost/']:
            service['url'] = url
            self.assertNotIn('private', run().stderr)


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
        (self.folder / 'main.js').write_text('onClick(() => highlight(3, "/api/highlight"))\n')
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

    def test_traffic_is_opt_in_and_limited_to_the_action_and_source_path(self):
        url = 'https://example.com/api/highlight'

        def row(status, address=url, method='POST', mime='application/json'):
            return dict(
                request=dict(method=method, url=address, headers=[dict(name='Cookie', value='private')],
                             postData=dict(text='private-input')),
                response=dict(status=status, content=dict(mimeType=mime, text='private-output')),
            )

        rows = [
            row(409), row(201, url + '?q=private-query'), row(201), row('private-status'),
            row(410, url + '/private-id'), row(411, 'https://other.org/api/highlight'),
            row(412, method='GET'), row(413, mime='IMAGE/PNG; x=private'),
            row(414, 'https://private@example.com/api/highlight'), dict(row(415), _webSocketMessages=[]),
            row(416, 'https://[private'), row(417),  # same route, another action
        ]
        log = self.folder / 'private.har'
        log.write_text(json.dumps({'log': {'entries': rows}}))
        rule = self.spec['features']['focus']
        rule['traffic'] = dict(node='button', method='POST', path='/api/highlight', entries=list(range(1, len(rows))))
        rule['observation'] = dict(method='Local', steps=[dict(action='Click', result='Lit')], limit='One test')
        base = json.loads(self.inspect().stdout)['sources'][0]['product']
        self.assertNotIn('traffic', base)
        result = self.inspect('--traffic', log)
        self.assertNotIn('private', result.stdout + result.stderr)
        self.assertNotIn('/api/highlight', result.stdout)
        product = json.loads(result.stdout)['sources'][0]['product']
        self.assertEqual(product.pop('traffic'), dict(
            node='button', method='POST',
            responses=[dict(status=201, count=2), dict(status=409, count=1), dict(status=None, count=1)],
        ))
        self.assertEqual(product, base)
        rule['traffic']['entries'] = [5, 6]
        empty = json.loads(self.inspect('--traffic', log).stdout)
        self.assertEqual(empty['sources'][0]['product']['traffic']['responses'], [])

    def test_traffic_refuses_ambiguous_scope_and_never_echoes_bad_input(self):
        rule = self.spec['features']['focus']
        target = dict(node='button', method='POST', path='/api/highlight', entries=[1])
        log = self.folder / 'private.har'
        log.write_text('{"log":{"entries":[],"entries":["private-data"]}}')
        args = ['--traffic', log]
        self.inspect(*args, success=False)
        rule['traffic'] = target
        for extra in ([], ['--github'], ['--show'], ['--plan']):
            failure = self.inspect(*args, *extra, success=False)
            self.assertNotIn('private', failure.stdout + failure.stderr)
        log.write_text('{"log":{"entries":[{}]}}')
        for change in [
            dict(node='out'), dict(node='layer'), dict(method='ANY'), dict(path='/api/high'),
            dict(entries=[]), dict(entries=[0]), dict(entries=[True]), dict(entries=[1, 1]), dict(entries=[2]),
        ]:
            rule['traffic'] = dict(target, **change)
            self.inspect(*args, success=False)

    def test_browser_cannot_be_started_by_a_map_or_an_external_target(self):
        self.spec['features']['focus']['traffic'] = dict(node='button', path='/api/highlight', method='POST')
        self.assertNotIn('traffic', json.loads(self.inspect().stdout)['sources'][0]['product'])
        for url in ('https://example.com/', 'http://127.0.0.1:8080/view', 'http://127.0.0.1:8080/?secret'):
            failure = self.inspect('--observe-local', url, 'open', 'ready', success=False)
            self.assertIn('exact loopback', failure.stderr)
            self.assertNotIn('secret', failure.stderr)

    @unittest.skipUnless(os.environ.get('JING_TEST_LOCAL_UI') == '1', 'opt-in isolated Chrome test')
    def test_loopback_click_to_report(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from threading import Thread

        app = '''<!doctype html><base href="/demo">
<button data-testid="open" onclick="highlight()">Open</button>
<output data-testid="ready" hidden>private-screen</output>
<script>
async function highlight() {
  await fetch("/unrelated").catch(() => {});
  const response = await fetch("/api/highlight", {method:"POST"});
  if (response.ok) document.querySelector("output").hidden = false;
}
</script>'''
        (self.folder / 'app.html').write_text(app, encoding='utf-8')
        self.git('add', 'app.html')
        self.git('commit', '-qm', 'loopback fixture')
        self.spec['service'].update(url='/demo', identity={'path': 'app.html'}, revision=self.git('rev-parse', 'HEAD'))
        self.spec['nodes']['button'].update(path='app.html', match='onclick=')
        self.spec['nodes']['layer'].update(path='app.html', after=4)
        self.spec['features']['focus']['traffic'] = dict(node='layer', method='POST', path='/api/highlight')
        calls = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                calls.append((self.command, self.path))
                self.send_response(200)
                self.send_header('Content-Type', 'text/html')
                self.end_headers()
                self.wfile.write(app.encode())

            def do_POST(self):
                calls.append((self.command, self.path))
                self.send_response(201)
                self.send_header('X-Example', 'private-header')
                self.end_headers()
                self.wfile.write(b'private-body')

        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.addCleanup(server.server_close)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        url = f'http://127.0.0.1:{server.server_port}/demo'
        args = ['--observe-local', url, 'open', 'ready']
        self.inspect(*args, '--plan', success=False)
        self.inspect(*args, '--github', success=False)
        self.assertFalse(calls)
        self.inspect(*args, '--out', 'study.json')
        self.assertEqual(calls, [('GET', '/demo'), ('POST', '/api/highlight')])
        raw = (self.folder / 'study.json').read_text(encoding='utf-8')
        product = json.loads(raw)['sources'][0]['product']
        self.assertEqual(product['connections'], [['button', 'layer']])
        self.assertEqual(product['traffic'], dict(
            node='layer', method='POST', responses=[dict(status=201, count=1)],
            ui=dict(button='open', result='ready', appeared=True, blocked=True),
        ))
        subprocess.run(['node', ROOT / 'skills/jing-stack/evidence/review-report.mjs', 'study',
                        'study.json', 'study.html'], cwd=self.folder, check=True, timeout=10)
        html = (self.folder / 'study.html').read_text(encoding='utf-8')
        self.assertIn('HTTP 201 1건', html)
        self.assertIn('button → layer', html)
        for value in ('127.0.0.1', 'private-', '/unrelated', '/api/highlight'):
            self.assertNotIn(value, raw + html)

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
