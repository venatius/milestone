"""Milestone automation: one command from a DLD file to checked project pages.

    python -X utf8 Demo/run_pipeline.py                      every configured community
    python -X utf8 Demo/run_pipeline.py --community arjan    one community, or several: arjan,majan
    python -X utf8 Demo/run_pipeline.py --dld <file.csv>     read a specific DLD projects export
    python -X utf8 Demo/run_pipeline.py --together 1         one area after another, as before
    python -X utf8 Demo/run_pipeline.py --repair             read the saved DLD web page files again, download nothing
    python -X utf8 Demo/test_pipeline.py                     prove that the checks stop bad data

Steps: 1 intake, 2 locate, 3 satellite, 4 measure, 5 photos, 6 build, 7 publish.
Steps 1 and 2 run once and in order. Steps 3 to 5 run for up to 3 areas at the same time, each in its own process.
Every step ends with checks. A failed check stops the run and leaves the live site as it was: new images and
data wait in the cache folder and are copied into the project only when every area has passed.
A project whose position is unsure keeps its registry page and waits in Data/position-review.csv.
New automatic positions need one look at a photo sheet before their first publication (--looked CODE, --hold).
Each step has its own file in Demo/pipeline/. This file puts them in order.
"""
import argparse
import contextlib
import datetime as dt
import json
import re
import sqlite3
import traceback
from pathlib import Path

import fetch_site_frames as photos
from safe_files import HalfDone, only_one, save
from pipeline import areas, checks, common, intake, locate, photo_sheets, publish, records
from pipeline.common import Run, Stop, compact

def update(run, db, args, chosen, cache):
    """A normal run: read the newest DLD file, renew the chosen areas and publish. Returns (result, DLD date, positions held)."""
    if args.dld:
        source = args.dld
    else:
        dated = [(found[0], p) for p in common.DATA.glob('projects[-_]*.csv') if (found := re.search(r'20\d\d-\d\d-\d\d', p.name))]
        run.check('intake', 'There is a dated DLD file in Data', dated, '' if dated else 'Save it as, for example, projects-2026-12-28.csv')
        source = max(dated)[1]
    run.taken = intake.intake(run, db, source)
    if args.intake_only:
        return 'Saved as history.'
    taken = run.taken = db.execute('select max(taken) from snapshots').fetchone()[0]   # an older file only adds history
    locate.refresh_places(run, cache)
    extra, ids = intake.buildings_index(cache), locate.plain_ids(db)
    n = locate.read_reviews(db)
    locate.hold_projects(run, db, args.hold, chosen, taken)
    asked = {k: v for c in chosen for k, v in checks.shown_places(cache/'waiting', c['slug']).items()} if args.looked else {}
    if args.looked:
        right = bool(asked) and args.looked == checks.sheet_code(asked)
        run.check('look', 'The code belongs to the latest photo sheets', right,
                  '' if right else 'Look at the sheets again, then use the new code')
    if n:
        run.say(f'   {n} decisions read from the review file.')
    today = dt.date.today()
    months = [f'{y}-{m:02}' for y in range(2016, today.year+1) for m in range(1, 13)]
    past = [m for m in months if m <= f'{today:%Y-%m}']
    together = min(args.together, len(chosen))
    waiting = cache/'waiting'   # new data and images stay here until everything has passed
    (waiting/'images').mkdir(parents=True, exist_ok=True)
    common.SAT.mkdir(parents=True, exist_ok=True)
    jobs, details, sheets = [], {}, []
    for com in chosen:
        rows = locate.area_rows(db, com, taken, ids)
        run.check('locate', f"DLD lists projects for {com['name']}", bool(rows), len(rows))
        locate.keep_reviewed(db, com)
        pos, box = locate.place(run, db, com, [locate.to_locate(r, extra) for r in rows], cache)
        recs = details[com['slug']] = records.records(com, rows, extra, pos, taken)
        locate.check_outlines(run, recs)
        kinds = {p['id']: p['kind'] for p in recs}
        sites = {p['id']: (com['slug'], *p['point'], 120 if p['kind'] == 'Community' else 30) for p in recs if p['point']}
        jobs.append((com, sites, kinds, box, past, months, cache, None, 8 if together == 1 else 5, run.started, together == 1))
    run.close()
    run.say(f'Finished: locations   [{run.now()} s]')
    releases = photo_sheets.esri_releases(cache)
    done = areas.all_areas(run, [(*j[:7], releases, *j[8:]) for j in jobs], together, waiting/'images')
    for com in chosen:
        recs, sig, pics = details[com['slug']], done[com['slug']]['sig'], done[com['slug']]['pics']
        was, photos.SAT = photos.SAT, waiting/'images'
        try:
            sheets.append(str(photo_sheets.look_sheet(com, recs, pics).relative_to(common.PROJECT)))
        finally:
            photos.SAT = was
        data = dict(slug=com['slug'], name=com['name'], prefix=com['prefix'], intro=com.get('intro', ''),
                    reviewed=bool(com.get('reviewed')), snapshot=taken, months=months,
                    projects=recs, signals=sig['sites'], scenes=sig['scenes'], frames=sig['frames'], photos=pics)
        save(waiting/f"community-{com['slug']}.json", compact(data))
    records.dubai_list(db, extra, ids, taken, waiting)
    locate.read_reviews(db)   # decisions typed in while this run was busy must not be overwritten. They count from the next run
    run.held = locate.write_reviews(db, taken)
    if args.looked:
        fine = checks.approve(db, asked)
        run.check('look', 'A person looked at the new positions', True, f'{len(fine)} confirmed on this run')
    slugs = {c['slug'] for c in chosen}
    data = publish.build(run, db, taken, slugs, waiting, cache)
    run.step('7. Publish to the local site')
    shown = {p['number'] for recs in details.values() for p in recs}
    waits = db.execute("""select x.number from positions x join projects p on p.number=x.number and p.taken=?
                          where x.level<>'review' and x.looked is null""", (taken,))
    unseen = [r[0] for r in waits if r[0] in shown]
    code = checks.sheet_code({k: v for c in chosen for k, v in checks.shown_places(waiting, c['slug']).items()})
    if args.no_publish:
        return 'Checked, not published.'+(f' {len(unseen)} new positions need a look. The code for these photo sheets is {code}.' if unseen
                                          else '')
    ask = (f"{len(unseen)} new. Open {', '.join(sheets)}, then run again with the same areas and --looked {code}, "
           'and --hold <numbers> for any that look wrong')
    run.check('publish', 'Every new position has been looked at once', not unseen, ask if unseen else '')
    return publish.publish(run, data, slugs, waiting, cache)


