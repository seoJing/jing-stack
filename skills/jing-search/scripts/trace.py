"""Read small, pinned source ranges. No checkout, dependency install or upstream execution."""

import getopt
import hashlib
import json
import os
from pathlib import Path
import re
import sys

MAX_FILE = 2 * 1024 * 1024
ROLES = {'caller', 'implementation', 'test'}


def require(value, message):
    if not value:
        raise ValueError(message)


def display(text):
    # Do not let an upstream license or code excerpt control the terminal.
    return ''.join(c if c.isprintable() or c in '\t\n' else ' ' for c in text)


def field(row, key):
    value = row.get(key)
    require(isinstance(value, str) and value.strip() and len(value) <= 2000, f'Missing or invalid {key}.')
    return value.strip()


def path_name(value):
    require(
        isinstance(value, str)
        and re.fullmatch(r'[\w./@+() -]{1,300}', value)
        and not set(value.split('/')) & {'', '.', '..', '.git'},
        'Unsafe source path.',
    )
    return value


def read_blob(repo, rev, path, github):
    if repo == 'local':
        import subprocess

        def git(*args):
            try:
                return subprocess.run(
                    ['git', '--no-replace-objects', *args],
                    capture_output=True,
                    check=True,
                    timeout=15,
                    env=dict(os.environ, GIT_NO_LAZY_FETCH='1'),
                ).stdout
            except subprocess.SubprocessError as exc:
                raise ValueError('Could not read this revision and path from local Git.') from exc

        obj = f'{rev}:{path}'
        require(git('cat-file', '-t', rev) == b'commit\n', 'Use a full commit SHA.')
        require(int(git('cat-file', '-s', obj)) <= MAX_FILE, 'Source file is too large.')
        data = git('cat-file', 'blob', obj)
    else:
        from urllib.parse import quote
        from urllib.request import build_opener, HTTPRedirectHandler

        class NoRedirect(HTTPRedirectHandler):
            def redirect_request(self, *args, **kwargs):
                raise ValueError('Redirect refused. Pin the canonical GitHub repository.')

        require(github, 'Expected --github.')
        url = f'https://raw.githubusercontent.com/{repo}/{rev}/{quote(path)}'
        with build_opener(NoRedirect()).open(url, timeout=20) as stream:
            data = stream.read(MAX_FILE + 1)
    require(0 < len(data) <= MAX_FILE and b'\0' not in data, f'Expected UTF-8 text up to 2 MiB: {path}')
    return data.decode('utf-8')


def pinned_blob(repo, rev, path, github, cache):
    if repo == 'local':
        return read_blob(repo, rev, path, False)
    key = hashlib.sha256(f'{repo}/{rev}/{path}'.encode()).hexdigest()
    entry = cache / key if cache else None
    if entry and (cache.is_symlink() or entry.is_symlink()):
        raise ValueError('Use a trusted, non-symlink cache directory.')
    if entry and entry.exists():
        require(entry.is_file() and entry.stat().st_size <= MAX_FILE + 65, 'Invalid cache file.')
        saved, _, data = entry.read_bytes().partition(b'\n')
        require(
            saved == hashlib.sha256(key.encode() + data).hexdigest().encode(),
            'Corrupt cache. Use a clean directory.',
        )
        return data.decode('utf-8')
    require(github, 'Public source cache miss. Review the pinned paths before allowing --github.')
    text = read_blob(repo, rev, path, True)
    if entry:
        from tempfile import NamedTemporaryFile

        cache.mkdir(mode=0o700, parents=True, exist_ok=True)
        data = text.encode()
        with NamedTemporaryFile(dir=cache, delete=False) as tmp:
            tmp.write(hashlib.sha256(key.encode() + data).hexdigest().encode() + b'\n' + data)
        try:
            os.replace(tmp.name, entry)
        finally:
            Path(tmp.name).unlink(missing_ok=True)
    return text


