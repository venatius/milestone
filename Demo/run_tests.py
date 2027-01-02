"""Run every test file at the same time and say which ones failed. Standard library only.

    python -X utf8 Demo/run_tests.py            all tests
    python -X utf8 Demo/run_tests.py stages     only files whose path contains "stages"
"""
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent


def run(file):
    start = time.time()
    done = subprocess.run([sys.executable, '-X', 'utf8', str(file)], cwd=PROJECT, capture_output=True, text=True, encoding='utf-8', errors='replace')
    return file.relative_to(PROJECT).as_posix(), done.returncode, done.stdout + done.stderr, time.time() - start


def main():
    wanted = sys.argv[1:]
    files = sorted(f for f in [*PROJECT.glob('Demo/test_*.py'), *PROJECT.glob('features/*/test_*.py')] if f.name != 'test_pipeline.py')   # it only starts other files
    files = [f for f in files if not wanted or any(w in f.relative_to(PROJECT).as_posix() for w in wanted)]
    if not files:
        raise SystemExit('No test file matches.')
    failed = []
    with ThreadPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        for name, code, output, seconds in pool.map(run, files):
            summary = output.strip().splitlines()[-1] if output.strip() else 'no output'
            print(f"{'pass' if code == 0 else 'FAIL'}  {name}  {seconds:.0f} s  {summary}", flush=True)
            if code:
                failed.append(name)
                print(output)
    raise SystemExit(f"{len(failed)} of {len(files)} test files failed: {', '.join(failed)}" if failed else 0)


if __name__ == '__main__':
    main()
