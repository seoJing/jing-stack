"""Run with python3 -I -B .agents/skills/jing-integrate/tests/test_upstreams.py."""
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
import importlib.util
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch


SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/upstreams.py'
SPEC = importlib.util.spec_from_file_location('upstreams', SCRIPT)
tool = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tool)
OLD, NEW = 'a' * 40, 'b' * 40
ITEM = dict(repo='org/lib', rev=OLD, license='MIT', kind='port', track='head', usage='test only',
            local=[], verify=[], watch=['lib.py'], originalFiles={'other.py': '0' * 64})


def comparison(files):
    return {'status': 'ahead', 'base_commit': {'sha': OLD}, 'files': files}


def run_check(result, **fields):
    get = Mock(side_effect=[[{'sha': NEW}], result, {'truncated': True}])
    return tool.check(dict(ITEM, **fields), online=True, diff=True, get=get)


class Repository(unittest.TestCase):
    def test_registered_files_and_locked_direct_dependencies(self):
        catalog = json.loads((tool.ROOT / 'skills/jing-stack/upstreams.json').read_bytes())
        for key, item in catalog.items():
            with self.subTest(key=key):
                self.assertIn(item['kind'], ('port', 'vendored', 'external', 'on-demand', 'build', 'reference'))
                self.assertIn(item['track'], ('head', 'release', 'npm', 'manual'))
                self.assertTrue(item['usage'] and item['local'] and item['verify'])
                row = tool.check(item)
                self.assertNotIn('error', row)
                self.assertEqual(row['local_issues'], [])
        for path in ('tools/ui/package-lock.json', 'skills/jing-stack/evidence/package-lock.json'):
            pkg = json.loads((tool.ROOT / path).read_bytes())['packages']['']
            direct = pkg.get('dependencies', {}) | pkg.get('devDependencies', {})
            self.assertCountEqual([item['npm'] for item in catalog.values() if item.get('lock') == path], list(direct))


