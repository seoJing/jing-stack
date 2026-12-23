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
from discover import SLUG, homepage, save_json  # noqa: E402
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
    require(homepage(url), 'Supply the canonical public service URL, without credentials or query.')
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
        note = rule['observation']
        steps = note['steps']
        require(isinstance(steps, list) and 1 <= len(steps) <= 12, 'Expected 1–12 observed steps.')
        decision['product']['observation'] = dict(
            method=field(note, 'method'),
            steps=[dict(action=field(s, 'action'), result=field(s, 'result')) for s in steps],
            limit=field(note, 'limit'),
        )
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
    if args.out and (args.out.exists() or args.out.is_symlink()):
        parser.error('Choose a new report file.')
    spec = load(args.map)
    selection = plan(spec, args.focus)
    if args.plan:
        save_json(args.out, selection[0])
        return
    report, notice, excerpts = inspect(spec, selection, args.github, args.cache, args.show)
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
