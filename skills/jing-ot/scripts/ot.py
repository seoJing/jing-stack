"""jing-ot: bounded local diagnostics. No external probes unless explicitly selected."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory, NamedTemporaryFile


def chatgpt(code, status):
    return code == 0 and bool(re.search(r'(?im)^logged in using chatgpt\b', status))


def subscription(info):
    return (isinstance(info, dict) and info.get('loggedIn') is True
            and info.get('authMethod') == 'claude.ai' and info.get('apiProvider') == 'firstParty'
            and info.get('subscriptionType') in ('pro', 'max', 'team', 'enterprise'))


def model_env():
    allowed = ('HOME', 'PATH', 'TMP', 'TEMP', 'TMPDIR', 'USERPROFILE', 'APPDATA',
               'LOCALAPPDATA', 'SYSTEMROOT', 'COMSPEC', 'PATHEXT', 'LANG', 'LC_ALL',
               'CODEX_HOME', 'USER', 'LOGNAME', 'USERNAME', 'WINDIR', 'PROGRAMFILES')
    return {k: v for k, v in os.environ.items() if k.upper() in allowed}


def require_network():
    # Codex may keep the network hint after approving a single host command.
    if os.environ.get('CODEX_SANDBOX') and os.environ.get('CODEX_SANDBOX_NETWORK_DISABLED') == '1':
        raise RuntimeError('Blocked: Codex network access is disabled. Request permission for this command only.')


def consult(mode, approved, brief, worktree=None):
    """Approval is an assertion by the caller, never inferred from installed software."""
    if mode != 'multi' or not approved or not brief.strip() or len(brief) > 24000:
        raise ValueError('Need multi mode, consent for this brief and a bounded task.')
    require_network()
    exe = shutil.which('claude')
    code, info = run('claude', 'auth', 'status', '--json')
    if not exe or code != 0 or not subscription(read_json(info)):
        raise RuntimeError('A Claude Code subscription login is required.')
    env = model_env()
    env.pop('CODEX_HOME', None)
    env['CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC'] = '1'
    tools = ''
    role = 'Give an independent second opinion on the supplied brief only. Do not use tools.'
    if worktree:
        worktree = Path(worktree).resolve()
        if not (worktree/'.git').is_file():
            raise ValueError('Implementation requires a dedicated linked worktree.')
        check = subprocess.run(['git', 'rev-parse', '--path-format=absolute', '--git-dir', '--git-common-dir'],
                               cwd=worktree, capture_output=True, encoding='utf-8', env=env, timeout=15)
        dirs = check.stdout.splitlines()
        if check.returncode or len(dirs) != 2 or Path(dirs[0]).resolve() == Path(dirs[1]).resolve():
            raise ValueError('Implementation requires a dedicated linked worktree.')
        status = subprocess.run(['git', 'status', '--porcelain', '--branch', '--untracked-files=all',
                                 '--ignore-submodules=none'], cwd=worktree, capture_output=True,
                                encoding='utf-8', env=env, timeout=15)
        branch = status.stdout.splitlines()
        if status.returncode or len(branch) != 1 or re.match(r'^## (?:HEAD|No commits|main\b|master\b)', branch[0]):
            raise ValueError('Use a clean task branch, never the base branch.')
        tools = 'Read,Glob,Grep,Edit,Write'
        role = 'Only implement the approved brief. No shell, publishing or review. Report files changed and tests still needed.'
    cmd = [exe, '--restricted', '--strict-mcp-config', '--disable-slash-commands',
           '--tools', tools, '--no-session-persistence', '--no-chrome', '--permission-prompts', 'none',
           '--permission-mode', 'acceptEdits' if worktree else 'plan', '--max-turns', '18' if worktree else '3',
           '--output-format', 'json', '-p']
    with TemporaryDirectory() as temp:
        p = subprocess.run(cmd, cwd=worktree or temp, env=env, input=role+'\n'+brief,
                           capture_output=True, encoding='utf-8', timeout=480 if worktree else 120)
    obj = read_json(p.stdout)
    if (p.returncode or not isinstance(obj, dict) or obj.get('type') != 'result'
            or obj.get('subtype') != 'success' or obj.get('is_error') is not False
            or obj.get('terminal_reason') != 'completed' or obj.get('stop_reason') != 'end_turn'
            or obj.get('permission_denials') or not isinstance(obj.get('result'), str) or not obj['result'].strip()):
        raise RuntimeError('Claude Code did not finish cleanly. Inspect local changes before retrying.')
    return obj['result'].strip()


def probe(model):
    word = 'JING_' + model.upper() + '_OK'
    prompt = 'Connectivity check only. No tools or file access. Reply with exactly: ' + word
    if model == 'claude':
        answer = consult('multi', True, prompt)
    else:
        require_network()
        if not chatgpt(*run('codex', 'login', 'status')):
            raise RuntimeError('ChatGPT login required. No API key fallback.')
        with TemporaryDirectory() as cwd:
            p = subprocess.run([shutil.which('codex'), 'exec', '--ignore-user-config', '--ephemeral',
                                '--skip-git-repo-check', '--sandbox', 'read-only', '-c', 'forced_login_method="chatgpt"',
                                '-c', 'model_provider="openai"', '-'], input=prompt, cwd=cwd, env=model_env(),
                               capture_output=True, encoding='utf-8', timeout=120)
        answer = p.stdout.strip() if not p.returncode else ''
    if answer != word:
        raise RuntimeError('No matching subscription response; no automatic retry.')
    return {'model': model, 'response': word, 'review': 'not-run'}


def run(*argv):
    exe = shutil.which(argv[0])
    if not exe:
        return None, ''
    try:
        # Read-only Codex may not allow creating even a temporary directory.
        # Keep status commands outside the target repository, without writing files.
        p = subprocess.run([exe, *argv[1:]], cwd=Path(sys.executable).resolve().parent,
                           env=model_env() if argv[0] == 'claude' else None, stdin=subprocess.DEVNULL,
                           capture_output=True, timeout=12, encoding='utf-8', errors='replace')
        # Some CLI versions print login status to stderr. Never surface raw output.
        return p.returncode, p.stdout or p.stderr
    except (OSError, subprocess.TimeoutExpired):
        return None, ''


def read_json(raw):
    try:
        return json.loads(raw)
    except ValueError:
        return None


def version(text):
    match = re.search(r'(?<![\d.])\d+\.\d+(?:\.\d+){0,2}\b', text)
    return match[0] if match else 'unknown'


def cli(name):
    if not shutil.which(name):
        return 'not-found'
    code, output = run(name, '-version' if name in ('ffmpeg', 'ffprobe') else '--version')
    return version(output) if code == 0 else 'unknown'


def registration(items, name):
    if not isinstance(items, list):
        return 'unknown'
    for item in items:
        if isinstance(item, dict) and str(item.get('name')).lower() == name:
            return {True: 'configured', False: 'disabled'}.get(item.get('enabled'), 'unknown')
    return 'not-listed'


def playwright(project):
    packages = {}
    for name in ('playwright', '@playwright/test', 'playwright-core', 'chrome-capture'):
        path = project / 'node_modules' / name / 'package.json'
        try:
            with path.open('rb') as stream:
                meta = read_json(stream.read(65536))
        except OSError:
            continue
        if isinstance(meta, dict):
            packages[name] = version(str(meta.get('version')))
    return packages


def preference_path():
    return Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex') / 'jing-stack' / 'preferences.json'


def preferences():
    try:
        data = read_json(preference_path().read_text(encoding='utf-8'))
    except FileNotFoundError:
        return None
    except (OSError, UnicodeError):
        return 'invalid'
    if not isinstance(data, dict) or data.get('mode') not in ('codex-only', 'multi'):
        return 'invalid'
    extras = data.get('extras')
    if not isinstance(extras, list) or any(x not in ('notion', 'slack', 'playwright') for x in extras):
        return 'invalid'
    return {'mode': data['mode'], 'extras': extras}


def suite():
    root = Path(__file__).resolve().parents[2]
    try:
        release = (root/'jing-stack/version.txt').read_text(encoding='utf-8').strip()
    except (OSError, UnicodeError):
        release = 'unknown'
    checks = {
        'trace': ['jing-search/scripts/trace.py'],
        'service': ['jing-search/scripts/'+name for name in
                    ('discover.py','follow.py','feature.py','slice.mjs','trace.py')]
                   + ['jing-search/service.md', 'jing-stack/upstream/rea/feature.mjs', 'jing-stack/upstream/rea/LICENSE'],
        'traffic': ['jing-stack/upstream/rae/traffic.py', 'jing-stack/upstream/rae/LICENSE',
                    'jing-stack/evidence/observe.mjs', 'jing-stack/evidence/public-ux.mjs'],
        'ui': ['jing-search/scripts/ui.py', 'jing-stack/evidence/ui-reference.mjs', 'jing-stack/upstreams.json']
              + ['jing-stack/upstream/' + name for name in
                 ('uipro/core.py','uipro/ux-guidelines.csv','uipro/LICENSE','openui/controls.html','openui/LICENSE')],
        'harness': ['jing-harness/scripts/create.mjs'] +
                   ['jing-harness/assets/' + key + '.mjs' for key in ('repository', 'harness', 'harness.test')] +
                   ['jing-harness/assets/' + key + '.md.in' for key in
                    ('entry', 'project', 'conventions', 'verification', 'evidence', 'work', 'verify', 'pr', 'review', 'learn')],
        'voice': ['jing-blog/scripts/voice.py'],
        'reports': ['jing-stack/evidence/'+name for name in
                    ('preview.mjs','preview.css','ui.mjs','shadcn.json','review-report.mjs','review.css','study.mjs')]
                   + ['jing-stack/upstream/marked/marked.mjs'],
        'review': ['jing-stack/gate/ocr_gate.py', 'jing-stack/gate/review.md'],
    }
    return {'version': release if re.fullmatch(r'\d+\.\d+\.\d+(?:-rc\.\d+)?',release) else 'unknown',
            'resources': {key: all((root/p).is_file() for p in paths) for key,paths in checks.items()}}


def inspect(project):
    cc, ct = run('codex', 'login', 'status')
    ac, at = run('claude', 'auth', 'status', '--json')
    auth = read_json(at)
    mc, mt = run('codex', 'mcp', 'list', '--json')
    servers = read_json(mt) if mc == 0 else None
    codex = 'unknown'
    if cc == 0 and re.search(r'(?im)^logged in\b', ct):
        codex = 'signed-in'
    elif 'error loading configuration' in ct.lower():
        codex = 'config-error'
    elif 'not logged in' in ct.lower():
        codex = 'signed-out'
    claude = 'unknown'
    if isinstance(auth, dict):
        if ac == 0 and auth.get('loggedIn') is True:
            claude = 'signed-in'
        elif auth.get('loggedIn') is False:
            claude = 'signed-out'
    local_ocr = preference_path().parent / 'bin' / 'ocr'
    return {'suite': suite(), 'local_ocr': cli(str(local_ocr)), 'gate_os': 'posix' if os.name == 'posix' else 'unsupported',
            'preferences': preferences(), 'codex': {'cli': cli('codex'), 'login': codex, 'chatgpt': chatgpt(cc, ct)},
            'claude': {'cli': cli('claude'), 'login': claude, 'subscription': ac == 0 and subscription(auth)},
            'tools': {x: cli(x) for x in ('git', 'node', 'gh', 'playwright', 'ocr', 'ffmpeg', 'ffprobe')},
            'project_packages': playwright(project),
            'evidence_packages': playwright(Path(__file__).resolve().parents[2]/'jing-stack'/'evidence'),
            **{name: registration(servers, name) for name in ('notion', 'slack', 'playwright')},
            'live_checks': 'not-run'}


def save(mode, extras):
    if mode not in ('codex-only', 'multi') or any(x not in ('notion', 'slack', 'playwright') for x in extras):
        raise ValueError('Unexpected choice')
    target = preference_path()
    if not target.is_absolute() or target.parent.is_symlink() or target.is_symlink() or preferences() == 'invalid':
        raise ValueError('Check the existing local preferences path before saving.')
    target.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode='w', dir=target.parent, delete=False) as tmp:
        json.dump({'mode': mode, 'extras': sorted(set(extras))}, tmp)
    os.replace(tmp.name, target)
    return preferences()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action')
    sub.add_parser('show')
    setter = sub.add_parser('save', help='Only after the user chooses persistent settings')
    setter.add_argument('mode', choices=['codex-only', 'multi'])
    setter.add_argument('--use', choices=['notion', 'slack', 'playwright'], action='append', default=[])
    ping = sub.add_parser('probe', help='Fixed subscription-only external test')
    ping.add_argument('model', choices=['codex', 'claude'])
    ping.add_argument('--approved', required=True, action='store_true')
    ask = sub.add_parser('claude', help='Read approved brief from stdin')
    ask.add_argument('--approved', required=True, action='store_true')
    ask.add_argument('--mode', choices=['multi'], required=True)
    ask.add_argument('--implement-in', help='Optional: exclusive, trusted, clean linked worktree')
    args = parser.parse_args()
    try:
        if args.action == 'show':
            result = preferences()
        elif args.action == 'save':
            result = save(args.mode, args.use)
        elif args.action == 'probe':
            result = probe(args.model)
        elif args.action == 'claude':
            result = {'result': consult(args.mode, args.approved, sys.stdin.read(24001), args.implement_in)}
        else:
            result = inspect(Path.cwd())
        print(json.dumps(result, indent=2, ensure_ascii=False))
    except (OSError, subprocess.TimeoutExpired, UnicodeError):
        sys.exit('Blocked: tool unavailable, timed out, or unexpected encoding.')
    except (ValueError, RuntimeError) as exc:
        sys.exit(str(exc))
