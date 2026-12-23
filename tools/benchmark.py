"""Measure end-to-end public source rechecks. The only network reads use the shipped example."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
TRACE = ROOT / 'skills/jing-search/scripts/trace.py'
SPEC = ROOT / 'docs/examples/source-study.json'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--github', action='store_true', required=True, help='allow public GitHub reads')
    parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        cmd = [sys.executable, '-I', '-B', '-S', TRACE, SPEC, '--show', '--cache', work]

        def timed(argv):
            start = time.perf_counter()
            data = subprocess.check_output(argv, cwd=work, timeout=180)
            return (time.perf_counter() - start) * 1000, sha256(data).hexdigest()

        cold, expected = timed([*cmd, '--github'])
        hot = []
        for _ in range(7):
            duration, digest = timed(cmd)
            if digest != expected:
                sys.exit('Output changed. Comparison invalid.')
            hot.append(duration)
        print(
            json.dumps(
                {
                    'scope': 'same pinned ranges and outputs, including Python startup',
                    'python': sys.version.split()[0],
                    'public_files': len(list(Path(work).iterdir())),
                    'cold_ms': round(cold, 2),
                    'warm_ms': [round(t, 2) for t in hot],
                    'median_warm_ms': round(statistics.median(hot), 2),
                    'ratio': round(cold / statistics.median(hot), 1),
                    'output_sha256': expected,
                },
                indent=2,
            )
        )


if __name__ == '__main__':
    main()
