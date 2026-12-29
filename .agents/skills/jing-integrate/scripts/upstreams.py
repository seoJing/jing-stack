"""Read the project inventory. Only an explicit check --online contacts public registries."""
import argparse
from hashlib import sha256
from http.client import HTTPSConnection, HTTPException
import json
from pathlib import Path, PureWindowsPath
import re
import sys
from urllib.parse import quote


ROOT = Path(__file__).resolve().parents[4]
GITHUB = 'api.github.com'
NPM = 'registry.npmjs.org'
LIMIT = 8 * 1024 * 1024
LICENSE = re.compile(r'^(licen[cs]e|copying|notice|copyright|terms)([._-].*)?$', re.I)


def license_path(path):
    return bool(LICENSE.fullmatch(path.split('/')[-1]))


def watch_paths(item):
    files, originals = item.get('files', []), item.get('originalFiles', {})
    if not isinstance(files, (dict, list)) or not isinstance(originals, dict):
        raise ValueError('invalid files or originalFiles')
    paths = set(originals)
    for group in (item.get('watch', []), item.get('reference_files', []),
                  files if isinstance(files, list) else []):
        if not isinstance(group, list) or not all(isinstance(p, str) and p for p in group):
            raise ValueError('invalid watch paths')
        paths.update(group)
    return sorted(paths)


def request(host, path):
    # Direct anonymous HTTPS only. No git config, proxy credentials, redirects or retry.
    conn = HTTPSConnection(host, timeout=12)
    try:
        conn.request('GET', path, headers={'User-Agent': 'jing-integrate', 'Accept': 'application/json'})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(f'HTTP {response.status}')
        data = response.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise ValueError('response too large')
        return json.loads(data)
    finally:
        conn.close()


def inspect_local(item, row):
    files = []
    lock = item.get('lock')
    for rel in dict.fromkeys(item['local'] + item['verify'] + ([lock] if lock else [])):
        path = ROOT / rel
        if (not rel or PureWindowsPath(rel).anchor or '..' in PureWindowsPath(rel).parts
                or not path.resolve().is_relative_to(ROOT) or not path.exists()):
            row['local_issues'].append('missing or unsafe: ' + rel)
            continue
        if rel == lock:
            packages = json.loads(path.read_bytes())['packages']
            package = item['npm']
            declared = packages[''].get('dependencies', {}) | packages[''].get('devDependencies', {})
            resolved = packages.get('node_modules/' + package, {}).get('version')
            if declared.get(package) != item['version'] or resolved != item['version']:
                row['local_issues'].append('lock version: ' + package)
        if rel in item['local']:
            files.append(path)
    hashes = item.get('files')
    if not isinstance(hashes, dict):
        return
    for name, expected in hashes.items():
        if PureWindowsPath(name).name != name:
            raise ValueError('invalid digest filename')
        paths = [p / name if p.is_dir() else p for p in files if p.is_dir() or p.name == name]
        matches = {p for p in paths if p.resolve().is_relative_to(ROOT) and p.is_file()}
        if len(matches) != 1:
            row['local_issues'].append('missing or ambiguous: ' + name)
            continue
        data = matches.pop().read_bytes()
        if sha256(data).hexdigest() != expected:
            if sha256(data.replace(b'\r\n', b'\n')).hexdigest() == expected:
                row['normalized'].append(name)
            else:
                row['local_issues'].append('SHA256 mismatch: ' + name)


def valid(value, pattern):
    if not isinstance(value, str) or not re.fullmatch(pattern, value) or '..' in value:
        raise ValueError('invalid registry field')
    return value


