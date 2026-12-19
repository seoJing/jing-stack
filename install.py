"""Offline installation from a reviewed checkout or release ZIP. Python 3.9+."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import shutil


SOURCE = Path(__file__).resolve().parent / 'skills'
SKILLS = ('jing-ot', 'jing-stack')


def install():
    home = Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex')
    target = home / 'skills'
    if not home.is_absolute() or target.is_symlink():
        raise SystemExit('Check the local Codex skills folder before installing.')
    for name in SKILLS:
        if not (SOURCE/name/'SKILL.md').is_file():
            raise SystemExit('Missing skill: '+name)
        if os.path.lexists(target/name):
            raise SystemExit('Already present: '+name+'; no files replaced.')
    target.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target) as scratch:
        for name in SKILLS:
            dest = Path(scratch)/name
            shutil.copytree(SOURCE/name, dest, symlinks=True,
                            ignore=shutil.ignore_patterns('node_modules', '__pycache__', '.*', '*.pyc', '*.log'))
            if any(p.is_symlink() for p in dest.rglob('*')):
                raise SystemExit('Only regular files are supported.')
        for name in SKILLS:
            (Path(scratch)/name).rename(target/name)
    print('Installed jing-ot + jing-stack. In Codex, start with $jing-ot.')


if __name__ == '__main__':
    install()
