"""Offline workshop. Only a disposable Git worktree and local test doubles are used."""

import argparse
from base64 import b64encode
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / 'skills/jing-stack'
QA = KIT / 'evidence/review-report.mjs'
PREVIEW = KIT / 'evidence/preview.mjs'
DATA = ROOT / 'docs/examples'
PRODUCT = ROOT / 'skills/jing-search/examples'
PROVIDER = r"""
import json
from pathlib import Path
import sys
if Path(sys.argv[0]).name == 'ocr':
    if sys.argv[1:] == ['--version']:
        print('open-code-review v1.13.12 (f921d6a0) local-fixture')
    else:
        print(json.dumps(dict(schema_version='1', groups=[dict(files=sys.argv[6:],rule='Test the boundary.')])))
elif sys.argv[1:] == ['auth','status','--json']:
    print(json.dumps(dict(loggedIn=True,authMethod='claude.ai',apiProvider='firstParty',subscriptionType='pro')))
else:
    p = json.loads(Path('review-input.json').read_bytes())
    issues = [] if 'previous != current' in ''.join(p['patch']) else [
        dict(path='policy.py', line=2, severity='high', category='bug', detail='Unchanged input can run twice.')]
    print(json.dumps(dict(type='result', subtype='success', terminal_reason='completed', is_error=False,
        stop_reason='end_turn', structured_output=dict(status='complete', incomplete_reason='none',
        fingerprint=p['fingerprint'], reviewed=p['files'], findings=issues))))
"""
ORIGINAL = 'def can_retry(previous, current, attempts, limit):\n    return attempts < limit\n'
FIXED = ORIGINAL.replace('return attempts', 'return previous != current and attempts')


def save(path, data):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(data, stream, indent=2, ensure_ascii=False)
        stream.write('\n')


def card_report(feature):
    """Render the measured example only for the exact page that was captured."""
    report = json.loads((DATA / 'card-qa.json').read_bytes())
    if sha256(feature.read_bytes()).hexdigest() != report['candidate']:
        sys.exit('Card demo changed. Recheck the page and refresh its QA evidence.')
    images = {f'card-{width}-{state}.png' for width in (1440, 390) for state in ('before', 'after')}
    for item in report['evidence']:
        item.update(base=report['base'], candidate=report['candidate'])
        for media in item.get('media', []):
            name = media.pop('file')
            if name not in images:
                sys.exit('Unexpected workshop image.')
            images.remove(name)
            path = ROOT / 'docs/assets' / name
            if path.is_symlink() or not path.is_file():
                sys.exit('Missing or linked workshop image: ' + name)
            data = path.read_bytes()
            if sha256(data).hexdigest() != media.pop('sha256'):
                sys.exit('Review the changed workshop image: ' + name)
            media['src'] = 'data:image/png;base64,' + b64encode(data).decode('ascii')
    if images:
        sys.exit('Incomplete workshop image pairs.')
    return report


