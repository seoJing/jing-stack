import importlib.util
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / 'skills/jing-ot/scripts/ot.py'
spec = importlib.util.spec_from_file_location('ot', SCRIPT)
ot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ot)


class Orientation(unittest.TestCase):
    def test_read_only_diagnostics_do_not_require_tempdir(self):
        with patch.object(ot, 'TemporaryDirectory', side_effect=FileNotFoundError), \
             patch('shutil.which', return_value='/fake/claude'), patch('subprocess.run') as child:
            child.return_value = ot.subprocess.CompletedProcess([], 0, 'version 1.2.3')
            self.assertEqual(ot.cli('claude'), '1.2.3')
            self.assertNotEqual(Path(child.call_args.kwargs['cwd']), Path.cwd())

    def test_disabled_network_is_not_reported_as_missing_login(self):
        with patch.dict(os.environ, {'CODEX_SANDBOX_NETWORK_DISABLED': '1', 'CODEX_SANDBOX': 'seatbelt'}), \
             patch('subprocess.run') as launch:
            for model in ('codex', 'claude'):
                with self.assertRaisesRegex(RuntimeError, 'network'):
                    ot.probe(model)
            with self.assertRaisesRegex(RuntimeError, 'network'):
                ot.consult('multi', True, 'test')
            launch.assert_not_called()

    def test_network_marker_can_outlive_a_single_command_approval(self):
        # A host-approved command may retain the network hint, without an active sandbox.
        with patch.dict(os.environ, {'CODEX_SANDBOX_NETWORK_DISABLED': '1'}, clear=True), \
             patch.object(ot, 'run', return_value=(0, '{"loggedIn":false}')) as status:
            with self.assertRaisesRegex(RuntimeError, 'subscription'):
                ot.probe('claude')
            status.assert_called_once_with('claude', 'auth', 'status', '--json')

    def test_no_tools_no_network_no_config(self):
        with TemporaryDirectory() as tmp, patch.dict(os.environ, {'CODEX_HOME': tmp}), \
             patch('shutil.which', return_value=None), patch('subprocess.run') as run:
            result = ot.inspect(Path(tmp))
            self.assertIsNone(result['preferences'])
            self.assertEqual(result['suite']['version'],(SCRIPT.parents[2]/'jing-stack/version.txt').read_text().strip())
            self.assertEqual(result['suite']['resources'],dict(trace=True,service=True,traffic=True,ui=True,harness=True,voice=True,reports=True,review=True))
            self.assertEqual(result['codex']['cli'], 'not-found')
            self.assertEqual(result['notion'], 'unknown')
            self.assertEqual(result['slack'], 'unknown')
            self.assertEqual(list(Path(tmp).iterdir()), [])
            run.assert_not_called()

    def test_registration_is_not_live_access(self):
        mcp = [{'name': 'notion', 'enabled': True, 'env': {'TOKEN': 'SECRET'}},
               {'name': 'Slack', 'enabled': False}, {'name': 'slack-extra', 'enabled': True}]
        self.assertEqual(ot.registration(mcp, 'notion'), 'configured')
        self.assertEqual(ot.registration(mcp, 'slack'), 'disabled')
        self.assertEqual(ot.registration([], 'slack'), 'not-listed')
        self.assertEqual(ot.registration(None, 'slack'), 'unknown')

    def test_detect_local_playwright_without_running_it(self):
        with TemporaryDirectory() as td:
            pkg = Path(td) / 'node_modules/@playwright/test'
            pkg.mkdir(parents=True)
            (pkg/'package.json').write_text('{"version":"1.2.3"}')
            self.assertEqual(ot.playwright(Path(td)), {'@playwright/test': '1.2.3'})

    def test_node_version_and_redaction(self):
        self.assertEqual(ot.version('v26.12.1'), '26.12.1')
        def diagnostic(*args):
            if 'login' in args:
                return 0, 'Logged in using ChatGPT SECRET'
            if 'auth' in args:
                return 0, '{"loggedIn":true,"email":"SECRET"}'
            if 'mcp' in args:
                return 0, '[{"name":"notion","enabled":true,"token":"SECRET"}]'
            return 0, 'v1.2.3 SECRET'
        with patch.object(ot, 'run', side_effect=diagnostic), patch.object(ot, 'preferences', return_value=None):
            result = ot.inspect(Path.cwd())
        self.assertEqual(result['codex']['login'], 'signed-in')
        self.assertEqual(result['claude']['login'], 'signed-in')
        self.assertNotIn('SECRET', json.dumps(result))
        self.assertEqual(result['live_checks'], 'not-run')

    def test_explicit_save_only_preferences_no_authority(self):
        with TemporaryDirectory() as tmp, patch.dict(os.environ, {'CODEX_HOME': tmp}):
            ot.save('multi', ['notion', 'playwright'])
            self.assertEqual(ot.preferences(), {'mode':'multi', 'extras':['notion', 'playwright']})
            with self.assertRaises(ValueError):
                ot.save('multi', ['auto-send'])
            ot.save('codex-only', [])
            self.assertEqual(ot.preferences(), {'mode':'codex-only', 'extras':[]})
            ot.preference_path().write_text('{"mode":"evil","extras":[]}')
            self.assertEqual(ot.preferences(), 'invalid')

    # The network guard is exercised above. These provider tests use mocked subprocesses.
    @patch.object(ot, 'require_network', return_value=None)
    def test_claude_requires_mode_and_approval_and_uses_no_tools(self, network_guard):
        with patch.object(ot.subprocess, 'run') as invoke:
            with self.assertRaises(ValueError):
                ot.consult('codex-only', True, 'fake data')
            with self.assertRaises(ValueError):
                ot.consult('multi', False, 'fake data')
            invoke.assert_not_called()
            network_guard.assert_not_called()
        def permitted(cmd, **kw):
            self.assertIn('--strict-mcp-config', cmd)
            self.assertIn('--restricted', cmd)
            self.assertEqual(cmd[cmd.index('--tools')+1], '')
            self.assertIn('fake data', kw['input'])
            self.assertNotIn('fake data', cmd)
            self.assertNotIn('ANTHROPIC_API_KEY', kw['env'])
            self.assertNotIn('SLACK_TOKEN', kw['env'])
            self.assertEqual(list(Path(kw['cwd']).iterdir()), [])
            return ot.subprocess.CompletedProcess(cmd, 0, '{"type":"result","subtype":"success","terminal_reason":"completed","stop_reason":"end_turn","is_error":false,"result":"OK"}')
        with patch('shutil.which', return_value='/fake/claude'), patch.object(ot, 'run', return_value=(0,'{"loggedIn":true,"authMethod":"claude.ai","apiProvider":"firstParty","subscriptionType":"pro"}')), patch('subprocess.run', side_effect=permitted), patch.dict(os.environ, {'ANTHROPIC_API_KEY':'no', 'SLACK_TOKEN':'no'}):
            self.assertEqual(ot.consult('multi', True, 'fake data'), 'OK')
            network_guard.assert_called_once_with()

    @patch.object(ot, 'require_network', return_value=None)
    def test_no_fallback_on_partial_result(self, network_guard):
        partial = ot.subprocess.CompletedProcess([], 0, '{"type":"result","subtype":"success","is_error":true,"result":"OK"}')
        with patch('shutil.which', return_value='/fake/claude'), patch.object(ot, 'run', return_value=(0,'{"loggedIn":true,"authMethod":"claude.ai","apiProvider":"firstParty","subscriptionType":"pro"}')), patch('subprocess.run', return_value=partial) as invoke:
            with self.assertRaisesRegex(RuntimeError, 'finish cleanly'):
                ot.consult('multi', True, 'fixture')
            self.assertEqual(invoke.call_count, 1)
            network_guard.assert_called_once_with()

    @patch.object(ot, 'require_network', return_value=None)
    def test_api_login_cannot_trigger_claude(self, network_guard):
        with patch('shutil.which', return_value='/fake/claude'), patch.object(ot, 'run', return_value=(0,'{"loggedIn":true,"authMethod":"apiKey"}')), patch('subprocess.run') as invoke:
            with self.assertRaisesRegex(RuntimeError, 'subscription'):
                ot.consult('multi', True, 'fixture')
            invoke.assert_not_called()
            network_guard.assert_called_once_with()

    def test_subscription_only_probes(self):
        self.assertFalse(ot.chatgpt(0, 'Logged in using an API key'))
        self.assertTrue(ot.chatgpt(0, 'Logged in using ChatGPT'))
        self.assertFalse(ot.subscription({'loggedIn': True, 'authMethod': 'apiKey'}))
        self.assertFalse(ot.subscription({'loggedIn':True, 'authMethod':'claude.ai', 'apiProvider':'firstParty'}))

    def test_cli_flag_for_media_and_windows_config_conflict(self):
        with patch('shutil.which', return_value='/bin/fake'), patch.object(ot, 'run', return_value=(0,'ffprobe version 8.1.1')) as cmd:
            self.assertEqual(ot.cli('ffprobe'), '8.1.1')
            cmd.assert_called_once_with('ffprobe','-version')
        with patch.object(ot, 'run', return_value=(1,'Error loading configuration: config.toml:3:16: unknown variant `priority`')):
            self.assertEqual(ot.inspect(Path.cwd())['codex']['login'], 'config-error')

    @patch.object(ot, 'require_network', return_value=None)
    def test_worker_accepts_only_a_clean_linked_checkout(self, _network_guard):
        run = ot.subprocess.run
        with TemporaryDirectory(prefix='git check ') as d:
            root = Path(d)
            primary, task = root/'primary', root/'task'
            def git(*args, cwd=primary):
                run(['git', *args], cwd=cwd, check=True, capture_output=True)
            git('init', '-q', '-b', 'feature/prep', '--separate-git-dir', str(root/'meta'), str(primary), cwd=root)
            git('-c', 'user.name=Test', '-c', 'user.email=test@example.test', '-c', 'commit.gpgsign=false',
                'commit', '--allow-empty', '-qm', 'base')
            git('worktree', 'add', '-qb', 'feature/demo', str(task))
            git('config', 'status.showUntrackedFiles', 'no')
            (task/'draft').touch()
            calls = []
            def local_only(cmd, **kwargs):
                if cmd[0] == 'git':
                    return run(cmd, **kwargs)
                calls.append(kwargs['cwd'])
                return ot.subprocess.CompletedProcess(cmd, 0, '{"type":"result","subtype":"success","terminal_reason":"completed","stop_reason":"end_turn","is_error":false,"result":"OK"}')
            login = (0, '{"loggedIn":true,"authMethod":"claude.ai","apiProvider":"firstParty","subscriptionType":"pro"}')
            with patch.object(ot, 'run', return_value=login), patch('shutil.which', return_value='/fake/claude'), \
                 patch('subprocess.run', side_effect=local_only):
                for folder in (primary, task):
                    with self.subTest(folder=folder), self.assertRaises(ValueError):
                        ot.consult('multi', True, 'test', folder)
                self.assertEqual(calls, [])
                (task/'draft').unlink()
                self.assertEqual(ot.consult('multi', True, 'test', task), 'OK')
                self.assertEqual(calls, [task.resolve()])

    @patch.object(ot, 'require_network', return_value=None)
    def test_never_use_coding_tools_on_non_linked_tree(self, _network_guard):
        with TemporaryDirectory() as tmp, patch('shutil.which', return_value='/fake/claude'), patch.object(ot, 'run', return_value=(0,'{"loggedIn":true,"authMethod":"claude.ai","apiProvider":"firstParty","subscriptionType":"pro"}')), patch('subprocess.run') as proc:
            with self.assertRaises(ValueError):
                ot.consult('multi', True, 'change', tmp)
            proc.assert_not_called()
