"""Steps 6 and 7: build a test copy of the site, check it, put it in place, and write the report."""
import datetime as dt
import filecmp
import shutil
import subprocess
import sys

from safe_files import replace_all, save

from . import checks, common

BUILDER = common.DEMO/'build_site.py'


def report(run, db, names, result, taken, held):
    stamp = run.started.strftime('%Y-%m-%d-%H%M%S')
    path = common.PROJECT/'Notes'/'Run Logs'/f'pipeline-run-{stamp}.md'
    if path.exists():   # two short runs in the same second
        stamp += dt.datetime.now().strftime('-%f')
        path = path.with_name(f'pipeline-run-{stamp}.md')
    run.close()
    lines = [
        f'# Pipeline run, {run.started:%d %B %Y, %H:%M}', '',
        f'**Result:** {result}',
        f"**Communities:** {', '.join(names)}",
        f'**DLD snapshot:** {taken}',
        f'**Positions waiting for a person:** {held} (see Data/position-review.csv)', '',
        '**Seconds per step:** '+', '.join(f'{k} {b-a}' for k, a, b in run.clock),
        f'**Time:** {(dt.datetime.now()-run.started).seconds/60:.1f} minutes', '',
        '| Step | Check | Result | Detail |', '|---|---|---|---|']
    lines += [f"| {s} | {n} | {r} | {d.replace('|', '/')} |" for s, n, r, d in run.checks]
    path.parent.mkdir(parents=True, exist_ok=True)
    save(path, '\n'.join(lines)+'\n')
    with db:
        db.execute('insert into runs values(?,?,?,?,?)', (stamp, dt.datetime.now().isoformat(timespec='seconds'), ', '.join(names), result,
                                                          taken))
        db.executemany('insert into checks values(?,?,?,?,?)', [(stamp, *c) for c in run.checks])
    run.area = ''
    run.say(f'\n{result}\nReport: {path.relative_to(common.PROJECT)}')


def publish(run, data, slugs, waiting, cache):
    """Put the checked images, data and page in place, all or nothing."""
    images = [(waiting/'images'/f, common.SAT/f) for f in sorted(checks.page_files(data, slugs))]
    pairs = [(a, b) for a, b in images if a.is_file() and not (b.is_file() and filecmp.cmp(a, b, shallow=False))]
    pairs += [(waiting/f, common.DATA/f) for f in [f'community-{s}.json' for s in sorted(slugs)]+['dubai-registry.json']]
    pairs += [(cache/'demo-dubai.js', common.PROJECT/'demo-dubai.js'), (cache/'site-new.html', common.PROJECT/'demo.html')]
    live, stamp = common.PROJECT/'demo.html', f'{run.started:%Y%m%d-%H%M%S}'
    if live.exists():
        shutil.copy2(live, cache/f'site-before-{stamp}.html')
    common.SAT.mkdir(parents=True, exist_ok=True)
    replace_all(pairs, cache/f'publish-{stamp}')
    return 'Published to the local site.'


def build(run, db, taken, slugs, waiting, cache):
    """Build a test copy of the site from the waiting data and check it."""
    run.step('6. Build and check the site')
    new = cache/'site-new.html'
    r = subprocess.run([sys.executable, '-X', 'utf8', str(BUILDER), '--out', str(new), '--waiting', str(waiting), '--areas',
                        ','.join(sorted(slugs))], capture_output=True, text=True, encoding='utf-8')
    run.check('build', 'The site builder finished', r.returncode == 0, (r.stderr or r.stdout)[-300:].strip())
    checks.check_script(run, new)
    return checks.check_page(run, new, common.PROJECT/'demo.html', db, taken, slugs, waiting/'images')
