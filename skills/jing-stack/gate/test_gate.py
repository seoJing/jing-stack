import hashlib
import json
import os
from pathlib import Path
import pty
import re
import select
import shutil
import subprocess
import sys
import tempfile
import unittest
import time

CLI = Path(__file__).with_name('ocr_gate.py')
VERSION = 'open-code-review v1.13.12 (f921d6a0) darwin/arm64'


class GateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name)
        self.main = self.d / 'repo'
        self.wt = self.d / 'task'
        self.bin = self.d / 'bin'
        self.bin.mkdir()
        self.env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
        self.env.update(PATH=str(self.bin) + os.pathsep + self.env['PATH'], TMPDIR=str(self.d),
                        GIT_AUTHOR_NAME='Test', GIT_AUTHOR_EMAIL='test@example.test',
                        GIT_COMMITTER_NAME='Test', GIT_COMMITTER_EMAIL='test@example.test')
        self.git('init', '-q', str(self.main), cwd=self.d)
        self.git('config', 'core.hooksPath', '/dev/null', cwd=self.main)
        (self.main / '.gitignore').write_text('*.ignore\n')
        self.git('add', '.gitignore', cwd=self.main)
        self.git('commit', '-qm', 'base', cwd=self.main)
        self.git('worktree', 'add', '-qb', 'task', str(self.wt), cwd=self.main)
        self.file = self.wt / 'arithmetic.py'
        self.file.write_text('def add(a, b):\n    return a + b\n')
        self.git('add', self.file.name)
        self.marker = self.d / 'invoked'
        self.install_fake_claude()

    def git(self, *args, cwd=None):
        return subprocess.check_output(('git', *args), cwd=cwd or self.wt, env=self.env,
                                       stderr=subprocess.PIPE)

    def command(self, *args, cwd=None, env=None):
        (self.bin/'flags').write_text(json.dumps({k:v for k,v in (env or self.env).items() if k.startswith('FIXTURE_')}))
        return subprocess.run([sys.executable, '-B', CLI, *args], cwd=cwd or self.wt,
                              env=env or self.env, capture_output=True, timeout=15)

    def approve(self, reply=True):
        master, slave = pty.openpty()
        p = subprocess.Popen([sys.executable, '-B', CLI, 'review'], cwd=self.wt, env=self.env,
                             stdin=slave, stdout=slave, stderr=slave)
        os.close(slave)
        out = b''
        answered = False
        try:
            while True:
                if not select.select([master], [], [], 10)[0]:
                    self.fail('review did not finish')
                try:
                    block = os.read(master, 4096)
                except OSError:  # PTY EOF on some platforms
                    break
                if not block:
                    break
                out += block
                m = re.search(rb'APPROVE ([a-f0-9]{64})', out)
                if m and not answered:
                    os.write(master, (m.group() if reply else b'no') + b'\n')
                    answered = True
            return p.wait(timeout=5), out
        finally:
            os.close(master)
            if p.poll() is None:
                p.kill()
                p.wait()

    def report(self, prefix="QA"):
        info = self.command('preflight', '--json', '--rounds', str(getattr(self, 'rounds', 5)))
        self.assertEqual(info.returncode, 0, info.stderr)
        data = json.loads(info.stdout)
        self.assertEqual(data['branch'], 'task')
        self.assertEqual(data['paths'], ['arithmetic.py'])
        self.assertNotIn('def add', info.stdout.decode())
        self.html = self.d / 'report.html'
        self.html.write_text(f'<meta name="jing-base" content="{data["base"]}">'
                             f'<meta name="jing-candidate" content="{data["candidate"]}">'
                             f'<meta name="jing-plan" content="{data["review_plan"]}">'
                             f'<meta name="jing-checks" content="ready"><main>{prefix}</main>')
        return data['candidate']

    def prepare(self, rounds=5):
        self.rounds = rounds
        self.report()
        data = self.command('prepare', '--report', self.html, '--rounds', str(rounds))
        self.assertEqual(data.returncode, 0, data.stderr)
        self.assertFalse(self.marker.exists())
        return json.loads(data.stdout)['scope']

    def begin(self, scope, **flags):
        return self.command('review', '--approved-scope', scope, '--report', self.html,
                            env=dict(self.env, **flags))

    def fix(self, text='# fixed'):
        self.file.write_text('def add(a, b):\n    return a + b\n' + text + '\n')
        self.git('add', self.file.name)

    def retry(self, scope, **flags):
        return self.command('retry', '--scope', scope, '--report', self.html,
                            env=dict(self.env, **flags))

    def test_one_scope_allows_fixes_only_and_final_receipt_binds_last_revision(self):
        scope = self.prepare()
        rejected = self.begin(scope, FIXTURE_BLOCKING='yes')
        self.assertEqual(rejected.returncode, 2, rejected.stderr)
        self.assertIn(b'high/bug', rejected.stderr)
        self.assertNotEqual(self.command('verify').returncode, 0)
        self.marker.unlink()
        self.assertNotEqual(self.retry(scope).returncode, 0)
        self.assertFalse(self.marker.exists())
        self.fix()
        self.assertNotEqual(self.retry(scope).returncode, 0)  # previous report
        self.assertFalse(self.marker.exists())
        final = self.report()
        passed = self.retry(scope)
        self.assertEqual(passed.returncode, 0, passed.stderr)
        self.assertIn(final.encode(), passed.stdout)
        self.assertIn(final.encode(), self.command('verify').stdout)
        proof = json.loads(self.command('verify','--json').stdout)
        self.assertIs(proof['verified'],True)
        self.assertEqual(proof['branch'],'task')
        self.assertEqual(proof['candidate'],final)
        self.assertEqual(proof['review']['rounds'],2)
        self.assertNotEqual(proof['review']['original'],final)
        self.marker.unlink()
        self.assertNotEqual(self.retry(scope).returncode, 0)
        self.assertNotEqual(self.begin(scope).returncode, 0)
        self.assertFalse(self.marker.exists())
        self.assertEqual(self.command('verify').returncode, 0)
        self.git('commit', '-qm', 'fixed')
        head = self.git('rev-parse', 'HEAD').strip().decode()
        published = self.command('verify','--push',head,'--json')
        self.assertEqual(published.returncode, 0, published.stderr)
        self.assertEqual(json.loads(published.stdout)['message'],'fixed')

    def test_plan_duration_and_rounds_bind_the_displayed_report(self):
        self.report()
        for key, value in (('--minutes','121'), ('--rounds','9')):
            result = self.command('prepare','--report',self.html,key,value)
            self.assertNotEqual(result.returncode,0)
            self.assertIn(b'budget',result.stderr)
        self.html.write_text(self.html.read_text().replace('jing-plan','missing'))
        self.assertNotEqual(self.command('prepare','--report',self.html).returncode,0)
        self.assertFalse(self.marker.exists())

    def test_cancel_revokes_a_passed_cycle(self):
        scope = self.prepare()
        self.assertEqual(self.begin(scope).returncode,0)
        self.assertEqual(self.command('verify').returncode,0)
        self.assertEqual(self.command('cancel','--scope',scope).returncode,0)
        self.assertNotEqual(self.command('verify').returncode,0)

    def test_failed_or_missing_local_checks_cannot_open_a_cycle(self):
        self.report()
        self.html.write_text(self.html.read_text().replace('content="ready"', 'content="open"'))
        run = self.command('prepare','--report',self.html)
        self.assertNotEqual(run.returncode, 0)
        self.assertFalse(self.marker.exists())

    def test_successful_provider_cannot_pass_a_worktree_changed_while_reviewing(self):
        scope = self.prepare()
        reply = self.begin(scope, FIXTURE_MUTATE='1')
        self.assertTrue(self.marker.exists())
        self.assertNotEqual(reply.returncode, 0)
        self.assertNotIn(b'PASS', reply.stdout)
        self.git('restore', '--worktree', '--', self.file.name)
        self.assertNotEqual(self.command('verify').returncode, 0)
        self.marker.unlink()
        self.assertNotEqual(self.begin(scope).returncode, 0)
        self.assertFalse(self.marker.exists())

    def test_scope_requires_actual_initial_report_and_approval(self):
        scope = self.prepare()
        self.assertNotEqual(self.begin('0' * 64).returncode, 0)
        self.assertNotEqual(self.retry(scope).returncode, 0)
        self.html.write_text(self.html.read_text() + 'changed')
        self.assertNotEqual(self.begin(scope).returncode, 0)
        self.assertFalse(self.marker.exists())

    def test_scope_rejects_changed_initial_patch_even_for_same_path(self):
        scope = self.prepare()
        self.fix()
        self.report()
        self.assertNotEqual(self.begin(scope).returncode, 0)
        self.assertFalse(self.marker.exists())

    def test_out_of_scope_and_changed_rules_never_reach_provider(self):
        scope = self.prepare()
        self.assertEqual(self.begin(scope, FIXTURE_BLOCKING='yes').returncode, 2)
        self.marker.unlink()
        self.fix()
        self.report()
        (self.wt/'extra.py').write_text('extra')
        self.git('add','extra.py')
        self.assertNotEqual(self.retry(scope).returncode, 0)
        self.assertFalse(self.marker.exists())
        self.git('rm', '-f', 'extra.py')
        second = self.prepare()
        self.assertEqual(self.begin(second, FIXTURE_BLOCKING='yes').returncode, 2)
        self.marker.unlink()
        self.fix('# again')
        self.report()
        self.assertNotEqual(self.retry(second, FIXTURE_RULE='another').returncode, 0)
        self.assertFalse(self.marker.exists())

    def test_scope_stops_at_limit_and_on_repeated_patches(self):
        scope = self.prepare(3)
        self.assertEqual(self.begin(scope, FIXTURE_BLOCKING='1').returncode, 2)
        self.fix()
        self.report()
        self.assertEqual(self.retry(scope, FIXTURE_BLOCKING='1').returncode, 2)
        self.marker.unlink()
        self.file.write_text('def add(a, b):\n    return a + b\n')
        self.git('add', self.file.name)
        self.report()
        self.assertNotEqual(self.retry(scope).returncode, 0)
        self.assertFalse(self.marker.exists())
        self.fix('# second')
        self.report()
        last = self.retry(scope, FIXTURE_BLOCKING='1')
        self.assertEqual(last.returncode, 1, last.stderr)
        self.assertIn(b'limit', last.stderr)
        self.marker.unlink()
        self.fix('# third')
        self.report()
        self.assertNotEqual(self.retry(scope).returncode, 0)
        self.assertFalse(self.marker.exists())
        self.assertNotEqual(self.command('verify').returncode, 0)

    def test_changing_a_tool_or_executable_mode_is_outside_the_scope(self):
        scope = self.prepare()
        self.assertEqual(self.begin(scope,FIXTURE_BLOCKING='1').returncode,2)
        self.marker.unlink()
        self.fix()
        self.report()
        reviewer=self.bin/'claude'
        data=reviewer.read_bytes()
        reviewer.write_bytes(data+b'\n')
        self.assertNotEqual(self.retry(scope).returncode,0)
        self.assertFalse(self.marker.exists())
        # Prepare another isolated cycle with the current tool, then change the file mode.
        scope=self.prepare()
        self.assertEqual(self.begin(scope,FIXTURE_BLOCKING='1').returncode,2)
        self.marker.unlink()
        self.git('config','core.filemode','true')
        self.file.chmod(0o755)
        self.fix('# executable')
        self.report()
        self.assertNotEqual(self.retry(scope).returncode,0)
        self.assertFalse(self.marker.exists())

    @unittest.skipUnless(shutil.which('node'),'Node required to test the local PR renderer')
    def test_real_verification_output_matches_the_same_offline_pr_before_and_after_commit(self):
        scope=self.prepare()
        self.assertEqual(self.begin(scope,FIXTURE_BLOCKING='1').returncode,2)
        self.fix('# resolved')
        self.report()
        self.assertEqual(self.retry(scope).returncode,0)
        proof=self.d/'proof.json'
        proof.write_bytes(self.command('verify','--json').stdout)
        before=json.loads(proof.read_bytes())
        meta=self.d/'metadata.json'
        body=self.d/'body.md'
        html=self.d/'pr.html'
        commit='test: resolve the fixture'
        meta.write_text(json.dumps(dict(repo='example/temporary', author='tester',title='Fixture',
            commit=commit,base='main',baseSha=before['base'],head=before['branch'],candidate=before['candidate'],
            draft=True,review={**before['review'],'changes':'Fixed a regression.'})))
        body.write_text('## Example\n\nLocal test only.\n')
        def render(*args):
            return subprocess.run([shutil.which('node'),CLI.parents[1]/'evidence/preview.mjs',
                                   'pr',meta,body,html,*args],cwd=self.d,capture_output=True,timeout=20)
        preview=render()
        self.assertEqual(preview.returncode,0,preview.stderr)
        check=['--check',json.loads(preview.stdout)['preview'],'--verified',proof]
        self.assertEqual(render(*check).returncode,0)
        self.git('commit','-qm',commit)
        head=self.git('rev-parse','HEAD').decode().strip()
        result=self.command('verify','--push',head,'--json')
        self.assertEqual(result.returncode,0,result.stderr)
        proof.write_bytes(result.stdout)
        self.assertEqual(json.loads(render(*check).stdout)['commit'],head)
        body.write_text('## Changed')
        self.assertNotEqual(render(*check).returncode,0)

    def test_scope_never_retries_malformed_or_incomplete_output(self):
        scope = self.prepare()
        self.assertEqual(self.begin(scope, FIXTURE_PARTIAL='1').returncode, 1)
        self.marker.unlink()
        self.fix()
        self.report()
        self.assertNotEqual(self.retry(scope).returncode, 0)
        self.assertFalse(self.marker.exists())

    def test_cancel_and_expiry(self):
        scope = self.prepare()
        self.assertEqual(self.command('cancel', '--scope', scope).returncode, 0)
        self.assertNotEqual(self.begin(scope).returncode, 0)
        new = self.prepare()
        self.assertNotEqual(scope, new)
        self.assertNotEqual(self.begin(scope).returncode, 0)
        state, = self.d.glob('jing-stack-ocr-gate-*/*.cycle')
        data = json.loads(state.read_bytes())
        data['expires'] = int(time.time()) - 5
        state.write_text(json.dumps(data))
        self.assertNotEqual(self.begin(new).returncode, 0)
        self.assertFalse(self.marker.exists())

    def test_scope_rejects_probable_secret_on_fix(self):
        scope = self.prepare()
        self.assertEqual(self.begin(scope, FIXTURE_BLOCKING='1').returncode, 2)
        self.marker.unlink()
        self.fix('# -----BEGIN ' + 'PRIVATE KEY-----')
        self.assertNotEqual(self.retry(scope).returncode, 0)
        self.assertFalse(self.marker.exists())

    def test_pass_then_verify_before_commit_and_push(self):
        first = self.command('fingerprint')
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertRegex(first.stdout.decode(), r'[0-9a-f]{64}')
        self.assertNotEqual(self.command('verify').returncode, 0)
        before = self.git('status', '--short', '--ignored')
        index = Path(os.fsdecode(self.git('rev-parse', '--absolute-git-dir').strip())) / 'index'
        before_index = index.read_bytes(), index.stat().st_mtime_ns
        code, output = self.approve()
        self.assertEqual(code, 0, output)
        self.assertEqual((index.read_bytes(), index.stat().st_mtime_ns), before_index)
        self.assertEqual(self.git('status', '--short', '--ignored'), before)
        precommit = self.command('verify')
        self.assertEqual(precommit.returncode, 0, precommit.stderr)
        self.git('commit', '-qm', 'candidate')
        head = self.git('rev-parse', 'HEAD').strip().decode()
        self.assertEqual(self.command('verify', '--push', head).returncode, 0)

    def test_dirty_and_untracked_are_blocked_ignored_is_not(self):
        (self.wt / 'ok.ignore').touch()
        self.assertEqual(self.command('fingerprint').returncode, 0)
        extra = self.wt / 'untracked'
        extra.touch()
        self.assertNotEqual(self.command('fingerprint').returncode, 0)
        extra.unlink()
        self.file.write_text('changed\n')
        self.assertNotEqual(self.command('fingerprint').returncode, 0)
        self.assertFalse(self.marker.exists())

    def test_main_worktree_and_git_redirection_blocked(self):
        self.assertNotEqual(self.command('fingerprint', cwd=self.main).returncode, 0)
        env = dict(self.env, GIT_INDEX_FILE=str(self.d / 'index'))
        self.assertNotEqual(self.command('fingerprint', env=env).returncode, 0)

    def test_credential_environment_does_not_redirect_git(self):
        env = dict(self.env, GIT_CONFIG_COUNT='2', GIT_CONFIG_KEY_0='credential.interactive',
                   GIT_CONFIG_VALUE_0='false', GIT_CONFIG_KEY_1='credential.guiPrompt',
                   GIT_CONFIG_VALUE_1='false', GIT_TERMINAL_PROMPT='0', GIT_PAGER='cat')
        self.assertEqual(self.command('fingerprint', env=env).returncode, 0)
        env['GIT_CONFIG_KEY_1'] = 'core.worktree'
        self.assertNotEqual(self.command('fingerprint', env=env).returncode, 0)

    def test_clean_filter_cannot_hide_different_workspace_bytes(self):
        self.git('config', 'filter.toy.clean', 'sed s/hidden/return/')
        attrs = self.wt / '.gitattributes'
        attrs.write_text('arithmetic.py filter=toy\n')
        self.file.write_text('def add(a, b):\n    hidden a + b\n')
        self.git('add', '.gitattributes', self.file.name)
        self.assertNotEqual(self.command('fingerprint').returncode, 0)

    def test_no_pipe_approval_and_no_ocr_after_decline(self):
        self.assertNotEqual(self.command('review').returncode, 0)
        self.assertNotEqual(self.approve(False)[0], 0)
        self.assertFalse(self.marker.exists())

    def test_changed_rules_invalidate_approval_before_provider_call(self):
        approved = self.command('preflight').stdout.split()[1].decode()
        changed = dict(self.env, FIXTURE_RULE='Updated checklist, not approved.')
        result = self.command('review', '--approved-fingerprint', approved, env=changed)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.marker.exists())
        self.assertNotEqual(approved, self.command('fingerprint', env=changed).stdout.split()[0].decode())

    def test_changed_rules_invalidate_review_receipt(self):
        self.assertEqual(self.approve()[0], 0)
        result = self.command('verify', env=dict(self.env, FIXTURE_RULE='Different rule.'))
        self.assertNotEqual(result.returncode, 0)
        self.assertNotEqual(self.command('verify').returncode, 0)

    def test_approval_binds_local_reviewer_instructions(self):
        isolated = self.d / 'copy'
        isolated.mkdir()
        (isolated / CLI.name).write_bytes(CLI.read_bytes())
        instructions = isolated / 'review.md'
        instructions.write_bytes(CLI.with_name('review.md').read_bytes())
        original = self.command('preflight').stdout.split()[1].decode()
        instructions.write_text('Different instructions.')
        result = subprocess.run([sys.executable, '-B', isolated / CLI.name, 'review',
                                 '--approved-fingerprint', original], cwd=self.wt, env=self.env,
                                capture_output=True, timeout=15)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.marker.exists())

    def test_advisory_findings_are_visible_without_blocking(self):
        approved = self.command('preflight').stdout.split()[1].decode()
        result = self.command('review', '--approved-fingerprint', approved,
                              env=dict(self.env, FIXTURE_ADVICE='1'))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(b'arithmetic.py:2 [low/test] Cover negative inputs.', result.stderr)
        self.assertIn(b'PASS ', result.stdout)
        self.assertEqual(self.command('verify').returncode, 0)

    def test_chat_approved_fingerprint_runs_without_a_terminal(self):
        fingerprint = self.command('fingerprint').stdout.decode().split()[0]
        reviewed = self.command('review', '--approved-fingerprint', fingerprint)
        self.assertEqual(reviewed.returncode, 0, reviewed.stderr)
        self.assertTrue(self.marker.exists())
        self.assertEqual(self.command('verify').returncode, 0)

    def install_fake_claude(self):
        ocr = self.bin / 'ocr'
        ocr.write_text(f'#!{sys.executable}\nimport json,os,sys\n'
                       f'if sys.argv[1:] == ["--version"]: print(os.getenv("FIXTURE_VERSION", {VERSION!r})); sys.exit()\n'
                       'assert sys.argv[1:6] == ["delegate","rule","--format","json","--"]\n'
                       'print(json.dumps({"schema_version":"1","groups":[{"files":sys.argv[6:],"rule":os.getenv("FIXTURE_RULE","Review correctness.")}]}))\n')
        ocr.chmod(0o700)
        claude = self.bin / 'claude'
        claude.write_text(f'#!{sys.executable}\nimport json,os,pathlib,sys\n'
                          'if sys.argv[1:] == ["auth","status","--json"]:\n'
                          ' print(json.dumps(dict(loggedIn=True,authMethod="claude.ai",apiProvider="firstParty",subscriptionType="pro"))); sys.exit()\n'
                          f'pathlib.Path({str(self.marker)!r}).touch()\n'
                          'flags = pathlib.Path(__file__).with_name("flags")\n'
                          'if flags.exists(): os.environ.update(json.loads(flags.read_text()))\n'
                          'assert sys.argv[-1] == "/jing-stack-review:review"\n'
                          'assert "ANTHROPIC_API_KEY" not in os.environ\n'
                          'assert not pathlib.Path(".git").exists()\n'
                          'p=json.loads(pathlib.Path("review-input.json").read_text())\n'
                          'if private := os.getenv("FIXTURE_LOCAL_IMAGE"): assert private not in json.dumps(p)\n'
                          'assert isinstance(p["patch"], list) and all(len(chunk)<=1000 for chunk in p["patch"])\n'
                          'patch="".join(p["patch"])\n'
                          'for group in p["rules"]: assert isinstance(group["rule"],list) and all(len(chunk)<=1000 for chunk in group["rule"])\n'
                          'assert "".join(p["rules"][0]["rule"]) == os.getenv("FIXTURE_RULE","Review correctness.")\n'
                          'if expected := os.getenv("FIXTURE_EXPECTED_PATCH"): assert patch == expected\n'
                          'assert "return a + b" in patch\n'
                          'findings=[dict(path="arithmetic.py",line=2,severity="high",category="bug",detail="Check the addition result.")] if os.getenv("FIXTURE_BLOCKING") else []\n'
                          'if os.getenv("FIXTURE_ADVICE"): findings.append(dict(path="arithmetic.py",line=2,severity="low",category="test",detail="Cover negative inputs."))\n'
                          'reviewed=p["files"]\n'
                          'if old := os.getenv("FIXTURE_DELETED"):\n'
                          ' assert f"diff --git a/{old} b/{old}" in patch and "deleted file mode 100644" in patch and "-def add(a, b):" in patch\n'
                          ' assert old in {f["path"] for f in reviewed}\n'
                          ' if new := os.getenv("FIXTURE_ADDED"):\n'
                          '  assert f"diff --git a/{new} b/{new}" in patch and "+def add(a, b):" in patch\n'
                          '  assert new in {f["path"] for f in reviewed}\n'
                          ' if os.getenv("FIXTURE_OMIT_DELETION"): reviewed=[f for f in reviewed if f["path"] != old]\n'
                          'out=dict(status="complete",incomplete_reason="none",fingerprint=p["fingerprint"],reviewed=[] if os.getenv("FIXTURE_PARTIAL") else reviewed,findings=findings)\n'
                          'mode=os.getenv("FIXTURE_REVIEW_RESPONSE")\n'
                          f'if os.getenv("FIXTURE_MUTATE"): pathlib.Path({str(self.file)!r}).write_text("# changed while reviewing")\n'
                          'if mode == "incomplete": out.update(status="incomplete",incomplete_reason="input_truncated")\n'
                          'if mode == "inconsistent-reason": out["incomplete_reason"]="review_not_completed"\n'
                          'if mode == "invalid-reason": out.update(status="incomplete",incomplete_reason="must-not-echo-fixture")\n'
                          'if mode == "candidate": out["fingerprint"]="must-not-echo-fixture"\n'
                          'if mode == "file": out["reviewed"][0]=dict(path=reviewed[0]["path"],fingerprint="must-not-echo-fixture")\n'
                          'if mode == "duplicate": out["reviewed"]=reviewed+[reviewed[0]]\n'
                          'if mode == "unexpected": out["reviewed"]=reviewed+[dict(path="must-not-echo-fixture",fingerprint="bad")]\n'
                          'if mode == "malformed": out["reviewed"]=[dict(path="must-not-echo-fixture")]\n'
                          'print(json.dumps(dict(type="result",subtype="success",is_error=False,terminal_reason="completed",stop_reason="tool_use",structured_output=out)))\n')
        claude.chmod(0o700)

    def test_claude_skill_uses_staged_snapshot_and_requires_coverage(self):
        fingerprint = self.command('fingerprint').stdout.decode().split()[0]
        review = ('review', '--approved-fingerprint', fingerprint)
        preflight = self.command('preflight')
        self.assertEqual(preflight.returncode, 0, preflight.stderr)
        self.assertIn(fingerprint.encode(), preflight.stdout)
        self.assertIn(b'files=1', preflight.stdout)
        self.assertNotEqual(self.command('verify').returncode, 0)
        oversized = self.command('preflight', env=dict(self.env, FIXTURE_RULE='가' * 34000))
        self.assertNotEqual(oversized.returncode, 0)
        self.assertIn(b'limit=100000', oversized.stderr)
        run = self.command(*review, env=dict(self.env, ANTHROPIC_API_KEY='not-a-real-key'))
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(self.command('verify').returncode, 0)
        blocked = self.command(*review, env=dict(self.env, FIXTURE_BLOCKING='1'))
        self.assertNotEqual(blocked.returncode, 0)
        self.assertIn(b'arithmetic.py:2 [high/bug] Check the addition result.', blocked.stderr)
        self.assertNotIn(b'return a + b', blocked.stderr)
        self.assertNotEqual(self.command('verify').returncode, 0)
        partial = self.command(*review, env=dict(self.env, FIXTURE_PARTIAL='1'))
        self.assertNotEqual(partial.returncode, 0)
        self.assertIn(b'coverage', partial.stderr)
        self.assertNotEqual(self.command('verify').returncode, 0)

    def test_review_payload_preserves_long_lines_and_literal_truncation_markers(self):
        self.file.write_text('def add(a, b):\n    return a + b\n# ' + 'x' * 2400 + ' [truncated] end marker\n')
        self.git('add', self.file.name)
        patch = self.git('diff', '--cached', '--no-color', '--no-ext-diff', '--no-textconv', '--no-renames',
                         '--src-prefix=a/', '--dst-prefix=b/', '-U3', '--end-of-options', 'HEAD', '--').decode()
        env = dict(self.env, FIXTURE_EXPECTED_PATCH=patch, FIXTURE_RULE='Review ' * 400 + '[truncated] literal rule.\n')
        approved = self.command('preflight', env=env).stdout.split()[1].decode()
        result = self.command('review', '--approved-fingerprint', approved, env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.command('verify', env=env).returncode, 0)

    def test_review_coverage_diagnostics_are_specific_and_fail_closed(self):
        approved = self.command('preflight').stdout.split()[1].decode()
        review = ('review', '--approved-fingerprint', approved)
        checks = {
            'incomplete': b'incomplete reason: input_truncated',
            'inconsistent-reason': b'complete review has an inconsistent incomplete reason',
            'invalid-reason': b'missing or invalid incomplete reason',
            'candidate': b'candidate fingerprint mismatch',
            'file': b'file fingerprint mismatch: ["arithmetic.py"]',
            'duplicate': b'duplicate reviewed paths: ["arithmetic.py"]',
            'unexpected': b'unexpected reviewed path entries: 1',
            'malformed': b'malformed per-file coverage',
        }
        for mode, diagnostic in checks.items():
            with self.subTest(mode=mode):
                self.assertEqual(self.command(*review).returncode, 0)
                failure = self.command(*review, env=dict(self.env, FIXTURE_REVIEW_RESPONSE=mode))
                self.assertNotEqual(failure.returncode, 0, failure.stdout)
                self.assertIn(diagnostic, failure.stderr)
                self.assertNotIn(b'must-not-echo-fixture', failure.stderr)
                self.assertNotEqual(self.command('verify').returncode, 0)
        missing = self.command(*review, env=dict(self.env, FIXTURE_PARTIAL='1'))
        self.assertNotEqual(missing.returncode, 0)
        self.assertIn(b'missing reviewed paths: ["arithmetic.py"]', missing.stderr)
        self.assertNotEqual(self.command('verify').returncode, 0)

    def test_image_requires_exact_opt_in_and_never_leaves_local_review(self):
        from PIL import Image
        path = 'public/example.png'
        image = self.wt / path
        image.parent.mkdir()
        Image.new('RGB', (2, 3)).save(image)
        self.git('add', path)
        sha = hashlib.sha256(image.read_bytes()).hexdigest()
        args = ('--image', f'{path}={sha}')
        self.assertNotEqual(self.command('preflight').returncode, 0)
        result = self.command('preflight', *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(b'files=1', result.stdout)
        self.assertIn(b'LOCAL IMAGE public/example.png', result.stdout)
        fp = self.command('fingerprint', *args).stdout.decode().split()[0]
        result = self.command('review', '--approved-fingerprint', fp, *args,
                              env=dict(self.env, FIXTURE_LOCAL_IMAGE=path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.git('commit', '-qm', 'mixed candidate')
        head = self.git('rev-parse', 'HEAD').strip().decode()
        result = self.command('verify', '--push', head, *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotEqual(self.command('verify', '--push', head,
                                         '--image', f'{path}={"0" * 64}').returncode, 0)

    def test_image_rejects_mislabeled_bytes_and_non_added_paths(self):
        path = 'public/example.png'
        image = self.wt / path
        image.parent.mkdir()
        image.write_bytes(b'\x00not a PNG')
        self.git('add', path)
        sha = hashlib.sha256(image.read_bytes()).hexdigest()
        result = self.command('preflight', '--image', f'{path}={sha}')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b'decode verification', result.stderr)
        self.assertNotEqual(self.command('preflight', '--image', f'public/missing.png={sha}').returncode, 0)

    def test_claude_reviews_both_paths_of_move_and_requires_deleted_path(self):
        self.git('commit', '-qm', 'add original')
        self.git('mv', self.file.name, 'moved.py')
        env = dict(self.env, FIXTURE_DELETED=self.file.name, FIXTURE_ADDED='moved.py')
        preflight = self.command('preflight')
        self.assertEqual(preflight.returncode, 0, preflight.stderr)
        self.assertIn(b'files=2', preflight.stdout)
        fingerprint = preflight.stdout.decode().split()[1]
        review = ('review', '--approved-fingerprint', fingerprint)
        partial = self.command(*review, env=dict(env, FIXTURE_OMIT_DELETION='1'))
        self.assertNotEqual(partial.returncode, 0)
        self.assertIn(b'incomplete staged-file coverage', partial.stderr)
        self.assertNotEqual(self.command('verify').returncode, 0)
        complete = self.command(*review, env=env)
        self.assertEqual(complete.returncode, 0, complete.stderr)
        self.assertEqual(self.command('verify').returncode, 0)
        self.git('commit', '-qm', 'move original')
        head = self.git('rev-parse', 'HEAD').strip().decode()
        self.assertEqual(self.command('verify', '--push', head).returncode, 0)

    def test_text_deletion_preflights_but_legacy_engine_stops_without_review(self):
        self.git('commit', '-qm', 'add original')
        self.git('rm', self.file.name)
        preflight = self.command('preflight')
        self.assertEqual(preflight.returncode, 0, preflight.stderr)
        self.assertIn(b'files=1', preflight.stdout)
        legacy = self.command('review', '--engine', 'ocr-api', '--approved-fingerprint', preflight.stdout.decode().split()[1])
        self.assertNotEqual(legacy.returncode, 0)
        self.assertFalse(self.marker.exists())

    def test_binary_deletion_stays_blocked(self):
        self.file.write_bytes(b'\0binary')
        self.git('add', self.file.name)
        self.git('commit', '-qm', 'add binary')
        self.git('rm', self.file.name)
        run = self.command('fingerprint')
        self.assertNotEqual(run.returncode, 0)
        self.assertIn(b'Binary changes', run.stderr)

    def test_chat_approval_does_not_authorize_a_changed_candidate(self):
        fingerprint = self.command('fingerprint').stdout.decode().split()[0]
        self.file.write_text('changed\n')
        self.git('add', self.file.name)
        reviewed = self.command('review', '--approved-fingerprint', fingerprint)
        self.assertNotEqual(reviewed.returncode, 0)
        self.assertIn(b'Approved fingerprint does not match', reviewed.stderr)
        self.assertFalse(self.marker.exists())
        self.assertNotEqual(self.command('verify').returncode, 0)

    def test_content_change_invalidates_even_after_restoring_observed_change(self):
        self.assertEqual(self.approve()[0], 0)
        original = self.file.read_bytes()
        self.file.write_text('changed\n')
        self.git('add', self.file.name)
        self.assertNotEqual(self.command('verify').returncode, 0)
        self.file.write_bytes(original)
        self.git('add', self.file.name)
        self.assertNotEqual(self.command('verify').returncode, 0)

    def test_empty_push_argument_cannot_verify_staged_candidate(self):
        self.assertEqual(self.approve()[0], 0)
        self.assertNotEqual(self.command('verify', '--push', '').returncode, 0)

    def test_push_cannot_include_an_extra_commit(self):
        self.assertEqual(self.approve()[0], 0)
        self.git('commit', '-qm', 'candidate')
        self.git('commit', '--allow-empty', '-qm', 'extra')
        head = self.git('rev-parse', 'HEAD').strip().decode()
        self.assertNotEqual(self.command('verify', '--push', head).returncode, 0)

    def test_wrong_version_fails_closed(self):
        result = self.command('preflight', env=dict(self.env, FIXTURE_VERSION='wrong'))
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.marker.exists())

    def test_no_api_engine(self):
        fp = self.command('fingerprint').stdout.split()[0].decode()
        result = self.command('review','--engine','ocr-api','--approved-fingerprint', fp)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.marker.exists())


if __name__ == '__main__':
    unittest.main()
