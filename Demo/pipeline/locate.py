"""Step 2: find a point for every project, and keep the decisions people made about them."""
import collections
import csv
import datetime as dt
import json
import subprocess
import sys
import time

import locate_projects as locator
import photo_strips as strips

from . import common, intake
from .common import Stop, num

# DLD leaves the community blank for some projects, so their registry area is used instead
COMMUNITY = "coalesce(nullif(p.master, ''), p.area)"


def read_reviews(db):
    """A person's decision in the review file always wins over the automatic one."""
    if not common.REVIEW.exists():
        return 0
    done = 0
    with open(common.REVIEW, encoding='utf-8-sig', newline='') as handle:
        for r in csv.DictReader(handle):
            choice = (r.get('decision') or '').strip().lower()
            if choice not in ('approve', 'move', 'photos', 'unknown'):   # photos: dated images fit the registry dates
                continue
            lon, lat = (num(r['new_lon']), num(r['new_lat'])) if choice == 'move' else (num(r['suggested_lon']), num(r['suggested_lat']))
            if choice != 'unknown' and not (lon and lat and 54.8 < lon < 55.7 and 24.6 < lat < 25.5):
                raise Stop(f"locate: the review of project {r['number']} has no usable position.")
            old = db.execute('select * from positions where number=?', (r['number'],)).fetchone()
            fam, osm, developer = (old['fam'], old['osm'], old['developer']) if old else (None, None, None)
            level = {'unknown': 'review', 'photos': 'photos'}.get(choice, 'person')
            today = dt.date.today().isoformat()
            if choice == 'unknown':
                lon = lat = None
            with db:
                db.execute('insert or replace into positions values(?,?,?,?,?,?,?,?,?,?,?)',
                           (int(r['number']), lon, lat, level, r.get('comment') or f'Decision: {choice}', fam, osm, developer, 'person',
                            today, today))
            done += 1
    return done


def write_reviews(db, taken):
    rows = db.execute(f'''select p.number, p.area, {COMMUNITY} master, x.*
                         from positions x join projects p on p.number = x.number and p.taken = ?
                         where x.level = 'review' order by {COMMUNITY}, p.number''', (taken,)).fetchall()
    named = db.execute('select number, name_en, name_ar from projects where taken=?', (taken,))
    names = {r['number']: r['name_en'] or r['name_ar'] for r in named}
    with open(common.REVIEW, 'w', encoding='utf-8-sig', newline='') as handle:
        w = csv.writer(handle)
        w.writerow(['number', 'name', 'community', 'why_held', 'suggested_lon', 'suggested_lat', 'map_link', 'decision', 'new_lon',
                    'new_lat', 'comment'])
        for r in rows:
            link = f"https://www.openstreetmap.org/?mlat={r['lat']}&mlon={r['lon']}#map=18/{r['lat']}/{r['lon']}" if r['lat'] else ''
            w.writerow([r['number'], names[r['number']], r['master'], r['reason'], r['lon'], r['lat'], link, '', '', '', ''])
    return len(rows)


def refresh_places(run, cache):
    """Open Overture places support positions. They are renewed monthly, and the old file is kept if that fails."""
    file = cache/'overture-places.parquet'
    if file.exists() and time.time()-file.stat().st_mtime < 30*86400:
        return
    r = subprocess.run([sys.executable, '-X', 'utf8', str(common.DEMO/'fetch_overture.py')], capture_output=True, text=True,
                       encoding='utf-8')
    run.check('locate', 'Open map places were renewed', r.returncode == 0, r.stderr[-200:].strip(), stop=False)


def researched():
    """Points found by reading public pages, each with at least two sources and a second check. They still need a person's look."""
    path = common.DATA/'researched-positions.json'
    return {p['number']: p for p in json.loads(path.read_text(encoding='utf-8'))} if path.exists() else {}


