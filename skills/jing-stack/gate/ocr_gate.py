#!/usr/bin/env python3
"""Fail-closed publication gate for OCR v1.13.12 (f921d6a0)."""
import argparse
from collections import Counter
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile

if os.name != 'posix':
    sys.exit('Use a macOS/Linux workspace for the publication gate; no review started.')
import fcntl


VERSION = 'v1.13.12'
BUILD = b'open-code-review v1.13.12 (f921d6a0) '
OID = re.compile(r'(?:[0-9a-f]{40}|[0-9a-f]{64})\Z')
# Keep moves as two reviewable paths, with the full removed and added text.
PATCH_FLAGS = ('--no-ext-diff', '--no-textconv', '--no-renames', '--src-prefix=a/',
               '--dst-prefix=b/', '--no-color', '-U3', '--end-of-options')
REGULAR_MODES = {b'100644', b'100755'}
CATEGORIES = {'bug', 'security', 'performance', 'maintainability', 'test', 'style',
              'documentation', 'other'}
SEVERITIES = {'critical', 'high', 'medium', 'low'}
INCOMPLETE_REASONS = {'input_truncated', 'input_unreadable', 'review_not_completed', 'other'}


class Blocked(Exception):
    pass


def need(condition, message):
    if not condition:
        raise Blocked(message)