def repair(run, db, args, chosen, cache):
    """Read the saved files of the DLD web page again, rebuild their snapshots and changes, and publish the records.
    Positions, approvals, points, photos and satellite values stay exactly as they are. Nothing is downloaded."""
    files = [(r['taken'], common.DATA/r['file']) for r in db.execute("""select * from snapshots s where exists
             (select 1 from projects p where p.taken=s.taken and p.seen=s.taken and p.name_en<>'') order by taken""")]
    lost = [p.name for _, p in files if not p.is_file()]
    run.check('intake', 'Every file to read again is in Data', files and not lost, ', '.join(lost) or f'{len(files)} files')
    copy = cache/f'milestone-before-repair-{run.started:%Y%m%d-%H%M%S}.db'
    with contextlib.closing(sqlite3.connect(copy)) as safe:
        db.backup(safe)
    run.say(f'   The database was copied to {copy}')
    for _, path in files:
        intake.intake(run, db, path, again=True)
    taken = run.taken = db.execute('select max(taken) from snapshots').fetchone()[0]
    extra, ids = intake.buildings_index(cache), locate.plain_ids(db)
    waiting = cache/'repair'
    waiting.mkdir(exist_ok=True)
    for com in chosen:
        name = f"community-{com['slug']}.json"
        old = json.loads((common.DATA/name).read_text(encoding='utf-8'))
        rows = locate.area_rows(db, com, taken, ids)
        pos = locate.positions(db, rows)
        run.check('repair', f"{com['name']} has the same projects",
                  {r['number'] for r in rows} == {p['number'] for p in old['projects']} == set(pos), len(rows))
        recs = records.records(com, rows, extra, pos, taken)
        moved = [p['number'] for p, q in zip(recs, sorted(old['projects'], key=lambda p: p['number'])) if p['point'] != q['point']]
        run.check('repair', f"{com['name']} keeps every point", not moved, moved[:5] or '')
        locate.check_outlines(run, recs)
        save(waiting/name, compact(dict(old, snapshot=taken, projects=recs)))
    records.dubai_list(db, extra, ids, taken, waiting)
    slugs = {c['slug'] for c in chosen}
    data = publish.build(run, db, taken, slugs, waiting, cache)
    run.step('7. Publish to the local site')
    return 'Checked, not published.' if args.no_publish else publish.publish(run, data, slugs, waiting, cache)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--community')
    ap.add_argument('--dld')
    ap.add_argument('--cache', default=str(Path.home()/'.milestone-cache'))
    ap.add_argument('--looked', metavar='CODE', help='confirm that you checked the photo sheets. The last run printed their code')
    ap.add_argument('--hold', default='', help='project numbers to hold, separated by commas')
    ap.add_argument('--no-publish', action='store_true', help='run every check but leave the live site alone')
    ap.add_argument('--together', type=int, default=3, choices=(1, 2, 3), help='how many areas to download and measure at the same time')
    ap.add_argument('--intake-only', action='store_true', help='save a DLD file as history and stop')
    ap.add_argument('--repair', action='store_true', help='read the saved DLD web page files again and republish. Downloads nothing')
    args = ap.parse_args()
    cache = Path(args.cache)
    lock = only_one(cache)
    try:
        return run_once(args, cache)
    finally:
        lock.close()


def run_once(args, cache):
    chosen = [c for c in json.loads(common.CONFIG.read_text(encoding='utf-8')) if not args.community
              or c['slug'] in args.community.split(',')]
    if not chosen or args.community and len(chosen) != len(set(args.community.split(','))):
        raise SystemExit('That community is not in Data/pipeline-communities.json.')
    if args.repair and (args.community or args.dld or args.looked or args.hold or args.intake_only):
        raise SystemExit('--repair works on every area and every saved file, so use it only with --cache or --no-publish.')
    with contextlib.closing(intake.database()) as db:
        run, code = Run(), 0
        try:
            result = (repair if args.repair else update)(run, db, args, chosen, cache)
        except Stop as why:
            result, code = f'Stopped. The live site was not changed. {why}', 1
        except HalfDone as why:
            run.checks.append(('publish', 'The old site was put back', 'stop', str(why)))
            result, code = f'Stopped. {why}', 1
        except Exception as why:   # a bug or a full disk must also end with a report, and with the site as it was
            traceback.print_exc()
            run.checks.append(('program', 'The program finished', 'stop', f'{type(why).__name__}: {why}'))
            result, code = f'Stopped. The live site was not changed. The program failed: {type(why).__name__}: {why}', 1
        if code or not args.intake_only:
            publish.report(run, db, [c['name'] for c in chosen], result, run.taken, run.held)
        return code


if __name__ == '__main__':
    raise SystemExit(main())