class Inventory(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.inventory = self.root / 'skills/jing-stack/upstreams.json'
        self.inventory.parent.mkdir(parents=True)
        self.inventory.write_text(json.dumps({'one': ITEM, 'two': ITEM}), encoding='utf-8')
        root = patch.object(tool, 'ROOT', self.root)
        root.start()
        self.addCleanup(root.stop)
        network = patch.object(tool, 'HTTPSConnection')
        self.connect = network.start()
        self.addCleanup(network.stop)

    def test_offline_default_no_write_or_partial_key_lookup(self):
        before = self.inventory.read_bytes()
        with redirect_stdout(StringIO()) as text:
            tool.main([])
        self.assertIn('one | port | org/lib', text.getvalue())
        with redirect_stdout(StringIO()) as text:
            tool.main(['check', 'two', '--diff', '--json'])
        result = json.loads(text.getvalue())
        self.assertEqual(list(result), ['two'])
        self.assertEqual(result['two']['related'], 'unknown')
        self.assertNotIn('after', result['two']['diff'][0])
        for args in (['list', '--online'], ['check', '--on'], ['check', '--online', 'one', 'missing']):
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                tool.main(args)
        self.assertEqual(before, self.inventory.read_bytes())
        self.connect.assert_not_called()

    def test_anonymous_no_redirect_and_failure_is_per_upstream(self):
        conn = self.connect.return_value
        response = Mock(status=200)
        response.read.return_value = json.dumps([{'sha': OLD}]).encode()
        conn.getresponse.side_effect = [Mock(status=302), response]
        with patch.dict(os.environ, {'GITHUB_TOKEN': 'private', 'HTTPS_PROXY': 'private'}):
            with redirect_stdout(StringIO()) as text:
                tool.main(['check', '--online', '--json'])
        result = json.loads(text.getvalue())
        self.assertEqual(result['one']['error'], 'HTTP 302')
        self.assertEqual(result['two']['related'], 'same')
        self.assertEqual(conn.request.call_count, 2)
        self.connect.assert_called_with('api.github.com', timeout=12)
        conn.request.assert_called_with('GET', '/repos/org/lib/commits?per_page=1',
                                        headers={'User-Agent': 'jing-integrate', 'Accept': 'application/json'})
        self.assertNotIn('private', text.getvalue())

    def test_local_hashes_lock_and_manual_entries(self):
        (self.root / 'module.py').write_bytes(b'test\r\n')
        lock = self.root / 'lock.json'
        packages = {'': {'devDependencies': {'x': '1'}}, 'node_modules/x': {'version': '1'}}
        lock.write_text(json.dumps({'packages': packages}), encoding='utf-8')
        item = dict(ITEM, track='manual', npm='x', version='1', local=['module.py'], lock='lock.json',
                    files={'module.py': sha256(b'test\n').hexdigest()})
        self.assertEqual(tool.check(item, online=True)['normalized'], ['module.py'])
        self.connect.assert_not_called()
        packages['node_modules/x']['version'] = '2'
        lock.write_text(json.dumps({'packages': packages}), encoding='utf-8')
        (self.root / 'module.py').write_bytes(b'local edit')
        issues = tool.check(dict(item, verify=['../private']))['local_issues']
        self.assertCountEqual(issues, ['missing or unsafe: ../private', 'lock version: x', 'SHA256 mismatch: module.py'])

    def test_missing_truncated_divergent_and_unwatched_are_unknown(self):
        docs = {'filename': 'README.md', 'status': 'modified'}
        for result in (TimeoutError(), {}, comparison([docs] * 300), dict(comparison([]), truncated=True),
                       dict(comparison([]), status='diverged'), comparison([{'status': 'renamed', 'filename': 'new'}])):
            row = run_check(result)
            self.assertIn('error', row)
            self.assertEqual((row['revision'], row['related'], row['license_status']), ('changed', 'unknown', 'unknown'))
        self.assertEqual(run_check(comparison([docs]), watch=[], originalFiles={})['related'], 'unknown')
        self.assertEqual(run_check(comparison([docs]), files=['README.md'])['related'], 'changed')
        self.assertEqual(run_check(comparison([docs]), reference_files=['README.md'])['related'], 'changed')

    def test_large_comparison_uses_only_complete_trees_and_scoped_notices(self):
        def tree(value):
            return dict(truncated=False, tree=[
                dict(path='lib.py', mode='100644', sha=value),
                dict(path='other.py', mode='100644', sha=OLD),
                dict(path='unrelated/LICENSE', mode='100644', sha=value),
            ])
        large = comparison([dict(filename='docs', status='modified')] * 300)
        get = Mock(side_effect=[[{'sha': NEW}], large, tree(OLD), tree(NEW)])
        row = tool.check(ITEM, online=True, diff=True, get=get)
        self.assertEqual((row['comparison'], row['related'], row['license_status']), ('tree', 'changed', 'same'))
        self.assertEqual(row['changes'], [dict(filename='lib.py', status='modified')])
        self.assertEqual([c.args[1] for c in get.call_args_list[-2:]],
                         [f'/repos/org/lib/git/trees/{sha}?recursive=1' for sha in (OLD, NEW)])

    def test_license_only_and_incomplete_watch_lists(self):
        result = comparison([{'filename': 'LICENSE.md', 'status': 'modified'}])
        row = run_check(result, watch=['lib.py', 'LICENSE.md'])
        self.assertEqual((row['related'], row['license_status']), ('same', 'changed'))
        self.assertEqual(row['review'], ['license'])
        row = run_check(result, watch=['LICENSE.md'], originalFiles={})
        self.assertEqual((row['related'], row['license_status']), ('unknown', 'changed'))
        self.inventory.write_text(json.dumps({'bad': None, 'broken': dict(ITEM, watch='lib.py'), 'ok': ITEM}),
                                  encoding='utf-8')
        with redirect_stdout(StringIO()) as text:
            tool.main(['check', '--json', '--diff'])
        rows = json.loads(text.getvalue())
        self.assertIn('error', rows['bad'])
        self.assertIn('error', rows['broken'])
        self.assertNotIn('error', rows['ok'])

    def test_release_and_scoped_package(self):
        release = Mock(side_effect=[{'tag_name': 'v2'}, {'sha': OLD}])
        row = tool.check(dict(ITEM, version='1', track='release'), online=True, get=release)
        self.assertEqual((row['version_status'], row['revision']), ('changed', 'same'))
        self.assertEqual([c.args[1] for c in release.call_args_list],
                         ['/repos/org/lib/releases/latest', '/repos/org/lib/commits/v2'])
        npm = Mock(return_value={'name': '@org/lib', 'version': '1', 'license': 'ISC'})
        row = tool.check(dict(ITEM, version='1', npm='@org/lib', track='npm', integrity='test'),
                         online=True, get=npm)
        npm.assert_called_once_with('registry.npmjs.org', '/@org%2Flib/latest')
        self.assertEqual((row['version_status'], row['related']), ('same', 'unknown'))
        self.assertIn('npm integrity', row['review'])
        self.assertIn('npm license', row['review'])

    @unittest.skipUnless(shutil.which('git'), 'requires Git')
    def test_git_history_distinguishes_unrelated_rename_delete_and_license(self):
        env = {k: v for k, v in os.environ.items() if k in ('PATH', 'SYSTEMROOT', 'WINDIR', 'COMSPEC')}
        env.update(HOME=str(self.root), USERPROFILE=str(self.root), TMP=str(self.root), TEMP=str(self.root),
                   GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull)

        def git(*args):
            return subprocess.check_output(['git', '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                                            *args], cwd=self.root, env=env, text=True).strip()

        def get(host, path):
            self.assertEqual(host, 'api.github.com')
            head = git('rev-parse', 'HEAD')
            if path.endswith('/commits?per_page=1'):
                return [{'sha': head}]
            self.assertEqual(path, f'/repos/org/lib/compare/{pin}...{head}?per_page=1')
            files = []
            for line in git('diff', '--name-status', '-M', pin, head).splitlines():
                code, *names = line.split('\t')
                status = {'R': 'renamed', 'D': 'removed', 'M': 'modified', 'A': 'added'}[code[0]]
                entry = dict(status=status, filename=names[-1], patch='private content')
                if status == 'renamed':
                    entry['previous_filename'] = names[0]
                files.append(entry)
            return dict(comparison(files), base_commit={'sha': pin})

        git('init', '-q', '--template=')
        for name in ('lib.py', 'other.py', 'LICENSE'):
            (self.root / name).write_text(name, encoding='utf-8')
        git('add', '.')
        git('commit', '-qm', 'base')
        pin = git('rev-parse', 'HEAD')
        item = dict(ITEM, rev=pin)
        (self.root / 'README.md').write_text('docs', encoding='utf-8')
        git('add', 'README.md')
        git('commit', '-qm', 'unrelated')
        row = tool.check(item, online=True, get=get)
        self.assertEqual((row['revision'], row['related'], row['license_status']), ('changed', 'same', 'same'))
        git('mv', 'lib.py', 'new.py')
        git('rm', '-q', 'other.py')
        (self.root / 'LICENSE').write_text('new', encoding='utf-8')
        git('commit', '-qam', 'rename and removal')
        row = tool.check(item, online=True, diff=True, get=get)
        self.assertEqual((row['related'], row['license_status']), ('changed', 'changed'))
        self.assertIn('port conflicts', row['review'])
        pairs = {pair['status']: pair for pair in row['diff']}
        self.assertTrue(pairs['renamed']['before'].endswith('/lib.py'))
        self.assertTrue(pairs['renamed']['after'].endswith('/new.py'))
        self.assertNotIn('after', pairs['removed'])
        self.assertNotIn('private content', json.dumps(row))
        self.assertEqual(git('status', '--porcelain'), '')


if __name__ == '__main__':
    unittest.main()
