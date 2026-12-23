"""Locate a direct Vue or JSX event → named function in a pinned public or local source.

This is a bounded lexical candidate finder. Review the actual call site before using its
nodes in a service map. It does not interpret templates or run the application.
"""

import argparse
from pathlib import Path, PurePosixPath
import posixpath
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from discover import SLUG, save_json  # noqa: E402
from trace import display, path_name, pinned_blob, require  # noqa: E402

JS = ('.js', '.ts', '.tsx', '.jsx', '.mjs')
NAME = r'[A-Za-z_][A-Za-z_0-9]*'
BINDING = re.compile(
    r"""(?:^|\s)(?:(?P<vue>(?:@|v-on:)[\w:-]+)\s*=\s*(?P<q>["'])(?P<name>"""
    + NAME
    + r""")(?P=q)|(?P<jsx>on[A-Z]\w*)\s*=\s*\{\s*(?P<handler>"""
    + NAME
    + r""")\s*\})"""
)
IMPORT = re.compile(r"""^\s*import\s*\{([^{}]+)\}\s*from\s*["'](\.{1,2}/[\w./-]+)["']\s*;?\s*$""")


def functions(lines, symbol, imported=False):
    pattern = re.compile(
        r'^([ \t]*)'
        + (r'export\s+' if imported else r'(?:export\s+)?')
        + r'(?:(?:async\s+)?function\s+'
        + re.escape(symbol)
        + r'\s*\([^)]*\)(?:\s*:\s*[\w<>[\]]+)?'
        + r'|const\s+'
        + re.escape(symbol)
        + r'\s*=\s*(?:async\s*)?\([^)]*\)\s*=>)\s*\{\s*$'
    )
    for i, line in enumerate(lines):
        hit = pattern.match(line)
        if hit:
            yield i, hit.group(1)


def follow(repo, rev, entry, event, at, extension, github, cache, show):
    require(
        (repo == 'local' or SLUG.fullmatch(repo)) and re.fullmatch(r'[a-f0-9]{40}(?:[a-f0-9]{24})?', rev),
        'Use local or a GitHub slug, and the full commit SHA.',
    )
    require(path_name(entry).endswith((*JS, '.vue')), 'Use a JS, TS or Vue entry file.')
    lines = pinned_blob(repo, rev, entry, github, cache).split('\n')
    hits = []
    for i, line in enumerate(lines, 1):
        if line.lstrip().startswith(('//', '/*', '*', '<!--')):
            continue
        for binding in BINDING.finditer(line):
            key = binding['vue'] or binding['jsx']
            if (event is None or event == key) and (at is None or at == i):
                hits.append(dict(line=i, event=key, symbol=binding['name'] or binding['handler']))
    result = dict(schema=1, repo=repo, revision=rev, entryFile=entry, status='candidate')
    if event is None:
        return dict(result, bindings=hits[:40], omitted=max(len(hits) - 40, 0))
    require(len(hits) == 1, 'Expected one simple event. List bindings first, then choose --line.')
    hit = hits[0]
    symbol = hit['symbol']
    location = entry
    definitions = list(functions(lines, symbol))
    imports = []
    for source_line in lines:
        match = IMPORT.match(source_line)
        if match and symbol in [name.strip() for name in match[1].split(',')]:
            imports.append(match[2])
    require(
        len(imports) + len(definitions) == 1,
        'Expected one local function or a direct relative named import.',
    )
    target = lines
    if imports:
        location = posixpath.normpath(posixpath.join(posixpath.dirname(entry), imports[0]))
        if not PurePosixPath(location).suffix:
            require(extension, 'Specify the reviewed module extension with --ext.')
            location += extension
        require(path_name(location).endswith(JS) and location != entry, 'Unsupported import path.')
        target = pinned_blob(repo, rev, location, github, cache).split('\n')
        definitions = list(functions(target, symbol, imported=True))
    require(len(definitions) == 1, 'Expected one explicit named function.')
    start, indent = definitions[0]
    end = next(
        (
            i
            for i in range(start + 1, min(start + 60, len(target)))
            if target[i].rstrip() in (indent + '}', indent + '};')
        ),
        None,
    )
    require(end is not None, 'Cannot bound this function in 60 lines. Inspect it manually.')
    n = hit['line']
    nodes = dict(
        trigger=dict(role='caller', path=entry, start=n, end=n, match=symbol),
        handler=dict(role='implementation', path=location, start=start + 1, end=end + 1, match=symbol),
    )
    if show:
        require(
            len(lines[n - 1]) + sum(map(len, target[start : end + 1])) <= 12000, 'Choose smaller ranges.'
        )
        print(display(f'{entry}:{n}  {lines[n - 1]}'))
        print(display(f'{location}:{start + 1}-{end + 1}\n' + '\n'.join(target[start : end + 1])))
    return dict(
        result, binding=hit, nodes=nodes, links=[{'from': 'trigger', 'to': 'handler', 'via': symbol}]
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('repo')
    parser.add_argument('revision')
    parser.add_argument('entry')
    parser.add_argument('--event', help='e.g. @enter or onClick. Omit to list possible event bindings.')
    parser.add_argument('--line', type=int)
    parser.add_argument('--ext', choices=JS, help='extension for an extensionless relative import')
    parser.add_argument(
        '--github', action='store_true', help='read the entry and at most one imported public file'
    )
    parser.add_argument('--cache', type=Path)
    parser.add_argument('--show', action='store_true')
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    data = follow(
        args.repo,
        args.revision,
        args.entry,
        args.event,
        args.line,
        args.ext,
        args.github,
        args.cache,
        args.show,
    )
    save_json(args.out, data)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError) as exc:
        sys.exit('No direct event path. ' + display(str(exc)))
