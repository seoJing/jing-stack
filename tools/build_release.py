"""Build two offline, versioned ZIPs from a reviewed list. Never reads git status or uploads."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import subprocess
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from install import SKILLS, SOURCE, release_files, validate  # noqa: E402


def json_bytes(data):
    return (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode('utf-8')


def checksums(data):
    return ''.join(f'{hashlib.sha256(data[k]).hexdigest()}  {k}\n' for k in sorted(data)).encode('utf-8')


def read_sources():
    validate(SOURCE, SKILLS)
    data = {name: (ROOT / name).read_bytes() for name in release_files()}
    manifest = json.loads(data['plugin.json'])
    version = data['skills/jing-stack/version.txt'].decode().strip()
    if not re.fullmatch(r'\d+\.\d+\.\d+(?:-rc\.\d+)?', version) or manifest['name'] != 'jing-stack':
        raise ValueError('Invalid release identity.')
    if any(
        value != version
        for value in (
            manifest['version'],
            json.loads(data['tools/ui/package.json'])['version'],
            json.loads(data['tools/ui/package-lock.json'])['version'],
            json.loads(data['skills/jing-stack/evidence/package.json'])['version'],
            json.loads(data['skills/jing-stack/evidence/package-lock.json'])['version'],
        )
    ):
        raise ValueError('Check the plugin, evidence and skill version numbers.')
    expected = {'skills/' + key + '/SKILL.md' for key in SKILLS}
    if {name for name in data if name.endswith('/SKILL.md')} != expected:
        raise ValueError('Unexpected registered skills.')
    for name in SKILLS:
        if f'skills/{name}/agents/openai.yaml' not in data:
            raise ValueError('Missing skill metadata: ' + name)
    extension = manifest['extensions']['com.openai']
    ui = extension['interface']
    for path in [extension['onboardingSkill'], ui['composerIcon'], ui['logo']]:
        if not path.startswith('./') or path[2:] not in data:
            raise ValueError('Invalid plugin resource: ' + path)
    upstreams = json.loads(data['skills/jing-stack/upstreams.json'])
    for name, base in [
        ('marked', 'skills/jing-stack/upstream/marked/'),
        ('openui', 'skills/jing-stack/upstream/openui/'),
        ('uipro', 'skills/jing-stack/upstream/uipro/'),
        ('rae', 'skills/jing-stack/upstream/rae/'),
        ('rea', 'skills/jing-stack/upstream/rea/'),
        ('draftmancer', 'skills/jing-search/examples/'),
    ]:
        files = upstreams[name]['files']
        if 'LICENSE' not in files or len(files) < 2:
            raise ValueError('Missing adaptation or notice for ' + name)
        for filename, digest in files.items():
            if hashlib.sha256(data[base + filename]).hexdigest() != digest:
                raise ValueError('Check the pinned sources and notice for ' + name)
    origin = json.loads(data['skills/jing-search/examples/origin.verified.json'])['sources'][0]
    ref = upstreams['draftmancer']
    if (
        origin['revision'] != ref['rev']
        or origin['repo'] != ref['repo']
        or origin['licenseSha256'] != ref['files']['LICENSE']
        or not any(
            row['sha256'] == ref['excerptSha256'] and row['id'] == 'origin' for row in origin['anchors']
        )
    ):
        raise ValueError('Check product example provenance.')
    for name, body in data.items():
        if name.endswith(('.pyc', '.log', '.zip', '.pem', '.key')) or re.search(
            rb'/(?:Users|private/tmp)/[^/\s]+/', body
        ):
            raise ValueError('Review local data in ' + name)
    return data, manifest, version


def marketplace(data, manifest):
    name = manifest['name']
    catalog = {
        'name': 'jing-local',
        'interface': {'displayName': 'Jing Stack'},
        'plugins': [
            {
                'name': name,
                'source': {'source': 'local', 'path': './plugins/' + name},
                'policy': {'installation': 'AVAILABLE', 'authentication': 'ON_INSTALL'},
                'category': 'Productivity',
            }
        ],
    }
    plugin = {
        p: b
        for p, b in data.items()
        if p.startswith(('skills/', 'assets/')) or p in ('plugin.json', 'NOTICE.md')
    }
    plugin['.codex-plugin/plugin.json'] = json_bytes(
        {
            **{key: manifest[key] for key in ('name', 'version', 'description')},
            'skills': './skills/',
            **manifest['extensions']['com.openai'],
        }
    )
    return {
        '.agents/plugins/marketplace.json': json_bytes(catalog),
        'README.md': data['docs/marketplace.md'],
        **{'plugins/' + name + '/' + p: b for p, b in plugin.items()},
    }


def offline_demo(folder, reviewed):
    # Always create examples in this process's private temporary workspace.
    subprocess.run(
        [sys.executable, '-I', '-B', ROOT / 'tools/demo.py', folder],
        check=True,
        stdout=subprocess.DEVNULL,
        timeout=120,
    )
    # Only the workshop's generated bytes may become examples. Check the
    # repository snapshots as well so a GitHub download and both ZIPs agree.
    samples = {}
    for path in folder.iterdir():
        if path.is_symlink() or not path.is_file():
            raise ValueError('Unexpected workshop output: ' + path.name)
        samples['demo/' + path.name] = path.read_bytes()
    changed = sorted(
        name for name in samples.keys() | reviewed.keys() if samples.get(name) != reviewed.get(name)
    )
    if changed:
        raise ValueError('Rebuild and review the offline demo: ' + ', '.join(changed))
    meta = json.loads(samples['demo/pr.json'])
    if (
        not meta['example']
        or meta['repo'] != 'example/review-kit'
        or any(os.fsencode(str(folder.parent)) in body for body in samples.values())
    ):
        raise ValueError('Unexpected example data.')
    return samples


def archive(output, name, entries):
    path = output / (name + '.zip')
    with ZipFile(path, 'x') as zip_file:
        for relative, body in sorted({**entries, 'CONTENTS.sha256': checksums(entries)}.items()):
            item = ZipInfo(name + '/' + relative, date_time=(2026, 1, 1, 0, 0, 0))
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            zip_file.writestr(item, body, compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(path) as check:
        if check.testzip() is not None:
            raise ValueError('Archive verification failed.')
    return path


def build(output):
    data, manifest, version = read_sources()
    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise ValueError('Choose a new release directory.')
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp) / 'release'
        stage.mkdir(mode=0o700)
        examples = {p: b for p, b in data.items() if p.startswith('demo/')}
        demo = offline_demo(Path(tmp) / 'demo', examples)
        files = [
            archive(stage, 'jing-stack-' + version, data),
            archive(stage, 'jing-stack-marketplace-' + version, {**marketplace(data, manifest), **demo}),
        ]
        summary = checksums({p.name: p.read_bytes() for p in files})
        (stage / 'SHA256SUMS').write_bytes(summary)
        os.rename(stage, output)
    print(summary.decode(), end='')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, help='new output directory')
    try:
        build(parser.parse_args().output)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        sys.exit(f'Release stopped: {exc}')
