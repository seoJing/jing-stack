"""Local install, comparison and reversible upgrades. No network, model calls or global configuration."""

import argparse
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp
import json
import os
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'skills'
SKILLS = (
    'jing-ot',
    'jing-setup',
    'jing-stack',
    'jing-plan',
    'jing-search',
    'jing-build',
    'jing-simplify',
    'jing-verify',
    'jing-evidence',
    'jing-review',
    'jing-ship',
    'jing-learn',
    'jing-retro',
    'jing-blog',
    'jing-harness',
)
IGNORE = shutil.ignore_patterns('node_modules', '__pycache__', '.*', '*.pyc', '*.log', '*.zip')
EDITIONS = (
    {'jing-ot', 'jing-stack'},
    set(SKILLS) - {'jing-blog', 'jing-harness'},
    set(SKILLS) - {'jing-harness'},
    set(SKILLS),
)


def validate(folder, names):
    for name in names:
        skill = folder / name
        if skill.is_symlink() or (skill / 'agents').is_symlink():
            raise SystemExit(f'Refusing a linked skill: {name}')
        for file in ('SKILL.md', 'agents/openai.yaml'):
            if not (skill / file).is_file() or (skill / file).is_symlink():
                raise SystemExit(f'Missing skill file: {name}/{file}')
        text = (skill / 'SKILL.md').read_text(encoding='utf-8')
        if not re.match(r'^---\nname: ' + re.escape(name) + r'\n', text):
            raise SystemExit(f'Unexpected skill identity: {name}')


def release_files():
    names = (ROOT / 'tools/release-files.txt').read_text(encoding='utf-8').splitlines()
    if not names or names != sorted(set(names)):
        raise SystemExit('Expected a sorted, nonempty release list without duplicate entries.')
    for name in names:
        parts = name.split('/')
        if any(
            not re.fullmatch(r'[a-zA-Z0-9_][a-zA-Z0-9._-]*', value)
            or value in ('node_modules', '__pycache__', 'private')
            for value in parts
        ):
            raise SystemExit('Unexpected release path: ' + name)
        item = ROOT
        for part in parts:
            item = item / part
            if item.is_symlink():
                raise SystemExit('Unexpected linked release path: ' + name)
        if not item.is_file():
            raise SystemExit('Missing release file: ' + name)
        yield name


def skill_payload():
    paths = [Path(name).relative_to('skills') for name in release_files() if name.startswith('skills/')]
    names = {p.parts[0] for p in paths if p.name == 'SKILL.md'}
    if names != set(SKILLS) or any(p.parts[0] not in names for p in paths):
        raise SystemExit('Release list does not match the skill suite.')
    checks = ROOT / 'CONTENTS.sha256'
    if checks.is_symlink():
        raise SystemExit('Refusing a linked checksum list.')
    if checks.is_file():
        known = {}
        for entry in checks.read_text(encoding='utf-8').splitlines():
            value, _, name = entry.partition('  ')
            if name in known or not name or not re.fullmatch('[0-9a-f]{64}', value):
                raise SystemExit('Invalid bundle checksum list.')
            known[name] = value
        for name in ['tools/release-files.txt', 'install.py', *['skills/' + p.as_posix() for p in paths]]:
            if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != known.get(name):
                raise SystemExit('Release checksum mismatch: ' + name)
    return paths


def files(folder):
    for item in folder.iterdir():
        if IGNORE(str(folder), [item.name]):
            continue
        if item.is_symlink():
            raise SystemExit('Unexpected symlink in ' + str(folder))
        if item.is_dir():
            yield from files(item)
        elif item.is_file():
            yield item
        else:
            raise SystemExit('Expected regular files in ' + str(folder))


