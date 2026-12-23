"""Find public service leads from generic feature phrases. No target-site requests."""

import argparse
import ipaddress
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import urlencode, urlsplit
from urllib.request import build_opener, HTTPRedirectHandler

MAX_CATALOG = 2 * 1024 * 1024
SLUG = re.compile(r'[\w-]+/[\w-][\w.-]*', re.ASCII)
DOC_HOSTS = ('github.com', 'githubusercontent.com', 'gitlab.com', 'npmjs.com', 'pypi.org', 'readthedocs.io')
LIBRARY = re.compile(
    r'\b(?:library|plugin|sdk|component|boilerplate|template|tutorial|wrapper|cli)\b', re.I
)


def public_url(value):
    """A conservative display filter. It never resolves a name or opens the URL."""
    if (
        not isinstance(value, str)
        or len(value) > 512
        or not re.fullmatch(r'https://[a-zA-Z0-9_./~-]+', value)
    ):
        return None
    host = urlsplit(value).hostname
    if not host or not re.fullmatch(r'(?:[a-z0-9][a-z0-9-]{0,62}\.)+[a-z]{2,63}', host):
        return None
    if host.endswith(('.local', '.internal', '.localhost', '.test', '.invalid', '.example', '.arpa')):
        return None
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return value
    return None


def homepage(value):
    url = public_url(value)
    if url:
        host = urlsplit(url).hostname
        if not any(host == domain or host.endswith('.' + domain) for domain in DOC_HOSTS):
            return url
    return None


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError('Search redirect refused.')


def search(query):
    params = urlencode({'q': query + ' archived:false is:public', 'per_page': 30})
    url = 'https://api.github.com/search/repositories?' + params
    with build_opener(NoRedirect()).open(url, timeout=15) as response:
        data = response.read(MAX_CATALOG + 1)
    if len(data) > MAX_CATALOG:
        raise ValueError('Search result too large.')
    return json.loads(data)


def rank(queries, catalogs, limit):
    # Homepage and feature overlap help prioritize inspection. Neither verifies a deployment.
    rows = {}
    terms = [set(re.findall(r'\w+', q.lower())) for q in queries]
    for catalog in catalogs:
        items = catalog.get('items')
        if not isinstance(items, list) or len(items) > 1000:
            raise ValueError('Expected a repository search result with items.')
        for item in items:
            repo = item.get('full_name')
            if (
                not isinstance(repo, str)
                or not SLUG.fullmatch(repo)
                or len(repo) > 160
                or item.get('private')
                or item.get('archived')
                or item.get('disabled')
                or item.get('visibility', 'public') != 'public'
            ):
                continue
            url = homepage(item.get('homepage'))
            description = ' '.join(str(item.get('description') or '').split())[:240]
            description = ''.join(c for c in description if c.isprintable())
            haystack = (repo.split('/')[1] + ' ' + description).replace('_', ' ').lower()
            match = max(sum(term in haystack for term in group) / len(group) for group in terms)
            if not match:
                continue
            supporting = bool(LIBRARY.search(haystack))
            score = round(match * 6, 3) + (4 if url else 0) - (3 if supporting else 0)
            license_id = (item.get('license') or {}).get('spdx_id')
            if not isinstance(license_id, str) or not re.fullmatch(r'[\w.+-]{1,50}', license_id):
                license_id = None
            if license_id not in (None, 'NOASSERTION', 'OTHER'):
                score += 1
            row = dict(
                repo=repo,
                url=url,
                description=description,
                source='https://github.com/' + repo,
                licenseHint=license_id,
                kind='supporting-code' if supporting else 'site-lead' if url else 'source-lead',
                score=score,
            )
            key = repo.casefold()
            if key not in rows or score > rows[key]['score']:
                rows[key] = row
    return sorted(rows.values(), key=lambda r: (-r['score'], r['repo'].casefold()))[:limit]


def save_json(target, data):
    report = json.dumps(data, ensure_ascii=False, indent=2) + '\n'
    if target:
        with open(
            target, 'x', encoding='utf-8', opener=lambda p, flags: os.open(p, flags, 0o600)
        ) as stream:
            stream.write(report)
    else:
        print(report, end='')


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument(
        'terms', nargs='+', help='1–3 short public search phrases without names or private identifiers'
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        '--github',
        action='store_true',
        help='send phrases only to unauthenticated GitHub repository search',
    )
    group.add_argument('--catalog', type=Path, help='offline GitHub search result JSON')
    parser.add_argument('--limit', type=int, default=5)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    if not 1 <= args.limit <= 12:
        parser.error('Use a limit of 1–12 candidates.')
    if len(args.terms) > 3 or any(
        not re.fullmatch(r'[\w +.-]{2,80}', q)
        or not re.search(r'\w', q)
        or re.search(r'\b(?:gh[pousr]_|github_pat_|sk-)', q, re.I)
        for q in args.terms
    ):
        parser.error('Use 1–3 short, generic feature phrases. Never send URLs, tokens or project details.')
    if args.catalog:
        if args.catalog.stat().st_size > MAX_CATALOG:
            parser.error('Catalog exceeds 2 MiB.')
        catalogs = [json.loads(args.catalog.read_bytes())]
    else:
        catalogs = []
        for q in dict.fromkeys(args.terms):
            try:
                catalogs.append(search(q))
            except (OSError, ValueError) as exc:
                print(f'One public search failed ({type(exc).__name__}).', file=sys.stderr)
                catalogs.append(dict(items=[], incomplete_results=True, failed=True))
        if all(c.get('failed') for c in catalogs):
            raise ValueError('No public search completed.')
    items = rank(args.terms, catalogs, args.limit)
    save_json(
        args.out,
        dict(
            schema=1,
            verified=False,
            candidates=items,
            incomplete=any(bool(c.get('incomplete_results')) for c in catalogs),
            next='Check the site, official source link and feature entry point. No live deployment or license verified.',
        ),
    )


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, AttributeError, TypeError, RecursionError) as exc:
        sys.exit(f'Candidate discovery unavailable. Use public web search or an offline catalog. {exc}')