def command(args, cwd, env, timeout):
    return subprocess.run(args, cwd=cwd, env=env, timeout=timeout, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def digest(*fields):
    h = hashlib.sha256()
    for field in fields:
        h.update(len(field).to_bytes(8, 'big'))
        h.update(field)
    return h.hexdigest()


def nul(data):
    return data[:-1].split(b'\0') if data else []


def strict_json(data):
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError('duplicate key')
        return obj

    def invalid_constant(_):
        raise ValueError('invalid constant')

    return json.loads(data.decode('utf-8'), object_pairs_hook=unique,
                      parse_constant=invalid_constant)


def review_chunks(text):
    # Preserve every character while keeping the JSON file readable in bounded ranges.
    chunks = []
    for line in text.splitlines(keepends=True):
        for offset in range(0, len(line), 1000):
            chunks.append(line[offset:offset + 1000])
    return chunks


@dataclass(frozen=True)
class Candidate:
    branch: bytes
    base: str
    patch: bytes
    raw: bytes
    coverage: list
    assets: dict
    review_patch: bytes
    rules: list
    instructions: bytes

    def payload(self, fingerprint):
        rules = [{**group, 'rule': review_chunks(group['rule'])} for group in self.rules]
        return json.dumps({'fingerprint': fingerprint, 'files': self.coverage, 'rules': rules,
                           'patch': review_chunks(self.review_patch.decode('utf-8'))}, sort_keys=True,
                          ensure_ascii=False, indent=2).encode('utf-8')

    @property
    def fingerprint(self):
        # Bind the exact review input (except its own fingerprint) and the local-only assets.
        return digest(b'jing-stack-ocr-gate/candidate-v2', self.branch, self.base.encode(),
                      self.raw, self.patch, self.payload(''), self.instructions)

    def checked_payload(self):
        body = self.payload(self.fingerprint)
        need(len(body) <= 100_000, f'Review snapshot is too large: {self.fingerprint} '
             f'files={len(self.coverage)} bytes={len(body)} limit=100000.')
        return body


class Worktree:
    def __init__(self, assets=None):
        self.assets = {} if assets is None else assets
        # Prevent parent Git processes or callers from redirecting OCR to another index/repo.
        allowed = {'GIT_AUTHOR_NAME', 'GIT_AUTHOR_EMAIL', 'GIT_AUTHOR_DATE', 'GIT_ASKPASS',
                   'GIT_COMMITTER_NAME', 'GIT_COMMITTER_EMAIL', 'GIT_COMMITTER_DATE',
                   'GIT_PAGER', 'GIT_TERMINAL_PROMPT'}
        count = os.environ.get('GIT_CONFIG_COUNT', '')
        if count in ('0', '1', '2'):
            allowed.add('GIT_CONFIG_COUNT')
            for n in range(int(count)):
                key, value = f'GIT_CONFIG_KEY_{n}', f'GIT_CONFIG_VALUE_{n}'
                need(os.environ.get(key, '').lower() in ('credential.interactive', 'credential.guiprompt')
                     and os.environ.get(value) in ('false', '0'), 'Unsafe inherited Git config override.')
                allowed.update((key, value))
        need(not any(k.startswith('GIT_') and k not in allowed for k in os.environ),
             'Unset inherited GIT_* overrides before running the gate.')
        self.env = dict(os.environ, GIT_OPTIONAL_LOCKS='0', GIT_NO_REPLACE_OBJECTS='1')
        self.root = Path.cwd()
        self.root = Path(os.fsdecode(self.git('rev-parse', '--show-toplevel').rstrip(b'\n'))).resolve()
        self.gitdir = Path(os.fsdecode(self.git('rev-parse', '--absolute-git-dir').rstrip(b'\n'))).resolve()
        common = Path(os.fsdecode(self.git('rev-parse', '--path-format=absolute',
                                          '--git-common-dir').rstrip(b'\n'))).resolve()
        need(self.gitdir != common and (self.root / '.git').is_file(),
             'Run in a dedicated linked Git worktree, not the primary checkout.')
        s = self.gitdir.stat()
        self.key = digest(os.fsencode(self.root), os.fsencode(self.gitdir),
                          f'{s.st_dev}:{s.st_ino}'.encode())

    def git(self, *args):
        p = command(('git', '-c', 'core.quotepath=false', '-c', 'diff.autoRefreshIndex=false', *args),
                    self.root, self.env, 60)
        need(p.returncode == 0 and not p.stderr, 'Git could not inspect the candidate cleanly.')
        return p.stdout

    def workspace(self, staged):
        for name in ('MERGE_HEAD', 'CHERRY_PICK_HEAD', 'REVERT_HEAD', 'rebase-apply',
                     'rebase-merge', 'sequencer', 'BISECT_START'):
            need(not (self.gitdir / name).exists(), 'Finish the in-progress Git operation first.')
        branch = self.git('symbolic-ref', 'HEAD').strip()
        need(branch.startswith(b'refs/heads/'), 'Check out the task branch.')
        head = self.git('rev-parse', '--verify', 'HEAD^{commit}').strip().decode('ascii')
        need(OID.fullmatch(head), 'Could not resolve the base commit.')
        need(all(e.startswith(b'H ') for e in nul(self.git('ls-files', '-v', '-z'))),
             'Hidden or conflicted index entries are unsupported.')
        status = nul(self.git('status', '--porcelain=v1', '-z', '--untracked-files=all',
                              '--no-renames', '--ignore-submodules=none'))
        need(all(e[:2] in (b'A ', b'M ', b'D ') for e in status) if staged else not status,
             'Unstaged, untracked, or unsupported changes are present.')
        return branch, head

    def candidate(self):
        branch, head = self.workspace(staged=True)
        candidate = self.diff(branch, head, '--cached')
        need(candidate.patch == self.git('diff', *PATCH_FLAGS, head, '--'),
             'The OCR workspace diff does not exactly match the staged patch.')
        return candidate

    def diff(self, branch, base, *target):
        # Use plumbing to enumerate all paths independently of OCR/patch selection.
        cached = target == ('--cached',)
        args = target + (base,) if cached else (base,) + target
        raw = self.git('diff', '--raw', '-z', '--no-renames', '--no-abbrev',
                       '--ignore-submodules=none', *args, '--')
        entries = iter(nul(raw))
        paths = {}
        assets = {}
        for header in entries:
            old, new, _, new_oid, change = header.split()
            path = next(entries)
            need((change == b'A' and old == b':000000' and new in REGULAR_MODES)
                 or (change == b'M' and old[1:] in REGULAR_MODES and new in REGULAR_MODES)
                 or (change == b'D' and old[1:] in REGULAR_MODES and new == b'000000'),
                 'Only regular text additions, modifications, and deletions are supported.')
            # Plain headers have the same path on both sides. Reject path quoting or
            # normalization cases we do not implement, rather than guess what OCR sees.
            need(not any(b < 32 or b == 127 for b in path) and not set(path).intersection(b'\\"'),
                 'Unsupported path encoding in the candidate.')
            name = path.decode('utf-8')
            paths[name] = path
            if name in self.assets:
                need(change == b'A' and new == b'100644', 'Only new non-executable image assets are supported.')
                size = int(self.git('cat-file', '-s', new_oid.decode('ascii')))
                need(0 < size <= 2_000_000, 'Image exceeds the local asset size limit.')
                blob = self.git('cat-file', 'blob', new_oid.decode('ascii'))
                assets[name] = verify_image(name, blob, self.assets[name])
            if change == b'D':
                if cached:
                    need(not os.path.lexists(self.root / name), 'A staged deletion still exists in the worktree.')
            elif cached:
                need(stat.S_ISREG((self.root / name).lstat().st_mode)
                     and self.git('hash-object', '--no-filters', '--', name).strip() == new_oid,
                     'Working file bytes differ from the staged blob (possibly checkout filters).')
        patch = self.git('diff', *(target if cached else ()), *PATCH_FLAGS,
                         base, *(target if not cached else ()), '--')
        need(paths and patch, 'No staged candidate to review.')
        need(assets.keys() == self.assets.keys(), 'Every approved image must be a new path in the candidate.')
        expected, review_patch = expected_coverage(patch, paths, assets)
        coverage = [{'path': item['path'], 'fingerprint': item['fingerprint']}
                    for item in expected.values()]
        rules = resolve_rules(self, {item['path'] for item in coverage})
        instructions = Path(__file__).resolve().with_name('review.md').read_bytes()
        need(instructions.strip(), 'Trusted Claude Code review skill is empty.')
        return Candidate(branch, base, patch, raw, coverage, assets, review_patch, rules, instructions)

    def ignored(self):
        return self.git('ls-files', '-z', '--others', '--ignored', '--exclude-standard')

    def committed(self, commit):
        need(OID.fullmatch(commit), 'Specify the full commit object ID for push verification.')
        branch, head = self.workspace(staged=False)
        need(head == commit, 'The requested push commit is not the task worktree HEAD.')
        parents = self.git('rev-list', '--parents', '-n', '1', commit).split()
        need(len(parents) == 2, 'Push verification requires exactly one parent.')
        return self.diff(branch, parents[1].decode('ascii'), commit)


def verify_image(name, blob, sha256):
    from io import BytesIO
    suffix = Path(name).suffix
    formats = {'.png': 'PNG', '.webp': 'WEBP'}
    need(suffix in formats and 'public' in Path(name).parts and '..' not in Path(name).parts,
         'Only explicitly approved PNG/WebP files under public are supported.')
    need(hashlib.sha256(blob).hexdigest() == sha256, 'Image SHA-256 differs from the approved asset.')
    try:
        from PIL import Image
        with Image.open(BytesIO(blob), formats=[formats[suffix]]) as img:
            need(0 < img.width * img.height <= 4_000_000 and not getattr(img, 'is_animated', False),
                 'Asset must be a still image within the pixel limit.')
            img.verify()
        with Image.open(BytesIO(blob), formats=[formats[suffix]]) as img:
            img.load()
            dimensions = [img.width, img.height]
    except ImportError as exc:
        raise Blocked('Pillow is required for local image verification.') from exc
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise Blocked('Image failed local format or decode verification.') from exc
    return {'sha256': sha256, 'format': formats[suffix], 'dimensions': dimensions}


def expected_coverage(patch, paths, assets):
    # f921d6a0: internal/diff/parser.go and internal/agent/agent.go. For a
    # regular add/modify OCR preserves both header paths, strips the extended
    # index line and normalizes CRLF before calculating its item fingerprint.
    patch.decode('utf-8')
    need(b'\0' not in patch, 'Binary changes do not have reviewable text coverage.')
    parts = re.split(rb'(?m)(?=^diff --git )', patch)
    need(parts[0] == b'', 'Unsupported patch header.')
    by_header = {b'diff --git a/' + p + b' b/' + p: (name, p) for name, p in paths.items()}
    expected = {}
    reviewed_parts = []
    for part in parts[1:]:
        lines = [line.removesuffix(b'\r') for line in part.split(b'\n')]
        need(lines[0] in by_header, 'Unexpected or duplicate OCR patch path.')
        name, path = by_header.pop(lines[0])
        binary = any(l.startswith((b'Binary files ', b'GIT binary patch')) for l in lines)
        if name in assets:
            need(binary, 'An approved image did not produce a binary Git diff.')
            continue
        need(not binary,
             'Binary changes do not have reviewable text coverage.')
        reviewed_parts.append(part)
        normalized = b'\n'.join(l for l in lines if not l.startswith(b'index ')).rstrip(b'\r\n')
        item_id = hashlib.sha256(b'review\0workspace\0' + path + b'\0' + path).hexdigest()
        fp = hashlib.sha256(b'workspace\0' + path + b'\0' + path + b'\0' + normalized).hexdigest()
        expected[item_id] = {'item_id': item_id, 'path': name, 'fingerprint': fp}
    need(not by_header and expected, 'The patch omits changed paths.')
    return expected, b''.join(reviewed_parts)


def resolve_rules(wt, paths):
    exe = pinned_ocr(wt)
    rules = command((exe, 'delegate', 'rule', '--format', 'json', '--', *sorted(paths)),
                    wt.root, wt.env, 30)
    try:
        need(rules.returncode == 0 and not rules.stderr, 'Could not resolve local OCR rules.')
        resolved = strict_json(rules.stdout)
        groups = resolved['groups']
        ruled = [path for group in groups for path in group['files']]
        need(resolved['schema_version'] == '1' and isinstance(groups, list)
             and all(isinstance(g['rule'], str) for g in groups)
             and len(ruled) == len(paths) and set(ruled) == paths,
             'Local OCR rules do not cover the exact staged paths.')
        return groups
    except (AttributeError, ValueError, TypeError, KeyError, IndexError) as exc:
        raise Blocked('Unreadable or unknown local OCR rules.') from exc


def validate_review_coverage(output, candidate):
    need(isinstance(output, dict), 'Malformed structured Claude Code review output.')
    issues = []
    status = output.get('status')
    reason = output.get('incomplete_reason')
    if status == 'incomplete':
        issues.append('review status is incomplete')
        if isinstance(reason, str) and reason in INCOMPLETE_REASONS:
            issues.append(f'incomplete reason: {reason}')
        else:
            issues.append('missing or invalid incomplete reason')
    elif status == 'complete':
        if reason != 'none':
            issues.append('complete review has an inconsistent incomplete reason')
    else:
        issues.append('missing or invalid review status')
    if output.get('fingerprint') != candidate.fingerprint:
        issues.append('candidate fingerprint mismatch')
    reviewed = output.get('reviewed')
    valid_entries = isinstance(reviewed, list) and all(
        isinstance(item, dict) and set(item) == {'path', 'fingerprint'}
        and isinstance(item['path'], str) and isinstance(item['fingerprint'], str)
        for item in reviewed)
    if not valid_entries:
        issues.append('malformed per-file coverage')
    elif sorted(reviewed, key=lambda x: x['path']) != sorted(candidate.coverage, key=lambda x: x['path']):
        expected = {item['path']: item['fingerprint'] for item in candidate.coverage}
        counts = Counter(item['path'] for item in reviewed)
        missing = expected.keys() - counts.keys()
        duplicates = {path for path in expected if counts[path] > 1}
        mismatched = {item['path'] for item in reviewed if item['path'] in expected
                      and item['fingerprint'] != expected[item['path']]}
        unexpected = sum(count for path, count in counts.items() if path not in expected)
        issues.append(f'coverage count {len(reviewed)}/{len(candidate.coverage)}')
        # Only echo paths from the approved local candidate, never model-supplied values.
        for label, paths in (('missing reviewed paths', missing),
                             ('duplicate reviewed paths', duplicates),
                             ('file fingerprint mismatch', mismatched)):
            if paths:
                issues.append(f'{label}: {json.dumps(sorted(paths))}')
        if unexpected:
            issues.append(f'unexpected reviewed path entries: {unexpected}')
    need(not issues, 'Claude Code reported incomplete staged-file coverage or a different candidate: '
         + '; '.join(issues) + '.')


def claude_review(wt, candidate):
    payload = candidate.checked_payload()
    coverage = candidate.coverage
    paths = {item['path'] for item in coverage}
    claude = shutil.which('claude')
    need(claude, 'Claude Code is not on PATH.')
    env = {k: v for k, v in wt.env.items() if k in ('HOME','USER','LOGNAME','PATH','LANG','LC_ALL','TMPDIR')}
    env['CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC'] = '1'
    try:
        with tempfile.TemporaryDirectory(prefix='jing-stack-claude-review-') as work:
            auth = command((claude, 'auth', 'status', '--json'), work, env, 20)
            need(auth.returncode == 0, 'Claude Code subscription sign-in is unavailable.')
            info = strict_json(auth.stdout)
            need(info.get('loggedIn') is True and info.get('authMethod') == 'claude.ai'
                 and info.get('apiProvider') == 'firstParty'
                 and info.get('subscriptionType') in ('pro', 'max', 'team', 'enterprise'),
                 'Claude Code must use a signed-in subscription, not an API key or gateway.')

            # Materialize the internal reviewer only here; Codex must not discover a third skill.
            plugin = Path(work) / 'reviewer'
            (plugin / '.claude-plugin').mkdir(parents=True)
            (plugin / '.claude-plugin/plugin.json').write_text('{"name":"jing-stack-review"}')
            (plugin / 'skills/review').mkdir(parents=True)
            (plugin / 'skills/review/SKILL.md').write_bytes(candidate.instructions)
            (Path(work) / 'review-input.json').write_bytes(payload)
            text = {'type': 'string'}
            def object_of(properties):
                return {'type': 'object', 'properties': properties,
                        'required': list(properties), 'additionalProperties': False}
            schema = object_of({
                'status': {'enum': ['complete', 'incomplete']},
                'incomplete_reason': {'enum': sorted(INCOMPLETE_REASONS | {'none'})}, 'fingerprint': text,
                'reviewed': {'type': 'array', 'items': object_of({'path': text, 'fingerprint': text})},
                'findings': {'type': 'array', 'items': object_of({
                    'path': text, 'line': {'type': 'integer'}, 'severity': {'enum': sorted(SEVERITIES)},
                    'category': {'enum': sorted(CATEGORIES)}, 'detail': text})}})
            run = command((claude, '--restricted', '--strict-mcp-config', '--plugin-dir', str(plugin),
                           '--tools', 'Read', '--allowedTools', 'Read', '--permission-mode', 'plan',
                           '--permission-prompts', 'none', '--no-session-persistence', '--no-chrome',
                           '--max-turns', '8', '--output-format', 'json', '--json-schema', json.dumps(schema),
                           '-p', '/jing-stack-review:review'), work, env, 8 * 60)
        need(run.returncode == 0, f'Claude Code exited {run.returncode}; review not completed.')
        result = strict_json(run.stdout)
        # Claude Code may finish through its structured-output tool rather than end_turn.
        need(result['type'] == 'result' and result['subtype'] == 'success'
             and result['terminal_reason'] == 'completed' and result['is_error'] is False
             and result['stop_reason'] in ('end_turn', 'tool_use')
             and result.get('permission_denials', []) == [], 'Claude Code did not complete the review cleanly.')
        output = result['structured_output']
        validate_review_coverage(output, candidate)
        need(isinstance(output['findings'], list), 'Unknown Claude Code findings shape.')
        blocking, advisory = [], []
        for item in output['findings']:
            need(item['path'] in paths and type(item['line']) is int and item['line'] > 0
                 and item['severity'] in SEVERITIES and item['category'] in CATEGORIES
                 and isinstance(item['detail'], str) and item['detail'].strip(), 'Unknown Claude Code finding.')
            text = ' '.join(item['detail'][:600].split())
            text = ''.join(char for char in text if char.isprintable())
            summary = f"{item['path']}:{item['line']} [{item['severity']}/{item['category']}] {text}"
            if item['severity'] in ('critical', 'high') or item['category'] in ('bug', 'security'):
                blocking.append(summary)
            else:
                advisory.append(summary)
        for note in advisory:
            print('ADVISORY: ' + note, file=sys.stderr)
        if blocking:
            raise Blocked('Claude Code reported blocking findings:\n  ' + '\n  '.join(blocking))
    except (AttributeError, ValueError, TypeError, KeyError, IndexError) as exc:
        raise Blocked('Unreadable or unknown Claude Code delegation output.') from exc


def pinned_ocr(wt):
    exe = shutil.which('ocr')
    need(exe, 'Pinned ocr executable was not found on PATH.')
    exe = Path(exe).resolve()
    version = command((exe, '--version'), wt.root, wt.env, 15)
    need(version.returncode == 0 and version.stdout.startswith(BUILD),
         'Unsupported OCR executable: use v1.13.12 (f921d6a0) on PATH.')
    return exe


def review(wt, approved_fingerprint=None):
    if approved_fingerprint is None:
        need(sys.stdin.isatty() and sys.stdout.isatty(), 'Approval required: use an interactive terminal or an explicitly chat-approved fingerprint.')
    candidate = wt.candidate()
    ignored = wt.ignored()
    if approved_fingerprint is None:
        challenge = 'APPROVE ' + candidate.fingerprint
        print(f'Base: {candidate.base}\nCandidate: {candidate.fingerprint}\n'
              'Task head: inspect the staged diff before authorizing OCR (sends the text patch, OCR rules and reviewer instructions to Anthropic via Claude Code).\n'
              f'To authorize this exact candidate, type {challenge}', flush=True)
        need(sys.stdin.readline(256).rstrip('\r\n') == challenge, 'Approval not given.')
    else:
        need(approved_fingerprint == candidate.fingerprint,
             'Approved fingerprint does not match the current staged candidate.')
    need(wt.candidate() == candidate and wt.ignored() == ignored, 'Candidate changed during approval.')
    claude_review(wt, candidate)
    need(wt.candidate() == candidate and wt.ignored() == ignored,
         'Candidate or ignored file inventory changed during Claude Code review.')
    return candidate


def state_dir():
    directory = Path(tempfile.gettempdir()) / f'jing-stack-ocr-gate-{os.getuid()}'
    directory.mkdir(mode=0o700, exist_ok=True)
    s = directory.lstat()
    need(stat.S_ISDIR(s.st_mode) and s.st_uid == os.getuid() and stat.S_IMODE(s.st_mode) == 0o700,
         'Unsafe gate state directory.')
    return directory


def record(candidate):
    data = {'schema': 3, 'ocr': VERSION, 'engine': 'claude-code', 'base': candidate.base,
            'fingerprint': candidate.fingerprint}
    if candidate.assets:
        data['locally_verified_images'] = candidate.assets
    return data


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    modes = cli.add_subparsers(dest='mode', required=True)
    fingerprint = modes.add_parser('fingerprint', help='inspect staged candidate identity')
    preflight = modes.add_parser('preflight', help='measure the exact Claude Code input locally without review')
    review_parser = modes.add_parser('review', help='authorize and run the pinned OCR review')
    review_parser.add_argument('--approved-fingerprint', metavar='SHA256',
                               help='exact fingerprint already approved for OCR by the human in chat')
    verify = modes.add_parser('verify', help='check an existing approval and review')
    verify.add_argument('--push', metavar='FULL_COMMIT_OID', help='verify an exact post-commit HEAD')
    for parser in (fingerprint, preflight, review_parser, verify):
        parser.add_argument('--image', action='append', default=[], metavar='PATH=SHA256',
                            help='explicit new PNG/WebP to verify locally, never send to review')
    args = cli.parse_args()
    pushing = args.mode == 'verify' and args.push is not None
    try:
        images = {}
        for entry in args.image:
            name, _, sha256 = entry.rpartition('=')
            need(name and name not in images and re.fullmatch(r'[a-f0-9]{64}', sha256),
                 'Specify each image once as PATH=SHA256.')
            images[name] = sha256
        wt = Worktree(images)
        if args.mode == 'preflight':
            candidate = wt.candidate()
            ignored = wt.ignored()
            size = len(candidate.checked_payload())
            need(wt.candidate() == candidate and wt.ignored() == ignored, 'Candidate changed during preflight.')
            print(f'PREFLIGHT {candidate.fingerprint} files={len(candidate.coverage)} bytes={size} limit=100000; no review run')
            for name, image in candidate.assets.items():
                print(f'LOCAL IMAGE {name} {json.dumps(image)}')
            return 0
        directory = state_dir()
        receipt = directory / (wt.key + '.json')
        with (directory / (wt.key + '.lock')).open('ab') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if args.mode == 'review':
                receipt.unlink(missing_ok=True)
                candidate = review(wt, args.approved_fingerprint)
                fd, tmp = tempfile.mkstemp(dir=directory)
                try:
                    with os.fdopen(fd, 'w') as f:
                        json.dump(record(candidate), f)
                    os.replace(tmp, receipt)
                finally:
                    Path(tmp).unlink(missing_ok=True)
            else:
                try:
                    candidate = wt.committed(args.push) if pushing else wt.candidate()
                    if args.mode == 'verify':
                        need(receipt.is_file(), 'No passing OCR receipt; run an approved review.')
                        need(strict_json(receipt.read_bytes()) == record(candidate),
                             'The candidate or review engine changed; obtain approval and run a new review.')
                except (Blocked, ValueError, OSError, subprocess.TimeoutExpired, StopIteration):
                    receipt.unlink(missing_ok=True)
                    raise
        if pushing:
            print(f'PASS {candidate.fingerprint} base={candidate.base} commit={args.push}')
        else:
            prefix = '' if args.mode == 'fingerprint' else 'PASS '
            print(f'{prefix}{candidate.fingerprint} base={candidate.base}')
        return 0
    except Blocked as exc:
        print(f'BLOCKED: {exc}', file=sys.stderr)
    except (OSError, ValueError, subprocess.TimeoutExpired, StopIteration, KeyboardInterrupt, RecursionError):
        print('BLOCKED: gate could not complete safely; no publication authorized.', file=sys.stderr)
    return 1


if __name__ == '__main__':
    sys.exit(main())