def compare(target, payload):
    stamp = target / 'jing-stack/version.txt'
    current = None
    if stamp.is_file() and not stamp.is_symlink() and stamp.stat().st_size <= 64:
        value = stamp.read_text(encoding='utf-8', errors='replace').strip()
        if re.fullmatch(r'\d+\.\d+\.\d+(?:-rc\.\d+)?', value):
            current = value
    report = {
        'version': (SOURCE / 'jing-stack/version.txt').read_text().strip(),
        'installed_version': current,
        'missing': [],
        'changed': [],
        'extra': [],
    }
    for name in SKILLS:
        if not (target / name).is_dir():
            report['missing'].append(name)
            continue
        src = {p for p in payload if p.parts[0] == name}
        installed = {p.relative_to(target) for p in files(target / name)}
        report['changed'].extend(
            str(p)
            for p in sorted(src)
            if p not in installed or (SOURCE / p).read_bytes() != (target / p).read_bytes()
        )
        report['extra'].extend(str(p) for p in sorted(installed - src))
    report['matches'] = not (report['missing'] or report['changed'] or report['extra'])
    return report


def swap(target, incoming, names, old, backups):
    backup = None
    if old:
        backups.mkdir(mode=0o700, parents=True, exist_ok=True)
        backup = Path(mkdtemp(prefix='suite-', dir=backups))
    moved, placed = [], []
    try:
        for name in old:
            (target / name).rename(backup / name)
            moved.append(name)
        for name in names:
            if os.path.lexists(target / name):
                raise SystemExit('Target changed during installation: ' + name)
            (incoming / name).rename(target / name)
            placed.append(name)
    except BaseException:
        for name in reversed(placed):
            (target / name).rename(incoming / name)
        for name in reversed(moved):
            (backup / name).rename(target / name)
        raise
    return {'installed': len(names), 'backup': str(backup) if backup else None}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument('--check', action='store_true', help='compare the installed files, read only')
    mode.add_argument(
        '--update', action='store_true', help='move a known installation to a backup and install this suite'
    )
    mode.add_argument(
        '--restore', metavar='suite-ID', help='restore one backup, keeping the current suite in a new backup'
    )
    args = cli.parse_args()
    home = Path(os.environ.get('CODEX_HOME') or Path.home() / '.codex')
    target = home / 'skills'
    backups = home / 'jing-stack/backups'
    if not home.is_absolute() or target.is_symlink() or home.is_symlink() or SOURCE == target.resolve():
        raise SystemExit('Use an absolute Codex home and separate, non-linked release and skills folders.')
    validate(SOURCE, SKILLS)
    payload = skill_payload()
    old = [name for name in SKILLS if os.path.lexists(target / name)]
    if any((target / name).is_symlink() for name in old):
        raise SystemExit('A target is a symlink. No skills replaced.')
    if args.check or args.update:
        report = compare(target, payload)
        if args.check:
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 0 if report['matches'] else 1
        if report['matches']:
            print(json.dumps({'installed': len(old), 'backup': None, 'unchanged': True}))
            return 0
    if args.update or args.restore is not None:
        if set(old) not in EDITIONS or backups.is_symlink() or backups.parent.is_symlink():
            raise SystemExit('Expected a known installation and a local backup directory. No changes made.')
        validate(target, old)
    elif old:
        raise SystemExit('Already present: ' + old[0] + '; no files replaced. Use --check first.')
    if args.restore is not None:
        if not re.fullmatch(r'suite-[A-Za-z0-9_-]+', args.restore):
            raise SystemExit('Choose a backup by directory name.')
        incoming = backups / args.restore
        if incoming.is_symlink() or not incoming.is_dir():
            raise SystemExit('Unknown backup.')
        names = sorted(p.name for p in incoming.iterdir())
        if set(names) not in EDITIONS:
            raise SystemExit('Incomplete or unsupported backup.')
        validate(incoming, names)
        result = swap(target, incoming, names, old, backups)
    else:
        target.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=target) as scratch:
            stage = Path(scratch)
            for path in payload:
                dest = stage / path
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(SOURCE / path, dest)
            validate(stage, SKILLS)
            result = swap(target, stage, SKILLS, old, backups)
    print(json.dumps({**result, 'next': '$jing-ot'}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, UnicodeError) as exc:
        sys.exit(f'Installation stopped: {exc}')