def run(tmp, out):
    tools = tmp / 'tools'
    tools.mkdir()
    # Never resolve a machine's real model or OCR client, even if a fixture is missing.
    for exe in ('ocr', 'claude'):
        target = tools / exe
        target.write_text(f'#!{sys.executable}\n' + PROVIDER, encoding='utf-8')
        target.chmod(0o700)
    git, node = shutil.which('git'), shutil.which('node')
    if not git or not node:
        sys.exit('Install Git and Node 24.11+ first.')
    (tools / 'git').symlink_to(Path(git).resolve())
    env = dict(
        HOME=str(tmp),
        PATH=str(tools),
        TMPDIR=str(tmp),
        LANG='en_US.UTF-8',
        GIT_AUTHOR_NAME='Example',
        GIT_COMMITTER_NAME='Example',
        GIT_AUTHOR_EMAIL='example@example.test',
        GIT_COMMITTER_EMAIL='example@example.test',
    )
    primary, task = tmp / 'main', tmp / 'task'

    def call(*argv, cwd=task, expected=0):
        settings = dict(
            env,
            GIT_CONFIG_NOSYSTEM='1',
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_AUTHOR_DATE='2026-01-01T00:00:00Z',
            GIT_COMMITTER_DATE='2026-01-01T00:00:00Z',
        )
        result = subprocess.run(
            argv, cwd=cwd, env=settings if argv[0] == git else env, capture_output=True, text=True, timeout=25
        )
        if result.returncode != expected or (expected == 2 and 'NEEDS_FIXES' not in result.stderr):
            sys.exit(f'Workshop stopped at {argv[0]}: {result.stderr}')
        return result.stdout

    def gate(*args, **kwargs):
        return call(sys.executable, '-B', KIT / 'gate/ocr_gate.py', *args, **kwargs)

    call(git, 'init', '-q', '-b', 'main', primary, cwd=tmp)
    call(git, 'config', 'core.hooksPath', '/dev/null', cwd=primary)
    call(git, 'commit', '--allow-empty', '-qm', 'workshop', cwd=primary)
    call(git, 'worktree', 'add', '-qb', 'fix/retry', task, cwd=primary)
    policy = task / 'policy.py'
    policy.write_text(ORIGINAL, encoding='utf-8')
    probes = [
        ('새 후보', "can_retry('A', 'B', 1, 3)", True),
        ('횟수 제한', "can_retry('A', 'B', 3, 3)", False),
        ('그대로 재전송', "can_retry('A', 'A', 1, 3)", False),
    ]

    def probe(expression):
        return call(
            sys.executable, '-B', '-c', 'from policy import can_retry\nprint(' + expression + ')'
        ).strip()

    study = json.loads((DATA / 'source-study.verified.json').read_text(encoding='utf-8'))
    retry = next(item for item in study['sources'] if item['repo'] == 'sindresorhus/p-retry')

    def report(round_no):
        call(git, 'add', '--', 'policy.py')
        state = json.loads(gate('preflight', '--json', '--rounds', '3'))
        common = dict(base=state['base'], candidate=state['candidate'])
        checks, proofs = [], []
        for i, (title, expr, expected) in enumerate(probes[: round_no + 1], 1):
            actual = probe(expr)
            if actual != str(expected):
                sys.exit('Unexpected example result.')
            checks.append(
                dict(
                    id=f'C{i}',
                    requirement='R1',
                    title=title,
                    environment='임시 Git 저장소',
                    method='Python',
                    expected=str(expected),
                    observed=actual,
                    status='pass',
                    evidence=[f'E{i}'],
                )
            )
            proofs.append(dict(id=f'E{i}', title=title, note=f'{expr} → {actual}', media=[], **common))
            if i == 2:
                proofs[-1]['source'] = retry['repo'] + '@' + retry['revision']
        label = '최초 검수' if round_no == 1 else '수정 후 검수'
        spec = dict(
            title='같은 변경을 다시 검토해도 될까요?',
            label='오프라인 예제 · ' + label,
            summary='수정된 변경만 한도 안에서 다시 검토합니다.'
            if round_no == 2
            else '검토 요청에 횟수 제한을 적용했습니다.',
            decision=f'{len(checks)}개 조건 확인',
            risk='리뷰 응답은 모의 처리했습니다. 실제 외부 전송은 없습니다.',
            requirements=[dict(id='R1', title='허용 횟수 안에서 재검토 여부를 결정한다.')],
            cases=checks,
            evidence=proofs,
            flow=['변경 확인', '기회 확인', '검토 여부 결정'],
            scope=state,
            **common,
        )
        source, html = out / f'qa-{round_no}.json', out / f'qa-{round_no}.html'
        save(source, spec)
        call(node, QA, source, html, '--study', DATA / 'source-study.verified.json')
        return html

    call(node, QA, 'study', DATA / 'source-study.verified.json', out / 'study.html')
    for feature in ('origin', 'reveal', 'pool', 'draw'):
        logic = ['--logic', PRODUCT / 'flip.verified.json'] if feature == 'reveal' else []
        call(node, QA, 'study', PRODUCT / (feature + '.verified.json'), out / (feature + '.html'), *logic)
    shutil.copyfile(ROOT / 'tools/ui/feature.template', out / 'feature.html')
    save(tmp / 'card-qa.json', card_report(out / 'feature.html'))
    call(
        node,
        QA,
        tmp / 'card-qa.json',
        out / 'card-qa.html',
        '--study',
        PRODUCT / 'reveal.verified.json',
        '--logic',
        PRODUCT / 'flip.verified.json',
    )
    first = report(1)
    scope = json.loads(gate('prepare', '--report', first, '--rounds', '3'))['scope']
    gate('review', '--approved-scope', scope, '--report', first, expected=2)
    if probe(probes[2][1]) != 'True':
        sys.exit('Could not reproduce the review finding.')
    policy.write_text(FIXED, encoding='utf-8')
    final = report(2)
    gate('retry', '--scope', scope, '--report', final)
    verified = json.loads(gate('verify', '--json'))
    if not verified.get('verified'):
        sys.exit('No local test receipt.')
    meta = dict(
        repo='example/review-kit',
        author='developer',
        title='직전 변경의 중복 검토 방지',
        base='main',
        head=verified['branch'],
        baseSha=verified['base'],
        candidate=verified['candidate'],
        commit='fix: skip consecutive duplicate reviews',
        draft=True,
        example=True,
        review={
            **verified['review'],
            'changes': '직전과 같은 코드도 검토할 수 있던 문제를 재현했습니다. 중복 검사와 회귀 테스트를 추가했습니다.',
        },
    )
    save(out / 'pr.json', meta)
    shutil.copyfile(DATA / 'body.md', out / 'body.md')
    call(node, PREVIEW, 'pr', out / 'pr.json', out / 'body.md', out / 'pr.html')
    shutil.copyfile(DATA / 'blog.md', out / 'blog.md')
    call(node, PREVIEW, 'blog', out / 'blog.md', out / 'blog.html')
    shutil.copyfile(ROOT / 'tools/ui/workshop.template', out / 'index.html')
    print('Offline fixture: 1 scoped decision, 2 simulated reviews, 1 draft. No publication.')
    print(out)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, help='new directory')
    params = parser.parse_args()
    if os.name != 'posix':
        sys.exit('Use macOS or Linux for the Git review workshop.')
    with TemporaryDirectory(prefix='jing-workshop-') as directory:
        params.output.mkdir(mode=0o700, exist_ok=False)
        run(Path(directory).resolve(), params.output.resolve())
