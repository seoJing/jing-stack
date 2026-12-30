"""Behavioral acceptance tests. Use only isolated, local Git repos and built-in Node modules."""

import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
CREATE = ROOT / 'skills/jing-harness/scripts/create.mjs'
CHECK = '.agent/scripts/harness.mjs'


@unittest.skipUnless(shutil.which('node') and shutil.which('git'), 'requires Node and Git')
class Harness(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(prefix='frontend kit ')
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.repo = self.home / '작업 repo'
        self.repo.mkdir()
        self.env = dict(PATH=os.environ['PATH'], HOME=str(self.home), GIT_CONFIG_NOSYSTEM='1',
                        GIT_CONFIG_GLOBAL=os.devnull, LANG='en_US.UTF-8')
        self.git('init', '-qb', 'main')
        self.write('package.json', {'name': 'store', 'packageManager': 'pnpm@10.0.0',
                                    'scripts': {'lint': 'eslint .', 'test': 'turbo run test'},
                                    'devDependencies': {'vite': '6'}})
        self.write('src/main.tsx', 'export const a = 1;\n')
        self.commit()

    def write(self, name, data):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data if isinstance(data, str) else json.dumps(data), encoding='utf-8')
        return path

    def git(self, *args):
        return subprocess.check_output(['git', *args], env=self.env, cwd=self.repo)

    def commit(self):
        self.git('add', '--all')
        self.git('-c', 'user.name=Test', '-c', 'user.email=test@example.org', 'commit', '-qm', 'fixture')

    def cli(self, *args, code=0, cwd=None):
        result = subprocess.run(['node', *args], cwd=cwd or self.repo, capture_output=True, env=self.env, timeout=15)
        self.assertEqual(result.returncode, code, (result.stdout[-700:], result.stderr[-700:]))
        return json.loads(result.stdout)

    def tree(self):
        return {str(p.relative_to(self.repo)): p.read_bytes() for p in self.repo.rglob('*')
                if '.git' not in p.parts and p.is_file() and not p.is_symlink()}

    def test_read_only_and_repeat_preserves_customization(self):
        before = self.tree()
        plan = self.cli(CREATE)
        self.assertEqual(plan['status'], 'missing')
        self.assertEqual(self.tree(), before)
        first = self.cli(CREATE, 'apply')
        self.assertCountEqual(first['created'], set(self.tree()) - set(before))
        self.assertEqual(first['created'], plan['files'])
        self.assertTrue(all(self.tree()[p] == value for p, value in before.items()))
        self.assertEqual(self.cli(CHECK)['issues'], [])
        self.write('.agent/rules/project.md', 'A team decision.\n')
        edited = self.tree()
        self.assertEqual(self.cli(CREATE, 'apply')['created'], [])
        self.assertEqual(self.tree(), edited)
        self.assertFalse((self.repo / '.agent-local').exists())

    def test_team_entrypoints_nested_and_partial_are_preserved(self):
        for marker in ['AGENTS.md', 'apps/one/AGENTS.override.md', 'CLAUDE.md', '.agent/rules/team.md',
                       '.github/copilot-instructions.md', '.cursor/rules/ui.mdc', '.agents/skills/x/SKILL.md']:
            with self.subTest(marker=marker):
                path = self.write(marker, 'team\n')
                before = self.tree()
                self.assertEqual(self.cli(CREATE, 'apply')['status'], 'existing')
                self.assertEqual(self.tree(), before)
                path.unlink()
                while path.parent != self.repo and not list(path.parent.iterdir()):
                    path.parent.rmdir()
                    path = path.parent

    def test_index_or_head_deletion_still_belongs_to_team(self):
        marker = self.write('AGENTS.md', 'instructions')
        self.commit()
        marker.unlink()
        self.assertEqual(self.cli(CREATE, 'apply')['status'], 'existing')
        self.git('add', '-u')
        self.assertEqual(self.cli(CREATE, 'apply')['status'], 'existing')
        self.assertFalse(marker.exists())

    def test_no_install_through_link_or_subfolder(self):
        destination = self.home / 'outside'
        destination.mkdir()
        (self.repo / '.agent').symlink_to(destination, target_is_directory=True)
        self.assertEqual(self.cli(CREATE, 'apply')['created'], [])
        self.assertEqual(list(destination.iterdir()), [])
        (self.repo / '.agent').unlink()
        self.cli(CREATE, 'apply', cwd=self.repo / 'src', code=2)
        self.assertFalse((self.repo / 'src/AGENTS.md').exists())

    def test_convention_source_is_authoritative_and_never_copied(self):
        doc = self.write('docs/팀 규칙.md', '# 팀\n파일은 kebab-case. DO-NOT-DUPLICATE\n')
        self.commit()
        before = self.tree()
        self.cli(CREATE, 'apply', '--conventions', 'docs/팀 규칙.md')
        result = self.tree()
        rules = result['.agent/rules/conventions.md'].decode()
        self.assertNotIn('DO-NOT-DUPLICATE', ''.join(result[p].decode() for p in result.keys() - before.keys()))
        self.assertIn('docs/팀 규칙.md', rules)
        self.assertNotIn('PascalCase', rules)
        self.assertEqual(self.cli(CHECK)['issues'], [])
        doc.unlink()
        self.assertTrue(self.cli(CHECK, code=1)['issues'])

    def test_reject_unreviewed_external_docs_and_ignored_outputs(self):
        external = self.home / 'private.md'
        external.write_text('not for sharing')
        self.cli(CREATE, 'apply', '--conventions', external, code=2)
        self.write('.gitignore', '.agent/\n')
        before = self.tree()
        self.cli(CREATE, 'apply', code=2)
        self.assertEqual(self.tree(), before)

    def test_explicit_brief_replaces_default_without_source_path(self):
        brief = self.home / 'reviewed.md'
        brief.write_text('기능 테스트는 tests/ui에서 관리한다.\n', encoding='utf-8')
        self.cli(CREATE, 'apply', '--brief', brief)
        text = (self.repo / '.agent/rules/conventions.md').read_text(encoding='utf-8')
        self.assertIn('tests/ui', text)
        self.assertNotIn(str(self.home), text)
        self.assertNotIn('PascalCase', text)

    def test_scoped_checks_and_reverse_dependency_graph(self):
        self.write('pnpm-workspace.yaml', 'packages:\n  - "apps/*"\n  - packages/*\n  - "!packages/ignore"\n')
        for folder, name, deps, scripts in [
            ('apps/web', 'web', {'ui': 'workspace:*', 'vinext': '1'}, ['build', 'test:smoke']),
            ('apps/shop', 'shop', {}, ['lint']),
            ('packages/ui', 'ui', {'tokens': 'workspace:*'}, ['test']),
            ('packages/tokens', 'tokens', {}, []),
            ('packages/ignore', 'ignore', {}, ['build']),
        ]:
            self.write(folder + '/package.json', {'name': name, 'dependencies': deps,
                                                  'scripts': {s: 'node nope' for s in scripts}})
        self.cli(CREATE, 'apply')
        self.commit()
        self.write('packages/tokens/light.css', 'body{}\n')
        result = self.cli(CHECK, '--base', 'HEAD')
        self.assertCountEqual(result['affected'], ['packages/tokens', 'packages/ui', 'apps/web'])
        self.assertEqual({(row['cwd'], row['argv'][-1]) for row in result['suggested']},
                         {('packages/ui', 'test'), ('apps/web', 'build'), ('apps/web', 'test:smoke')})
        self.assertTrue(result['ui']['inspect'])
        self.assertEqual(result['executed'], [])
        self.write('apps/web/src/app/(public)/posts/[slug]/page.tsx', 'export {}\n')
        plan = self.cli(CHECK, '--base', 'HEAD')
        self.assertEqual(plan['ui']['patterns'], ['/posts/[slug]'])
        self.assertTrue(plan['warnings'])

    def test_change_layers_include_deleted_paths_and_newlines(self):
        self.cli(CREATE, 'apply')
        self.commit()
        self.git('switch', '-qc', 'work')
        self.git('mv', 'src/main.tsx', 'src/moved.tsx')
        self.commit()
        self.write('src/상태.ts', 'const a = 1\n')
        self.git('add', 'src/상태.ts')
        self.write('src/상태.ts', 'const a = 2\n')
        self.write('src/line\nbreak.ts', 'works\n')
        result = self.cli(CHECK, '--base', 'main')
        self.assertCountEqual(result['layers']['branch'], ['src/main.tsx', 'src/moved.tsx'])
        self.assertEqual(result['layers']['staged'], ['src/상태.ts'])
        self.assertEqual(result['layers']['unstaged'], ['src/상태.ts'])
        self.assertEqual(result['layers']['untracked'], ['src/line\nbreak.ts'])
        self.cli(CHECK, '--base', 'no-such-reference', code=2)

    def test_malformed_package_and_unsafe_paths(self):
        self.write('package.json', '{ broken secret-value')
        result = self.cli(CREATE, 'apply', code=2)
        self.assertNotIn('secret-value', str(result))
        self.assertFalse((self.repo / 'AGENTS.md').exists())
        self.git('restore', '--', 'package.json')
        self.cli(CREATE, 'apply')
        self.write('.env.production', 'sensitive-value')
        result = self.cli(CHECK, code=1)
        self.assertNotIn('sensitive-value', str(result))
        self.assertIn('.env.production', result['sensitive'])

    def test_delegated_empty_tests_and_product_scripts_never_run(self):
        self.write('pnpm-workspace.yaml', 'packages:\n  - "apps/*"\n')
        self.write('apps/docs/package.json', {'name': 'docs', 'scripts':
                   {'lint': 'touch RAN', 'deploy': 'touch RAN', 'format': 'touch RAN'}})
        self.cli(CREATE, 'apply')
        self.commit()
        self.write('turbo.json', '{}\n')
        report = self.cli(CHECK, '--base', 'HEAD')
        self.assertTrue(report['warnings'])
        self.assertEqual({s['argv'][-1] for s in report['suggested']}, {'lint'})
        self.assertFalse(list(self.repo.rglob('RAN')))
        self.assertEqual(report['executed'], [])

    def test_inventory_drift_and_missing_skill_fail_check(self):
        self.cli(CREATE, 'apply')
        self.write('package.json', {'name': 'store', 'scripts': {'test': 'vitest run'}})
        self.assertTrue(self.cli(CHECK, code=1)['issues'])
        self.git('restore', '--', 'package.json')
        (self.repo / '.agent/skills/frontend-review/SKILL.md').unlink()
        self.assertTrue(self.cli(CHECK, code=1)['issues'])

    def test_first_commit_and_static_site_need_no_lockfile(self):
        empty = self.home / 'static'
        empty.mkdir()
        self.repo = empty
        self.git('init', '-qb', 'main')
        self.write('index.html', '<main>ok</main>\n')
        self.cli(CREATE, 'apply')
        result = self.cli(CHECK)
        self.assertEqual(result['base']['source'], 'unknown')
        self.assertTrue(result['ui']['inspect'])
        self.assertEqual(result['suggested'], [])
        self.assertTrue(result['warnings'])

    def test_missing_framework_requires_positive_evidence_or_explicit_scope(self):
        self.write('package.json', {'name': 'unknown'})
        (self.repo / 'src/main.tsx').unlink()
        self.commit()
        before = self.tree()
        self.cli(CREATE, 'apply', code=2)
        self.assertEqual(before, self.tree())
        self.assertEqual(self.cli(CREATE, 'apply', '--frontend')['status'], 'created')
        self.assertEqual(self.cli(CREATE, 'apply', '--frontend')['created'], [])

    def test_ignored_instructions_and_git_excluded_draft_are_not_overwritten(self):
        self.write('.gitignore', 'CLAUDE.md\n.agent-local/\n')
        self.write('CLAUDE.md', 'local preferences')
        self.write('.agent-local/new.txt', 'private notes')
        before = self.tree()
        result = self.cli(CREATE, 'apply')
        self.assertEqual(result['status'], 'existing')
        self.assertEqual(result['markers'], ['CLAUDE.md'])
        self.assertEqual(before, self.tree())

    def test_root_workspaces_with_indirect_consumers_cycles_and_unrelated_packages(self):
        self.write('package.json', {'name': 'root', 'workspaces': {'packages': ['site', 'lib/**']},
                                    'packageManager': 'yarn@4.6.0'})
        for path, name, deps in [('lib/one/button', 'button', ['tokens']),
                                 ('lib/two/tokens', 'tokens', ['button']),
                                 ('site', 'site', ['button', 'vue']),
                                 ('lib/kit', 'kit', [])]:
            self.write(path + '/package.json', {'name': name, 'scripts': {'test': 'node --test'},
                                               'dependencies': {d: '*' for d in deps}})
        self.cli(CREATE, 'apply')
        self.commit()
        self.write('lib/two/tokens/base.css', 'body {}\n')
        observed = self.cli(CHECK)
        self.assertCountEqual(observed['affected'], ['lib/one/button', 'lib/two/tokens', 'site'])
        self.assertEqual(len(observed['suggested']), 3)
        self.assertTrue(all(s['argv'] == ['yarn', 'run', 'test'] for s in observed['suggested']))

    def test_package_manager_ambiguity_and_unsupported_glob_do_not_guess(self):
        self.write('package-lock.json', '{}\n')
        self.write('pnpm-workspace.yaml', 'packages:\n  - "{libs,apps}/*"\n')
        self.write('libs/private/package.json', {'scripts': {'test': 'no'}})
        plan = self.cli(CREATE, 'apply')
        self.assertIsNone(plan['inventory']['pm'])
        self.assertEqual(len(plan['inventory']['packages']), 1)
        self.assertGreaterEqual(len(plan['inventory']['warnings']), 2)
        self.assertEqual(self.cli(CHECK)['suggested'], [])

    def test_linked_manifest_does_not_expose_content(self):
        outside = self.home / 'secret.json'
        outside.write_text('{"name":"hidden-marker"}')
        self.write('pnpm-workspace.yaml', 'packages:\n  - "apps/*"\n')
        (self.repo / 'apps/one').mkdir(parents=True)
        (self.repo / 'apps/one/package.json').symlink_to(outside)
        result = self.cli(CREATE, 'apply', code=2)
        self.assertNotIn('hidden-marker', str(result))
        self.assertFalse((self.repo / 'AGENTS.md').exists())

    def test_source_detached_or_generated_code_never_authorizes_writes(self):
        self.write('docs/untracked.md', 'untracked')
        self.cli(CREATE, 'apply', '--conventions', 'docs/untracked.md', code=2)
        self.cli(CREATE, 'apply', '--conventions', 'docs/untracked.md', '--brief', 'x', code=2)
        self.cli(CREATE, 'apply', '--force', code=2)
        self.assertFalse((self.repo / 'AGENTS.md').exists())

    def test_local_notes_must_be_private_and_untracked(self):
        self.write('.gitignore', '/.agent-local/\n')
        self.write('.agent-local/note.md', 'private note\n')
        self.cli(CREATE, 'apply')
        self.assertEqual(self.cli(CHECK)['localArtifacts'], 'ignored')
        self.git('add', '-f', '.agent-local/note.md')
        self.commit()
        plan = self.cli(CHECK, '--base', 'HEAD', code=1)
        self.assertEqual(plan['localArtifacts'], 'disabled')
        self.assertNotIn('private note', str(plan))

    def test_git_whitespace_failures_and_untracked_content_stay_local(self):
        self.cli(CREATE, 'apply')
        self.commit()
        self.write('src/main.tsx', 'end-user-private  \n')
        self.write('src/new.ts', 'more-private\t\n')
        result = self.cli(CHECK, '--base', 'HEAD', code=1)
        self.assertNotIn('end-user-private', str(result))
        self.assertNotIn('more-private', str(result))
        self.assertGreaterEqual(len(result['issues']), 2)

    def test_impact_preview_is_explicit_and_does_not_use_current_diff(self):
        self.write('package.json', {'name': 'basket', 'packageManager': 'npm@10.0.0',
                                    'scripts': {'test': 'node --test'}, 'dependencies': {'next': '16'}})
        self.write('src/app/(news)/feed/page.tsx', 'export default () => null;\n')
        self.cli(CREATE, 'apply')
        before = self.tree()
        preview = self.cli(CHECK, '--impact', 'src/app/(news)/feed/page.tsx')
        self.assertEqual(preview['mode'], 'impact')
        self.assertNotIn('layers', preview)
        self.assertEqual(preview['executed'], [])
        self.assertEqual(preview['ui']['patterns'], ['/feed'])
        self.assertEqual(preview['suggested'], [{'cwd': '.', 'argv': ['npm', 'run', 'test']}])
        self.cli(CHECK, '--impact', '../outside', code=2)
        self.cli(CHECK, '--impact', 'not-a-file.ts', code=2)
        self.assertEqual(self.tree(), before)

    def test_untracked_symlink_and_unsafe_scope_cannot_simulate_a_real_route(self):
        self.write('package.json', {'name': 'demo', 'dependencies': {'next': '16'}})
        (self.repo / 'src/app').mkdir()
        outside = self.home / 'secret'
        outside.write_text('private body  \n')
        (self.repo / 'src/app/page.tsx').symlink_to(outside)
        self.cli(CREATE, 'apply')
        result = self.cli(CHECK)
        self.assertFalse(result['ui']['patterns'])
        self.assertNotIn('private body', str(result))
        self.cli(CHECK, '--impact', 'src/app/page.tsx', code=2)

    def test_convention_candidates_and_conflicting_scripts_are_reviewed(self):
        self.write('docs/frontend-conventions.md', 'rules\n')
        self.write('docs/story.md', 'other\n')
        self.write('package.json', {'name': 'demo', 'packageManager': 'bun@1.2.0',
                                    'scripts': {'test': 'vitest run', 'lint': 'eslint --fix .',
                                                'build': 'vite build && pnpm deploy',
                                                'format:check': 'prettier --check .'}})
        self.commit()
        plan = self.cli(CREATE, 'apply')
        self.assertEqual(plan['conventionCandidates'], ['docs/frontend-conventions.md'])
        self.write('src/main.tsx', 'new\n')
        result = self.cli(CHECK)
        self.assertCountEqual([s['argv'][-1] for s in result['suggested']], ['test', 'format:check'])
        self.assertTrue(result['warnings'])
        self.assertNotIn('pnpm deploy', str(result))

    def test_deleted_source_and_symlink_do_not_establish_frontend_scope(self):
        self.write('package.json', {'name': 'docs'})
        (self.repo / 'src/main.tsx').unlink()
        (self.repo / 'index.html').symlink_to(self.home / 'outside.html')
        before = self.tree()
        self.cli(CREATE, 'apply', code=2)
        self.assertEqual(before, self.tree())

    def test_versioned_team_document_has_a_portable_local_link(self):
        path = '팀 문서/공통 규약 (v2) #3.md'
        self.write(path, '# Style\ninternal-sample\n')
        self.commit()
        self.cli(CREATE, 'apply', '--conventions', path)
        body = (self.repo / '.agent/rules/conventions.md').read_text(encoding='utf-8')
        self.assertIn('%28v2%29%20%233.md', body)
        self.assertNotIn('internal-sample', body)
        self.assertEqual(self.cli(CHECK)['issues'], [])

    def test_runtime_markdown_is_not_assumed_to_be_maintenance_documentation(self):
        self.write('src/content/blog/entry.md', 'new story\n')
        self.write('README.md', 'Working here\n')
        self.cli(CREATE, 'apply')
        result = self.cli(CHECK, '--impact', 'src/content/blog/entry.md', 'README.md')
        self.assertEqual(result['affected'], ['.'])
        self.assertEqual(result['ui']['files'], ['src/content/blog/entry.md'])
        self.assertEqual(result['ui']['patterns'], [])
        self.assertTrue(result['suggested'])

    def test_impact_for_an_uncovered_package_reports_the_gap(self):
        self.write('package.json', {'name': 'home', 'packageManager': 'npm@11.2.0'})
        self.cli(CREATE, 'apply')
        result = self.cli(CHECK, '--impact', 'src/main.tsx')
        self.assertEqual(result['affected'], ['.'])
        self.assertFalse(result['suggested'])
        self.assertTrue(result['warnings'])

    def test_root_as_consumer_and_workspace_projects_are_distinct(self):
        self.write('package.json', {'name': 'portal', 'packageManager': 'npm@11.2.0', 'workspaces': ['lib/*'],
                                    'dependencies': {'design': 'workspace:*', 'react': '19'},
                                    'scripts': {'build': 'vite build'}})
        self.write('lib/design/package.json', {'name': 'design'})
        self.write('lib/other/package.json', {'name': 'other'})
        self.write('lib/design/ui.css', 'body {}\n')
        self.cli(CREATE, 'apply')
        result = self.cli(CHECK, '--impact', 'lib/design/ui.css')
        self.assertCountEqual(result['affected'], ['lib/design', '.'])
        self.assertEqual(result['suggested'], [{'cwd': '.', 'argv': ['npm', 'run', 'build']}])

    def test_late_test_addition_and_same_name_runner_change_invalidate_map(self):
        self.write('pnpm-workspace.yaml', "packages:\n  - 'apps/*'\n")
        child = 'apps/shop/package.json'
        self.write(child, {'name': 'shop'})
        self.cli(CREATE, 'apply')
        self.assertNotIn('test', [a['argv'][-1] for a in self.cli(CHECK)['suggested']])
        for kind in ('node', 'jsdom'):
            self.write(child, {'name': 'shop', 'scripts': {'test': 'vitest run --environment ' + kind}})
            changed = self.cli(CHECK, code=1)
            self.assertTrue(any('--map' in issue for issue in changed['issues']))
            self.assertIn('test', [a['argv'][-1] for a in changed['suggested'] if a['cwd'] == 'apps/shop'])
            preview = subprocess.check_output(['node', CHECK, '--map'], cwd=self.repo, env=self.env)
            self.assertNotIn(b'vitest run', preview)
            self.write('.agent/rules/repository.md', preview.decode())
            self.assertFalse(self.cli(CHECK)['issues'])

    def test_storybook_alias_and_type_declarations_have_distinct_limits(self):
        self.write('pnpm-workspace.yaml', 'packages: [libs/*]\n')
        self.write('libs/visual/package.json', {'name': 'visual', 'scripts':
                   {'build': 'storybook build', 'build-storybook': 'storybook build'}})
        self.write('libs/types/package.json', {'name': 'types', 'scripts':
                   {'build': 'tsc --emitDeclarationOnly --outDir dist'}})
        self.cli(CREATE, 'apply')
        result = self.cli(CHECK, '--impact', 'libs/visual/package.json', 'libs/types/package.json')
        self.assertEqual(len(result['suggested']), 2)
        self.assertIn('Storybook', str(result['checkNotes']))
        self.assertIn('선언', str(result['checkNotes']))
        self.assertNotIn('outDir', str(result))
        self.write('libs/visual/package.json', {'name': 'visual', 'scripts':
                   {'build': 'storybook build', 'prebuild': 'node generate.js', 'build-storybook': 'storybook build'}})
        self.assertEqual(len(self.cli(CHECK, '--impact', 'libs/visual/package.json')['suggested']), 2)

    def test_placeholder_commands_are_not_named_as_verification(self):
        self.write('package.json', {'name': 'starter', 'packageManager': 'npm@10.8.0',
                   'scripts': {'test': 'echo "Error: no test specified" && exit 1', 'lint': 'true',
                               'build': 'echo dummy', 'typecheck': 'tsc --noEmit'}})
        self.cli(CREATE, 'apply')
        result = self.cli(CHECK, '--impact', 'src/main.tsx')
        self.assertEqual([s['argv'][-1] for s in result['suggested']], ['typecheck'])
        self.assertTrue(result['warnings'])
        self.assertNotIn('dummy', str(result))


if __name__ == '__main__':
    unittest.main()
