"""Scope a product feature before reading pinned files. Keep copying separate from observation."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from discover import SLUG, homepage, public_url, save_json  # noqa: E402
from trace import anchor_range, display, field, path_name, pinned_blob, require  # noqa: E402

ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,79}')
ROLES = {'caller', 'implementation', 'test'}


def load(path):
    def unique_keys(rows):
        obj = dict(rows)
        require(len(obj) == len(rows), 'Duplicate field in service map.')
        return obj

    require(path.is_file() and path.stat().st_size <= 1024 * 1024, 'Use a JSON file up to 1 MiB.')
    return json.loads(path.read_bytes(), object_pairs_hook=unique_keys)


def observation(note, limit=12):
    steps = note['steps']
    require(isinstance(steps, list) and 1 <= len(steps) <= limit, f'Expected 1–{limit} observed steps.')
    return dict(
        method=field(note, 'method'),
        steps=[dict(action=field(s, 'action'), result=field(s, 'result')) for s in steps],
        limit=field(note, 'limit'),
    )


def ui_study(spec, focus):
    """Record one public UI observation without fetching the page or inventing a repository."""
    service = spec['service']
    url = field(service, 'url')
    require(public_url(url) and ID.fullmatch(focus), 'Expected a public HTTPS address and a feature ID.')
    rule = spec['features'][focus]
    require('traffic' not in rule, 'UI observations cannot attest to network traffic.')
    ui = {key: field(rule, key) for key in ('unknown', 'take', 'leave', 'revisit', 'probe')}
    ui.update(name=field(service, 'name'), url=url, focus=focus, observation=observation(rule['observation'], 1))
    return dict(schema=1, question=field(rule, 'question'), local=field(rule, 'local'), sources=[], ui=ui)


def local_click(action, summary, method, path):
    url, button, result = action
    target = re.fullmatch(r'http://127\.0\.0\.1:([1-9]\d{0,4})(/.*)', url, re.ASCII)
    require(
        summary['repo'] == 'local' and target and 1024 <= int(target[1]) <= 65535
        and target[2] == summary['url'] and method in ('GET', 'POST')
        and button != result and all(re.fullmatch(r'[A-Za-z0-9_-]{1,64}', s) for s in (button, result)),
        'Use the exact loopback test page, two distinct test IDs and a known GET or POST route.',
    )
    helper = HERE.parents[1] / 'jing-stack/evidence/observe.mjs'
    run = subprocess.run(
        ['node', str(helper)], input=json.dumps(dict(url=url, button=button, result=result, method=method, path=path)),
        text=True, capture_output=True, timeout=30,
        env={k: v for k, v in os.environ.items() if k not in ('NODE_OPTIONS', 'NODE_PATH', 'DEBUG', 'PWDEBUG')},
    )
    require(run.returncode == 0, 'Local check incomplete. Check the test page, IDs, Chrome and evidence dependencies.')
    data = json.loads(run.stdout)
    ui = dict(button=button, result=result, appeared=data['appeared'], blocked=data['blocked'])
    endpoint = url[:target.start(2)] + path
    entries = (dict(request=dict(method=method, url=endpoint), response=dict(status=s)) for s in data['statuses'])
    return entries, ui


def local_entries(file, target):
    indices = target.get('entries')
    require(
        isinstance(indices, list) and 1 <= len(indices) <= 100
        and all(type(i) is int and i > 0 for i in indices) and len(set(indices)) == len(indices),
        'Select 1–100 distinct entry numbers for this action, starting at 1.',
    )
    try:
        require(not file.as_posix().startswith('//') and not file.is_symlink(), 'Expected local file.')
        entries = load(file)['log']['entries']
        require(isinstance(entries, list) and max(indices) <= len(entries), 'Invalid selection.')
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        # Parser errors and OS messages may contain input fragments or private filenames.
        raise ValueError('Check the local sanitized HAR (up to 1 MiB) and entry numbers.') from None
    return (entries[i - 1] for i in indices)


def traffic_summary(args, selection, excerpts):
    """Only an explicit observation and one route in the verified slice can contribute."""
    summary, rule, selected, _ = selection
    target = rule.get('traffic')
    require(isinstance(target, dict), 'Specify traffic for the selected focus.')
    node, method, path = (field(target, k) for k in ('node', 'method', 'path'))
    require(node in excerpts and selected[node]['role'] != 'test', 'Choose a selected caller or implementation.')
    require(method in ('GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'HEAD', 'OPTIONS'), 'Invalid HTTP method.')
    require(
        re.fullmatch(r'/[a-zA-Z0-9._~/-]{1,255}', path)
        and not set(path.split('/')[1:]) & {'', '.', '..'}
        and any(q + path + q in excerpts[node] for q in ('"', "'", '`')),
        'Expected a literal request path in the selected source range.',
    )
    adapter = HERE.parents[1] / 'jing-stack/upstream/rae'
    require((adapter / 'traffic.py').is_file(), 'Missing the bundled traffic adapter.')
    sys.path.insert(0, str(adapter))
    from traffic import observe

    report = dict(node=node, method=method)
    if args.observe_local:
        require('entries' not in target, 'Remove HAR entry numbers before a local click.')
        entries, report['ui'] = local_click(args.observe_local, summary, method, path)
        service = args.observe_local[0]
    else:
        service = summary['url']
        require(homepage(service), 'For an offline HAR use a canonical HTTPS service URL.')
        entries = local_entries(args.traffic, target)
    report['responses'] = observe(entries, service=service, method=method, path=path)
    return report


def select(spec, focus):
    """Use the same graph algorithm as the standalone adapter, before any source I/O."""
    require(ID.fullmatch(focus), 'Use a short feature ID.')
    nodes, links = spec['nodes'], spec['links']
    require(
        isinstance(nodes, dict) and 2 <= len(nodes) <= 150 and all(ID.fullmatch(k) for k in nodes),
        'Use 2–150 unique named nodes.',
    )
    require(isinstance(links, list) and 1 <= len(links) <= 400, 'Use 1–400 edges.')
    graph = {'nodes': [{'node_id': key} for key in nodes], 'edges': []}
    for i, link in enumerate(links):
        require(link['from'] in nodes and link['to'] in nodes, 'Unknown node in link.')
        graph['edges'].append(
            dict(
                edge_id=f'e{i}',
                source_node_id=link['from'],
                target_node_id=link['to'],
                relation=link.get('relation', 'uses'),
            )
        )
    rule = spec['features'].get(focus)
    require(rule and rule.get('entry') in nodes, 'Unknown focus or entry. Choose a feature in the map.')
    stops = rule.get('stop', [])
    require(isinstance(stops, list) and all(x in nodes for x in stops), 'Unknown stop node.')
    direction = rule.get('direction', 'outgoing')
    require(direction in ('outgoing', 'incoming', 'both'), 'Invalid direction.')
    args = ['node', str(HERE / 'slice.mjs'), '-', '--seed', rule['entry'], '--direction', direction]
    for node in stops:
        args.extend(('--stop', node))
    run = subprocess.run(
        args,
        input=json.dumps(graph),
        capture_output=True,
        text=True,
        timeout=10,
        env={k: v for k, v in os.environ.items() if k not in ('NODE_OPTIONS', 'NODE_PATH')},
    )
    require(run.returncode == 0, run.stderr.strip()[:400] or 'Failed to select the feature.')
    subset = json.loads(run.stdout)
    keys = set(subset['nodes'])
    selected = {k: v for k, v in nodes.items() if k in keys}
    active = [link for i, link in enumerate(links) if f'e{i}' in subset['edges']]
    require(2 <= len(selected) <= 20, 'Choose a smaller connected slice with a caller and implementation.')
    roles = {n['role'] for n in selected.values()}
    require({'caller', 'implementation'} <= roles <= ROLES, 'Missing caller or implementation.')
    return rule, selected, active, subset['omitted']


def plan(spec, focus):
    service = spec['service']
    repo, rev, url = (field(service, k) for k in ('repo', 'revision', 'url'))
    require(repo == 'local' or SLUG.fullmatch(repo), 'Invalid public repository.')
    require(re.fullmatch(r'[a-f0-9]{40}(?:[a-f0-9]{24})?', rev), 'Pin a full commit SHA.')
    local_path = repo == 'local' and re.fullmatch(r'/[A-Za-z0-9_./~-]{0,255}', url) and not (
        '//' in url or set(url.split('/')) & {'.', '..'}
    )
    require(homepage(url) or local_path, 'Supply a canonical public service URL or a local test page path.')
    rule, selected, links, omitted = select(spec, focus)
    files = {path_name(field(n, 'path')) for n in [service['identity'], *selected.values()]}
    if service.get('license') is not None:
        files.add(path_name(field(service, 'license')))
    require(len(files) <= 12, 'Choose a smaller feature. Limit is 12 files including provenance.')
    summary = dict(
        repo=repo,
        revision=rev,
        url=url,
        focus=focus,
        paths=sorted(files),
        nodes=list(selected),
        omitted=omitted,
    )
    return summary, rule, selected, links


def anchored(node, body):
    """Resolve a unique needle with a small context window when fixed lines are inconvenient."""
    if 'start' in node or 'end' in node:
        return node
    needle = field(node, 'match')
    require('\n' not in needle, 'Use one line for a unique symbol, or supply an explicit range.')
    lines = body.split('\n')
    if not lines[-1]:
        lines.pop()
    hits = [i for i, line in enumerate(lines, 1) if needle in line]
    require(len(hits) == 1, 'Expected one matching line. Disambiguate with start and end.')
    before, after = node.get('before', 0), node.get('after', 0)
    require(all(type(n) is int and 0 <= n < 60 for n in [before, after]), 'Invalid context size.')
    return dict(node, start=max(hits[0] - before, 1), end=min(hits[0] + after, len(lines)))


def inspect(spec, selection, github, cache, show):
    summary, rule, selected, links = selection
    service = spec['service']
    repo, rev, url = summary['repo'], summary['revision'], summary['url']
    bodies, excerpts, seen = {}, {}, set()

    def read(path):
        require(path in summary['paths'], 'Path outside selected slice.')
        if path not in bodies:
            bodies[path] = pinned_blob(repo, rev, path, github, cache)
        return bodies[path]

    def verify(node):
        path = path_name(field(node, 'path'))
        return anchor_range(anchored(node, read(path)), read, repo, rev, seen, show)

    identity, text = verify(dict(service['identity'], match=url, role='identity'))
    # A URL literal in project source establishes an association only, never a live deployment SHA.
    require(
        re.search(r'(?<![\w./-])' + re.escape(url) + r"""(?=$|[\s"'<>)\]])""", text),
        'The exact service URL must occur in the identity range.',
    )
    decision = {k: field(rule, k) for k in ('observed', 'take', 'leave', 'revisit', 'probe')}
    decision.update(repo=repo, revision=rev, anchors=[])
    notice = None
    if service.get('license') is not None:
        notice = read(field(service, 'license'))
        decision.update(license=service['license'], licenseSha256=sha256(notice.encode()).hexdigest())
        if show:
            print(display(notice[:2400]))
    for key, node in selected.items():
        proof, excerpts[key] = verify(node)
        decision['anchors'].append(dict(proof, id=key))
    connections = []
    for link in links:
        via = field(link, 'via')
        require(
            re.fullmatch(r'[\w@.:/-]{3,120}', via) and re.search(r'\w', via),
            'Expected a concrete shared identifier.',
        )
        token = re.compile(r'(?<![\w-])' + re.escape(via) + r'(?![\w-])')
        require(
            all(token.search(excerpts[k]) for k in (link['from'], link['to'])),
            f'Cannot corroborate {link["from"]} → {link["to"]} in both ranges.',
        )
        connections.append([link['from'], link['to']])
    decision['product'] = dict(
        name=field(service, 'name'),
        url=url,
        identity=identity,
        focus=summary['focus'],
        entry=rule['entry'],
        connections=connections,
        omitted=summary['omitted'],
        unknown=field(rule, 'unknown'),
        files=len(bodies),
        bytes=sum(len(b.encode()) for b in bodies.values()),
        tests='located' if any(n['role'] == 'test' for n in selected.values()) else 'not-located',
        scope='source-only',
    )
    # Keep separately recorded browser observations explicitly distinct from static checks.
    if 'observation' in rule:
        decision['product']['observation'] = observation(rule['observation'])
    report = dict(
        schema=1, question=field(rule, 'question'), local=field(rule, 'local'), sources=[decision]
    )
    return report, notice, excerpts