def place(run, db, com, projects, cache):
    run.step(f"2. Locate: {com['name']}")
    try:
        found, box = locator.locate(projects, cache, f"osm-{com['slug']}")
    except ValueError as why:
        run.check('locate', 'Enough projects have a named place on the map', False, why)
    more = researched()
    for n, d in found.items():
        # 'instead' marks a researched point that is better than the automatic one
        if n in more and (d['level'] == 'review' or more[n].get('instead')):
            found[n] = {**d, 'point': (more[n]['lon'], more[n]['lat']), 'level': 'sources', 'reason': '', 'fam': None, 'osm': None,
                        'developer': None}
    fixed = {r['number'] for r in db.execute("select number from positions where decided_by='person'")}
    before = {r['number']: dict(r) for r in db.execute('select * from positions')}
    with db:
        for n, d in found.items():
            if n not in fixed:
                p = d['point'] or (None, None)
                was = before.get(n)
                same = was and was['lon'] and p[0] and locator.metres((was['lon'], was['lat']), p) < 15
                if same and was['looked']:
                    p = was['lon'], was['lat']   # stay on the point a person saw, so small moves cannot add up
                db.execute('insert or replace into positions values(?,?,?,?,?,?,?,?,?,?,?)',
                           (n, p[0], p[1], d['level'], d['reason'], d['fam'], d['osm'], d['developer'], 'auto', dt.date.today().isoformat(),
                            was['looked'] if same else None))
    pos = {r['number']: dict(r) for r in db.execute('select * from positions') if r['number'] in found}
    ok = {n: p for n, p in pos.items() if p['level'] != 'review'}
    levels = collections.Counter(p['level'] for p in pos.values())
    run.check('locate', 'Every project has a decision', len(pos) == len(projects), dict(levels))
    run.check('locate', 'Enough positions are approved to continue', len(ok) >= 5, f'{len(ok)} approved, {len(pos)-len(ok)} held')
    lon, lat = [p['lon'] for p in ok.values()], [p['lat'] for p in ok.values()]
    box = [round(min(lon)-.004, 4), round(min(lat)-.004, 4), round(max(lon)+.004, 4), round(max(lat)+.004, 4)]
    size = locator.metres(box[:2], box[2:])
    run.check('locate', 'The community fits one satellite area', size < 12000, f'{size/1000:.1f} km corner to corner')
    return pos, box


def reviewed(com):
    """Details a person already checked for this community, by project number."""
    return {p['number']: p for p in json.loads((common.DATA/com['reviewed']).read_text(encoding='utf-8'))} if com.get('reviewed') else {}


def in_others_outline(points):
    """{project: the other project whose outline holds its point}. points: {project number: point}."""
    path = common.DATA/'feature-outlines.json'
    shapes = [(o['number'], o['shape']) for o in json.loads(path.read_text(encoding='utf-8'))['projects']] if path.exists() else []
    return {n: other for n, p in points.items() if p for other, shape in shapes if other != n and strips.inside(*p, [shape])}


def keep_reviewed(db, com):
    """Positions a person checked before the pipeline existed count as a person's decision."""
    today = dt.date.today().isoformat()
    with db:
        for n, k in reviewed(com).items():
            if not db.execute("select 1 from positions where number=? and decided_by='person'", (n,)).fetchone():
                lon, lat = k['point'] or (None, None)
                db.execute('insert or replace into positions values(?,?,?,?,?,?,?,?,?,?,?)',
                           (n, lon, lat, 'person' if k['point'] else 'review',
                            'Reviewed on 22 December 2026.' if k['point'] else 'No source gives a reliable position.',
                           None, None, k['developer'], 'person', today, today))


def plain_ids(db):
    return {r['number']: r['project_id'] for r in db.execute("select number, project_id from projects where project_id<>'' order by taken")}


def area_rows(db, com, taken, ids):
    rows = [dict(r) for r in db.execute(f'select * from projects p where taken=? and {COMMUNITY}=? order by number',
                                        (taken, com['master']))]
    for r in rows:
        r['project_id'] = r['project_id'] or ids.get(r['number'], '')
    return rows


def positions(db, rows):
    pos = {r['number']: dict(r) for r in db.execute('select * from positions')}
    return {r['number']: pos[r['number']] for r in rows if r['number'] in pos}


def check_outlines(run, recs):
    crossed = in_others_outline({p['number']: p['point'] for p in recs})
    run.check('locate', "No point falls inside another project's outline", not crossed,
              'Shown as approximate until checked: '+', '.join(f'{a} in {b}' for a, b in crossed.items()) if crossed else '', stop=False)


def hold_projects(run, db, text, chosen, taken):
    hold = {x.strip() for x in text.split(',') if x.strip()}
    ask = f'select x.number from positions x join projects p on p.number=x.number and p.taken=? where {COMMUNITY}=?'
    known = {str(r[0]) for c in chosen for r in db.execute(ask, (taken, c['master']))}
    run.check('look', 'Every number to hold is a project in these areas', not hold-known, ', '.join(sorted(hold-known)))
    with db:
        for x in hold:
            db.execute("update positions set level='review', decided_by='person', updated=?, reason=? where number=?",
                       (dt.date.today().isoformat(), 'Held after a look at the image. The point is not clearly on this building.', int(x)))


def to_locate(r, extra):
    """What the matcher needs to know about one project."""
    x = extra.get(r['project_id'], intake.EMPTY)
    return dict(number=r['number'], names=x['names'] or [n for n in [r['name_en']] if n], area=r['area'], plots=x['plots'],
                completed=r['completed'], large=r['villas'] >= 20)
