"""Compare Korean prose from explicitly supplied local articles. No source text is saved."""

import argparse
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
from statistics import median
import sys


class Article(HTMLParser):
    """Collect the article, including referenced streamed fragments, without running page scripts."""

    VOID = set('area base br col embed hr img input link meta param source track wbr'.split())
    SKIP = set('nav aside footer script style noscript svg button form iframe textarea'.split())

    def __init__(self):
        super().__init__()
        self.stack = []
        self.parts = {}
        self.roots = []

    def handle_starttag(self, tag, attrs):
        if tag in self.VOID:
            return
        attrs = dict(attrs)
        ident = attrs.get('id') or ''
        parent = self.stack[-1] if self.stack else (None, None, None, False)
        _, group, text, muted = parent
        if not muted and tag == 'template' and group is not None and ident.startswith('P:'):
            group.append(('slot', ident[2:]))
        muted = (
            muted or tag in self.SKIP or tag == 'template' or attrs.get('data-presentation-skip') == 'true'
        )
        if not muted and ident.startswith('S:') and 'hidden' in attrs:
            group = self.parts[ident[2:]] = []
            text = None
        elif not muted and (tag in ('main', 'article') or 'data-article-content' in attrs):
            rank = 3 if 'data-article-content' in attrs else (2 if tag == 'article' else 1)
            group = []
            self.roots.append((rank, group))
            text = None
        elif 'hidden' in attrs or attrs.get('aria-hidden') == 'true':
            muted = True
        if muted:
            group = text = None
        elif group is not None and tag in ('h2', 'h3', 'h4', 'p', 'li', 'blockquote', 'pre'):
            text = []
            group.append((tag, text))
        self.stack.append((tag, group, text, muted))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                return

    def handle_data(self, value):
        if self.stack and self.stack[-1][2] is not None:
            self.stack[-1][2].append(value)

    def blocks(self):
        rank = max((n for n, _ in self.roots), default=0)
        roots = [items for n, items in self.roots if n == rank]
        if len(roots) != 1:
            raise ValueError('Choose the article body only. Supply a Markdown or text file if needed.')
        seen = set()

        def expand(items):
            for tag, content in items:
                if tag == 'slot':
                    if content in seen or content not in self.parts:
                        raise ValueError('Incomplete article. Save the rendered body or use Markdown.')
                    seen.add(content)
                    yield from expand(self.parts[content])
                else:
                    yield (tag, ' '.join(''.join(content).split()))

        return list(expand(roots[0]))


def inline_text(line):
    # Measure the words a reader sees. A full commit URL can be longer than its paragraph.
    line = re.sub(r'!?\[([^\[\]\n]*)\]\([^\n)]*\)', r'\1', line)
    line = re.sub(r'<https?://[^>]+>', '', line)
    line = re.sub(r'(\*\*|__|~~)(.+?)\1', r'\2', line)
    return line.replace(chr(96), '')


def markdown(source):
    source = re.sub(r'\A---\s*\n.*?\n---\s*\n', '', source, count=1, flags=re.S)
    blocks = []
    fence = None
    for line in source.splitlines():
        line = line.strip()
        if fence:
            if line.startswith(fence) and not line.strip(fence[0]):
                fence = None
        elif delimiter := re.match(r'^(~{3,}|\x60{3,})', line):
            fence = delimiter.group(0)
            blocks.append(('pre', ''))
        elif line.startswith(('# ', '## ', '### ', '#### ')):
            blocks.append(('h' + str(len(line.split(' ', 1)[0])), inline_text(line.lstrip('# '))))
        elif line.startswith('|') and line.endswith('|'):
            blocks.append(('blank', ''))
        elif bullet := re.match(r'^(>|\*|-|\+|\d+[.)])\s+', line):
            blocks.append(('blockquote' if line[0] == '>' else 'li', inline_text(line[bullet.end() :])))
        elif not line:
            blocks.append(('blank', ''))
        elif blocks and blocks[-1][0] == 'p':
            blocks[-1] = ('p', blocks[-1][1] + ' ' + inline_text(line))
        else:
            blocks.append(('p', inline_text(line)))
    if fence:
        raise ValueError('Unclosed code block.')
    return blocks


