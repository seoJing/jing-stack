"""Consult UI references only for questions not settled by the team's design."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
STACK = HERE.parents[1] / 'jing-stack'
sys.path.insert(0, str(HERE))
from trace import read_blob, require  # noqa: E402

# English queries for the upstream UX index. No design or ticket data goes to GitHub.
QUERIES = {
    'layout': ('content jumping',),
    'narrow': ('mobile table', 'filter chips reflow'),
    'empty': ('empty states', 'no results'),
    'control': ('compact control keyboard',),
    'menu': ('cancellable state transitions',),
}
SECTIONS = {'layout': ['table'], 'control': ['select', 'filter'], 'menu': ['popover']}


def menu_css(ref):
    path = 'transitions/menu-dropdown.md'
    doc = read_blob(ref['repo'], ref['rev'], path, True)
    require(sha256(doc.encode()).hexdigest() == ref['originalFiles'][path], 'Changed source.')
    lines = doc.splitlines(keepends=True)
    require(lines[6].strip() == '- Plan: Free', 'Unverified usage terms.')
    css = ''.join(lines[13:71])
    require(sha256(css.encode()).hexdigest() == ref['excerptSha256'], 'Changed CSS.')
    return css


def consult(gaps, fixed, browser=False, github=False):
    pending = sorted(set(gaps) - set(fixed))
    report = dict(fixed=sorted(set(gaps) & set(fixed)), references={})
    if not pending:
        return report

    pins = json.loads((STACK / 'upstreams.json').read_bytes())
    base = STACK / 'upstream'
    for name in ('uipro', 'openui'):
        for path, digest in pins[name]['files'].items():
            require(sha256((base / name / path).read_bytes()).hexdigest() == digest,
                    f'Check bundled {name} files and notices.')
    sys.path.insert(0, str(base / 'uipro'))
    from core import search

    report['revisions'] = {'uipro': pins['uipro']['rev']}
    for gap in pending:
        rows = [row for query in QUERIES[gap] for row in search(query, max_results=1)]
        item = {'ux': [{key: row[key] for key in ('No', 'Issue', 'Description', 'Do')} for row in rows]}
        if gap in SECTIONS:
            report['revisions']['openui'] = pins['openui']['rev']
            item['openui'] = ['openui/controls.html#' + key for key in SECTIONS[gap]]
        report['references'][gap] = item

    inputs = dict(control='control' in pending, menu='menu' in pending)
    if inputs['menu']:
        ref = pins['transitions']
        report['revisions']['transitions'] = ref['rev']
        report['transitions'] = 'not-read'
        if github and browser:
            try:
                inputs['css'] = menu_css(ref)
                report['transitions'] = 'verified-css'
            except (ValueError, OSError, IndexError):
                report['transitions'] = 'unverified'
    if browser and (inputs['control'] or inputs['menu']):
        try:
            report['observations'] = json.loads(subprocess.check_output(
                ['node', STACK / 'evidence/ui-reference.mjs'], input=json.dumps(inputs).encode(),
                stderr=subprocess.DEVNULL, timeout=25,
                env={k: v for k, v in os.environ.items() if k not in ('NODE_OPTIONS', 'NODE_PATH', 'DEBUG', 'PWDEBUG')},
            ))
        except (OSError, ValueError, subprocess.SubprocessError):
            report['observations'] = None
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--gap', nargs='+', choices=QUERIES, required=True)
    parser.add_argument('--fixed', nargs='+', choices=QUERIES, default=[])
    parser.add_argument('--browser', action='store_true', help='exercise pinned control examples in offline Chrome')
    parser.add_argument('--github', action='store_true', help='allow one public Free menu CSS source for --browser')
    args = parser.parse_args()
    if args.github and not args.browser:
        parser.error('--github requires --browser')
    try:
        print(json.dumps(consult(args.gap, args.fixed, args.browser, args.github), indent=2))
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))
