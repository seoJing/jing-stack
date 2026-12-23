import json
import importlib.util
from unittest.mock import patch
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'skills/jing-search/scripts/trace.py'


class SourceTrace(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

        def git(*args):
            return subprocess.check_output(
                [
                    'git',
                    '-c',
                    'core.hooksPath=/dev/null',
                    '-c',
                    'user.name=Test',
                    '-c',
                    'user.email=test@example.test',
                    *args,
                ],
                cwd=self.root,
            )

        git('init', '-q')
        (self.root / 'flow.py').write_text('def stop(n): return n == 3\nstop(2)\nassert stop(3)\n')
        git('add', 'flow.py')
        git('commit', '-qm', 'fixture')
        self.head = git('rev-parse', 'HEAD').decode().strip()
        self.source = {
            'repo': 'local',
            'revision': self.head,
            'anchors': [
                {'role': role, 'path': 'flow.py', 'start': n, 'end': n, 'match': text}
                for n, (role, text) in enumerate(
                    [('implementation', 'def stop('), ('caller', 'stop(2)'), ('test', 'assert stop(3)')], 1
                )
            ],
            'observed': '불릴 때마다 수를 검사함',
            'take': '종료 기준',
            'leave': '고정 상수',
            'revisit': '작업 비용이 달라질 때',
            'probe': '네 번째 호출이 없어야 함',
        }
        self.data = {'question': '어디에서 멈출까?', 'local': '다시 물어보는 흐름', 'sources': [self.source]}

    def trace(self, *args):
        spec = self.root / 'spec.json'
        spec.write_text(json.dumps(self.data))
        return subprocess.run(
            [sys.executable, '-I', '-B', SCRIPT, spec, *args], cwd=self.root, capture_output=True, text=True
        )

    def test_reads_committed_lines_only_and_keeps_code_out_of_report(self):
        (self.root / 'flow.py').write_text('different local bytes')
        out = self.root / 'private.json'
        run = self.trace('--show', '--out', out)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn('def stop(n)', run.stdout)
        self.assertNotIn('def stop(', out.read_text())
        result = json.loads(out.read_bytes())
        self.assertEqual(result['sources'][0]['revision'], self.head)
        self.assertEqual(len(result['sources'][0]['anchors'][0]['sha256']), 64)
        self.assertEqual(result['sources'][0]['anchors'][0]['path'], 'flow.py')
        self.assertNotEqual(self.trace('--out', out).returncode, 0)

    def test_rejects_fabricated_locations_and_incomplete_chains(self):
        original = self.source['anchors'][0]
        for mutate in [
            {'path': '../flow.py'},
            {'role': 'docs'},
            {'match': 'not_in_code'},
            {'match': ' '},
            {'start': 0},
            {'end': 99},
            {'start': True},
        ]:
            self.source['anchors'][0] = {**original, **mutate}
            run = self.trace()
            self.assertNotEqual(run.returncode, 0, (mutate, run.stdout))
        self.source['anchors'] = self.source['anchors'][1:]
        self.assertNotEqual(self.trace().returncode, 0)

    def test_only_pinned_public_sources_use_explicit_cache(self):
        spec = importlib.util.spec_from_file_location('study', SCRIPT)
        study = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(study)
        cache = self.root / 'refs'
        self.source.update(repo='example/project', license='LICENSE')
        with patch.object(
            study, 'read_blob', side_effect=['MIT license', (self.root / 'flow.py').read_text()]
        ) as fetch:
            cold = study.trace(self.data, True, False, cache)
            self.assertEqual(fetch.call_count, 2)
            self.assertEqual(study.trace(self.data, False, False, cache), cold)
            self.assertEqual(fetch.call_count, 2)
            self.source['revision'] = 'b' * 40
            with self.assertRaisesRegex(ValueError, '--github'):
                study.trace(self.data, False, False, cache)
            self.source['revision'] = self.head
            for file in cache.iterdir():
                file.write_text('arbitrary bytes')
            with self.assertRaisesRegex(ValueError, 'cache'):
                study.trace(self.data, False, False, cache)
        self.source['repo'] = 'local'
        self.assertEqual(self.trace('--cache', self.root / 'private').returncode, 0)
        self.assertFalse((self.root / 'private').exists())

    def test_ref_and_network_are_explicit(self):
        self.source['revision'] = 'HEAD'
        self.assertNotEqual(self.trace().returncode, 0)
        self.source.update(revision=self.head, repo='example/project', license='LICENSE')
        self.assertIn('--github', self.trace().stderr)
        self.source.update(repo='../../untrusted')
        self.assertNotEqual(self.trace('--github').returncode, 0)