def read(path):
    if path.stat().st_size > 5_000_000:
        raise ValueError('Use a file smaller than 5 MB.')
    source = path.read_text(encoding='utf-8-sig')
    if path.suffix.lower() in ('.html', '.htm'):
        article = Article()
        article.feed(source)
        article.close()
        return article.blocks()
    return markdown(source)


def measure(blocks):
    paragraphs = [s for k, s in blocks if k in ('p', 'li', 'blockquote') and s.strip()]
    prose = ' '.join(paragraphs)
    if len(prose) < 50 or len(paragraphs) < 2:
        raise ValueError('Not enough article text. Supply at least two paragraphs.')
    heads = [s for k, s in blocks if k in ('h2', 'h3', 'h4')]
    sentences = [s.strip(' ”"’)') for p in paragraphs for s in re.split(r'(?<=[.?!])\s+', p) if s.strip()]
    return {
        'paragraphs': len(paragraphs),
        'medianParagraphChars': round(median(map(len, paragraphs))),
        'sentences': len(sentences),
        'medianSentenceChars': round(median(map(len, sentences))),
        'formal': sum(bool(re.search(r'(니다|십시오)[.!?]$', s)) for s in sentences),
        'conversational': sum(bool(re.search(r'(요|죠)[.!?]$', s)) for s in sentences),
        'questions': sum('?' in s for s in sentences),
        'firstPerson': len(re.findall(r'(?<!\w)(?:제가|저는|제 |우리는|나는|내가)', prose)),
        'headings': len(heads),
        'numberedHeadings': sum(bool(re.match(r'^(?:질문\s*)?\d+[.)]', s)) for s in heads),
        'intentionHeadings': sum('질문 의도' in s for s in heads),
        'questionHeadings': sum('?' in s for s in heads),
        'tips': sum(bool(re.match(r'^(?:팁|tip)\s*\d*\s*[:.]', s, re.I)) for s in paragraphs),
        'codeBlocks': sum(k == 'pre' for k, _ in blocks),
        'quotes': sum(k == 'blockquote' for k, _ in blocks),
    }


def compare(samples, draft):
    for field, denom in [
        ('formal', 'sentences'),
        ('conversational', 'sentences'),
        ('questions', 'sentences'),
        ('codeBlocks', 'paragraphs'),
        ('medianParagraphChars', None),
        ('medianSentenceChars', None),
    ]:

        def value(row):
            return round(row[field] / max(1, row[denom]), 3) if denom else row[field]

        values = [value(row) for row in samples]
        yield field, {'reference': [min(values), max(values)], 'draft': value(draft)}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    actions = cli.add_subparsers(dest='action', required=True)
    profile = actions.add_parser('profile', help='extract statistics from local Markdown, text or HTML')
    profile.add_argument('articles', type=Path, nargs='+')
    profile.add_argument('--out', type=Path)
    check = actions.add_parser('compare', help='compare a local draft with a saved profile')
    check.add_argument('profile', type=Path)
    check.add_argument('draft', type=Path)
    args = cli.parse_args()
    if args.action == 'profile':
        docs = [read(path) for path in args.articles]
        if len(set(tuple(d) for d in docs)) != len(docs):
            raise ValueError('Duplicate article. Count each sample once.')
        result = {'schema': 1, 'samples': [measure(d) for d in docs]}
        if args.out:
            with open(
                args.out, 'x', encoding='utf-8', opener=lambda path, flags: os.open(path, flags, 0o600)
            ) as f:
                json.dump(result, f, indent=2)
                f.write('\n')
            return
    else:
        profile = json.loads(args.profile.read_text(encoding='utf-8'))
        if profile['schema'] != 1 or not profile['samples']:
            raise ValueError('Unsupported profile.')
        draft = measure(read(args.draft))
        result = {'draft': draft, 'comparison': dict(compare(profile['samples'], draft))}
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    try:
        main()
    except (KeyError, TypeError, ValueError, OSError, RecursionError) as error:
        sys.exit('Voice analysis stopped: ' + str(error))