def latest(item, row, api, get):
    track = item['track']
    if track == 'head':
        return get(GITHUB, api + '/commits?per_page=1')[0]['sha']
    if track == 'release':
        tag = get(GITHUB, api + '/releases/latest')['tag_name']
        row['latest_version'] = valid(tag, r'[\w.+/-]+')
        row['version_status'] = 'same' if tag.lstrip('v') == item['version'].lstrip('v') else 'changed'
        return get(GITHUB, api + '/commits/' + quote(tag, safe=''))['sha']
    if track != 'npm':
        raise ValueError('unknown track')
    package = valid(item['npm'], r'(?:@[\w.-]+/)?[\w.-]+')
    data = get(NPM, '/' + quote(package, safe='@') + '/latest')
    if data['name'] != package:
        raise ValueError('package mismatch')
    row['latest_version'] = valid(data['version'], r'[\w.+-]+')
    row['version_status'] = 'same' if data['version'] == item['version'] else 'changed'
    if item.get('integrity') and row['version_status'] == 'same':
        if data.get('dist', {}).get('integrity') != item['integrity']:
            row['review'].append('npm integrity')
    if isinstance(data.get('license'), str):
        row['npm_license'] = data['license']
        if data['license'] != item['license']:
            row['review'].append('npm license')
    return data.get('gitHead')


def relevant_notice(path, watched):
    directory = path.rpartition('/')[0]
    return license_path(path) and (not directory or path in watched or
                                   any(p.startswith(directory + '/') for p in watched))


def tree_changes(row, api, get):
    # Large comparisons omit paths. Check the pinned paths and applicable notices by
    # object ID, without fetching or executing a single blob from either revision.
    def files(rev):
        tree = get(GITHUB, f'{api}/git/trees/{rev}?recursive=1')
        if tree.get('truncated') is not False or not tree.get('tree'):
            raise ValueError('incomplete tree')
        return {entry['path']: (entry['mode'], entry['sha']) for entry in tree['tree']
                if entry['path'] in row['watched'] or relevant_notice(entry['path'], row['watched'])}

    old, new = files(row['rev']), files(row['latest_rev'])
    if not set(row['watched']).issubset(old):
        raise ValueError('unverified original paths')
    row['comparison'] = 'tree'
    return [dict(filename=p, status='removed' if p not in new else 'added' if p not in old else 'modified')
            for p in sorted(old.keys() | new.keys()) if old.get(p) != new.get(p)]


def compare(row, result, sources, api, get, diff):
    # GitHub returns the comparison's files on page one, capped at 300.
    if result['status'] != 'ahead' or not result['base_commit']['sha'].startswith(row['rev']):
        raise ValueError('check history and merge base')
    files = result['files']
    if not isinstance(files, list):
        raise ValueError('incomplete file list')
    incomplete = len(files) >= 300 or result.get('truncated')
    if incomplete and diff and row['watched']:
        files = tree_changes(row, api, get)
        incomplete = False
    for entry in files:
        status, name = entry['status'], entry['filename']
        if status not in ('added', 'removed', 'modified', 'renamed', 'copied', 'changed'):
            raise ValueError('unknown file status')
        previous = entry['previous_filename'] if status == 'renamed' else name
        if not all(isinstance(p, str) and p for p in (name, previous)):
            raise ValueError('invalid filename')
        paths = {previous, name}
        relevant = bool(paths.intersection(sources))
        license_file = any(relevant_notice(p, row['watched']) for p in paths)
        if relevant or license_file:
            change = {k: entry[k] for k in ('status', 'filename', 'additions', 'deletions')
                      if k in entry}
            if status == 'renamed':
                change['previous_filename'] = previous
            row['changes'].append(change)
            if relevant:
                row['related'] = 'changed'
            if license_file:
                row['license_status'] = 'changed'
    if incomplete:
        raise ValueError('incomplete file list (limit 300)')
    if sources and row['related'] != 'changed':
        row['related'] = 'same'
    if row['license_status'] != 'changed':
        row['license_status'] = 'same'


def links(row):
    """Point at both originals without printing source, local content or remote patches."""
    base = 'https://github.com/' + row['repo'] + '/blob/'
    by_path = {c.get('previous_filename', c['filename']): c for c in row['changes']}
    renamed = {c['filename'] for c in row['changes'] if c['status'] == 'renamed'}
    for old in sorted((set(row['watched']) - renamed) | set(by_path)):
        change = by_path.get(old, {})
        new = change.get('filename', old)
        complete = not row.get('error') and row['license_status'] != 'unknown'
        status = change.get('status', 'same' if complete else 'unknown')
        pair = {'path': old, 'status': status}
        if row.get('rev') and status != 'added':
            pair['before'] = base + row['rev'] + '/' + quote(old)
        if row.get('latest_rev') and status != 'removed' and (not row.get('error') or change):
            pair['after'] = base + row['latest_rev'] + '/' + quote(new)
        yield pair