def anchor_range(anchor, read, repo, rev, seen, show):
    path = path_name(field(anchor, 'path'))
    start, end = anchor['start'], anchor['end']
    lines = read(path).split('\n')
    if lines[-1] == '':
        lines.pop()
    require(
        type(start) is int
        and type(end) is int
        and 1 <= start <= end <= len(lines)
        and end - start < 60,
        f'Invalid line range in {path}.',
    )
    require((path, start, end) not in seen, 'Use distinct ranges for source anchors.')
    seen.add((path, start, end))
    selection = '\n'.join(lines[start - 1 : end])
    require(
        field(anchor, 'match') in selection, f'Expected symbol not found in {path}:{start}-{end}.'
    )
    require(len(selection) <= 12000, 'Choose a smaller excerpt.')
    proof = dict(
        role=anchor['role'],
        path=path,
        start=start,
        end=end,
        sha256=hashlib.sha256(selection.encode()).hexdigest(),
    )
    if show:
        print(f'\n{repo}@{rev} {path} [{anchor["role"]}]')
        for n, line in enumerate(lines[start - 1 : end], start):
            print(f'{n:5}  ' + display(line))
    return proof, selection


def trace(spec, github, show, cache=None):
    result = {'schema': 1, 'question': field(spec, 'question'), 'local': field(spec, 'local'), 'sources': []}
    sources = spec.get('sources')
    require(isinstance(sources, list) and 1 <= len(sources) <= 6, 'Choose 1–6 relevant sources.')
    for source in sources:
        repo, rev = field(source, 'repo'), field(source, 'revision')
        require(
            repo == 'local' or re.fullmatch(r'[\w-]+/[\w-][\w.-]*', repo, re.ASCII), 'Invalid GitHub slug.'
        )
        require(re.fullmatch(r'[a-f0-9]{40}(?:[a-f0-9]{24})?', rev), 'Pin a full commit SHA.')
        refs = source.get('anchors')
        require(
            isinstance(refs, list) and 3 <= len(refs) <= 12 and {a.get('role') for a in refs} == ROLES,
            'Trace caller, implementation and test separately.',
        )
        decision = {k: field(source, k) for k in ('observed', 'take', 'leave', 'revisit', 'probe')}
        decision.update(repo=repo, revision=rev, anchors=[])
        files = {}

        def read(path):
            if path not in files:
                files[path] = pinned_blob(repo, rev, path, github, cache)
            return files[path]

        if repo != 'local':
            license_path = path_name(field(source, 'license'))
            license_body = read(license_path)
            decision.update(
                license=license_path, licenseSha256=hashlib.sha256(license_body.encode()).hexdigest()
            )
            if show:
                print(f'{repo}@{rev} {license_path}\n' + display(license_body[:2400]))
        seen = set()
        for anchor in refs:
            proof, _ = anchor_range(anchor, read, repo, rev, seen, show)
            decision['anchors'].append(proof)
        result['sources'].append(decision)
    return result


def main():
    try:
        options, files = getopt.gnu_getopt(sys.argv[1:], 'h', ['help', 'github', 'show', 'out=', 'cache='])
        args = dict(options)
        if '--help' in args or '-h' in args or len(files) != 1:
            print(
                'trace.py SPEC.json [--show] [--github] [--cache PRIVATE_DIR] [--out DECISIONS.json]\n'
                'Display selected lines with --show. Only --github can retrieve pinned public files.\n'
                'A cache is optional. The output file omits the code itself.'
            )
            return 0 if '--help' in args or '-h' in args else 2
        if len(options) != len(args):
            raise ValueError('Specify each option only once.')
        spec = json.loads(Path(files[0]).read_text(encoding='utf-8'))
        cache = Path(args['--cache']) if '--cache' in args else None
        data = trace(spec, '--github' in args, '--show' in args, cache)
        report = json.dumps(data, indent=2, ensure_ascii=False) + '\n'
        if '--out' in args:
            with open(
                args['--out'], 'x', encoding='utf-8', opener=lambda p, flags: os.open(p, flags, 0o600)
            ) as fp:
                fp.write(report)
        else:
            print(report, end='')
        return 0
    except (getopt.GetoptError, ValueError, KeyError, AttributeError, TypeError, OSError) as exc:
        sys.exit(f'No verified trace: {exc}')


if __name__ == '__main__':
    sys.exit(main())
