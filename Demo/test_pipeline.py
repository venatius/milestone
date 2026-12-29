"""Runs every pipeline test, one file per process, all at the same time.

    python -X utf8 Demo/test_pipeline.py
To run one part: test_intake.py, test_locate.py, test_measure.py, test_publish.py or test_update_page.py.
They use temporary folders and never touch the real database, the live site or the internet.
"""
import subprocess
import sys
import time
from pathlib import Path

PARTS = ('intake', 'locate', 'measure', 'publish', 'update_page')


def main():
    start, here = time.time(), Path(__file__).resolve().parent
    jobs = {p: subprocess.Popen([sys.executable, '-X', 'utf8', str(here/f'test_{p}.py')], cwd=here, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8') for p in PARTS}
    failed = []
    for part, job in jobs.items():
        said = job.communicate()[0].strip()
        if job.returncode:
            failed.append(part)
            print(said)
        print(f"{part}: {said.splitlines()[-1] if said else 'no answer'}")
    print(f"{'Failed: '+', '.join(failed) if failed else 'All passed'} in {time.time()-start:.0f} s")
    return bool(failed)


if __name__ == '__main__':
    raise SystemExit(main())