def extract(key, dest, reviewed_hash, decision, notice, excerpts):
    """Write exactly one non-executable excerpt with its upstream notice, never a working-tree patch."""
    anchor = next((n for n in decision['anchors'] if n['id'] == key), None)
    require(anchor and anchor['role'] == 'implementation', 'Select one in-scope implementation node.')
    require(
        notice and decision.get('licenseSha256') == reviewed_hash, 'Review the pinned license hash first.'
    )
    # Conservative support for the standard MIT form only. A human must check per-file rights too.
    template = (HERE.parents[1] / 'jing-stack/upstream/rea/LICENSE').read_text(encoding='utf-8')
    body = ' '.join(template[template.index('Permission is hereby') :].split())
    header, separator, rest = notice.partition('Permission is hereby')
    require(
        separator
        and re.fullmatch(r'\s*MIT License\s+Copyright \(c\) [^\r\n]{3,250}\s*', header)
        and ' '.join((separator + rest).split()) == body,
        'Automatic excerpts support the standard MIT notice only. Keep the source references.',
    )
    require(
        dest.parent.is_dir() and not dest.parent.is_symlink(), 'Use a trusted private parent directory.'
    )
    dest.mkdir(mode=0o700, exist_ok=False)
    origin = dict(
        repo=decision['repo'],
        revision=decision['revision'],
        anchor=anchor,
        license=decision['license'],
        licenseSha256=reviewed_hash,
    )
    save_json(dest / 'origin.json', origin)
    (dest / 'LICENSE').write_bytes(notice.encode())
    (dest / 'excerpt.txt').write_bytes(excerpts[key].encode())


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('map', type=Path)
    parser.add_argument('--focus', required=True, help='one named feature in the service map')
    parser.add_argument(
        '--plan', action='store_true', help='list the exact read set without reading any source'
    )
    parser.add_argument('--github', action='store_true', help='allow pinned public GitHub reads')
    parser.add_argument('--cache', type=Path, help='trusted private cache for pinned public files')
    evidence = parser.add_mutually_exclusive_group()
    evidence.add_argument('--ui-only', action='store_true', help='report one public UI note without source or network access')
    evidence.add_argument('--traffic', type=Path, help='compare selected entries from a sanitized local HAR')
    evidence.add_argument('--observe-local', nargs=3, metavar=('URL', 'BUTTON', 'RESULT'),
                          help='click one button in an authorized loopback fixture and check a hidden result by test ID')
    parser.add_argument('--show', action='store_true', help='show selected lines in the terminal')
    parser.add_argument('--out', type=Path, help='write a new code-free study for review-report.mjs')
    parser.add_argument('--extract', metavar='NODE', help='one reviewed implementation excerpt as .txt')
    parser.add_argument('--into', type=Path, help='new private excerpt folder')
    parser.add_argument('--mit-sha256', help='digest of the reviewed, applicable MIT license')
    args = parser.parse_args()
    copying = [args.extract, args.into, args.mit_sha256]
    if any(copying) and not all(copying):
        parser.error('Use --extract with --into and --mit-sha256 together.')
    if args.plan and (args.github or args.show or any(copying)):
        parser.error('Plan mode never reads or extracts source.')
    if (args.traffic or args.observe_local) and (args.plan or args.github or args.show or args.extract):
        parser.error('Observations require local or cached sources, without --plan, --show or --extract.')
    if args.ui_only and (args.plan or args.github or args.cache or args.show or args.extract):
        parser.error('A UI-only report uses the supplied observation without source options.')
    if args.out and (args.out.exists() or args.out.is_symlink()):
        parser.error('Choose a new report file.')
    spec = load(args.map)
    if args.ui_only:
        save_json(args.out, ui_study(spec, args.focus))
        return
    selection = plan(spec, args.focus)
    if args.plan:
        save_json(args.out, selection[0])
        return
    report, notice, excerpts = inspect(spec, selection, args.github, args.cache, args.show)
    if args.traffic or args.observe_local:
        report['sources'][0]['product']['traffic'] = traffic_summary(args, selection, excerpts)
    if args.extract:
        extract(args.extract, args.into, args.mit_sha256, report['sources'][0], notice, excerpts)
    save_json(args.out, report)


if __name__ == '__main__':
    try:
        main()
    except (
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        OSError,
        subprocess.SubprocessError,
        RecursionError,
    ) as exc:
        sys.exit('No corroborated product path. ' + display(str(exc)))