def check(item, online=False, diff=False, get=request):
    item = item if isinstance(item, dict) else {}
    row = dict(item, watched=[],
               revision='unknown', version_status='unknown', related='unknown', license_status='unknown',
               changes=[], review=[], local_issues=[], normalized=[])
    if 'changes' in item:
        row['adaptation'] = item['changes']
    try:
        row['watched'] = watch_paths(item)
        sources = {p for p in row['watched'] if not license_path(p)}
        for key in ('local', 'verify'):
            if not isinstance(item.get(key), list) or not all(isinstance(p, str) for p in item[key]):
                raise ValueError('invalid or missing ' + key)
        inspect_local(item, row)
        repo = valid(item['repo'], r'[\w.-]+/[\w.-]+')
        api = '/repos/' + repo
        pin = valid(item['rev'], r'[a-f0-9]{7,40}') if item.get('rev') else None
        if online and item['track'] != 'manual':
            head = latest(item, row, api, get)
            if head or item['track'] != 'npm':
                row['latest_rev'] = valid(head, r'[a-f0-9]{40}')
            if pin and head:
                if head.startswith(pin):
                    row.update(revision='same', license_status='same')
                    if sources:
                        row['related'] = 'same'
                else:
                    row['revision'] = 'changed'
                    result = get(GITHUB, f'{api}/compare/{pin}...{head}?per_page=1')
                    compare(row, result, sources, api, get, diff)
    except (OSError, HTTPException, KeyError, IndexError, TypeError, ValueError, AttributeError) as exc:
        row['error'] = str(exc) if type(exc) is ValueError else type(exc).__name__
    if row['local_issues']:
        row['review'].append('local files')
    if row['related'] == 'changed':
        row['review'].append('port conflicts' if item.get('kind') in ('port', 'vendored') else 'usage')
    if row['license_status'] == 'changed':
        row['review'].append('license')
    if row['version_status'] == 'changed':
        row['review'].append('version')
    if row.get('error') or (online and row['related'] == 'unknown'):
        row['review'].append('manual comparison')
    if diff and (row.get('latest_rev') or not row.get('error')):
        row['diff'] = list(links(row))
    return row


def display(rows, checking):
    print('key | kind | upstream | track | pin | license | usage')
    for key, row in rows.items():
        if not isinstance(row, dict):
            print(key, '| invalid entry')
            continue
        pin = (str(row.get('version', '')) + ' ' + str(row.get('rev', ''))[:12]).strip()
        print(key, row.get('kind'), row.get('repo'), row.get('track'), pin, row.get('license'),
              row.get('usage'), sep=' | ')
        if checking:
            now = ' '.join(filter(None, [row.get('latest_version'), row.get('latest_rev', '')[:12]]))
            print('  latest:', now or 'unknown', '| revision:', row['revision'], '| version:', row['version_status'],
                  '| watched:', row['related'], '| license files:', row['license_status'])
            for name in ('error', 'local_issues', 'normalized', 'review', 'comparison', 'changes', 'npm_license'):
                if row.get(name):
                    print(' ', name, json.dumps(row[name], ensure_ascii=False))
            if 'diff' in row:
                print('  local:', ', '.join(row['local']))
                for pair in row['diff']:
                    print(' ', json.dumps(pair, ensure_ascii=False))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('command', choices=('list', 'check'), nargs='?', default='list')
    parser.add_argument('keys', nargs='*')
    parser.add_argument('--online', action='store_true', help='check public registries anonymously')
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--diff', action='store_true', help='show original file links and local paths')
    args = parser.parse_intermixed_args(argv)
    if args.command != 'check' and (args.online or args.diff):
        parser.error('--online and --diff require check')
    items = json.loads((ROOT / 'skills/jing-stack/upstreams.json').read_bytes())
    keys = dict.fromkeys(args.keys or items)
    if not keys.keys() <= items.keys():
        parser.error('unknown key: ' + ', '.join(sorted(keys.keys() - items.keys())))
    checking = args.command == 'check'
    rows = {k: check(items[k], args.online, args.diff) if checking else items[k] for k in keys}
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        display(rows, checking)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
