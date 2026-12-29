"""Milestone automation: one command from a DLD file to checked project pages.

    python -X utf8 Demo/run_pipeline.py                      every configured community
    python -X utf8 Demo/run_pipeline.py --community arjan    one community, or several: arjan,majan
    python -X utf8 Demo/run_pipeline.py --dld <file.csv>     read a specific DLD projects export
    python -X utf8 Demo/run_pipeline.py --together 1         one area after another, as before
    python -X utf8 Demo/test_pipeline.py                     prove that the checks stop bad data

Steps: 1 intake, 2 locate, 3 satellite, 4 measure, 5 photos, 6 build, 7 publish.
Steps 1 and 2 run once and in order. Steps 3 to 5 run for up to 3 areas at the same time, each in its own process.
Every step ends with checks. A failed check stops the run and leaves the live site as it was: new images and
data wait in the cache folder and are copied into the project only when every area has passed.
A project whose position is unsure keeps its registry page and waits in Data/position-review.csv.
New automatic positions need one look at a photo sheet before their first publication (--looked CODE, --hold).
"""
import argparse
import collections
import concurrent.futures as cf
import contextlib
import csv
import datetime as dt
import filecmp
import json
import math
import multiprocessing
import hashlib
import re
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

import requests
from PIL import Image, ImageDraw

import fetch_site_frames as photos
import fetch_closeups as closer
import locate_projects as locator
import photo_strips as strips
import sample_monthly_sites as sampler
from safe_files import only_one, replace_all, save

PROJECT = Path(__file__).resolve().parent.parent
DATA = PROJECT/'Data'
SAT = PROJECT/'Images'/'Satellite'
DB = DATA/'milestone.db'
REVIEW = DATA/'position-review.csv'
CONFIG = DATA/'pipeline-communities.json'
BUILDER = Path(__file__).with_name('build_site.py')
RELEASES = 'https://s3-us-west-2.amazonaws.com/config.maptiles.arcgis.com/waybackconfig.json'
FIELDS = ['number', 'project_id', 'name_ar', 'name_en', 'status', 'percent', 'start', 'due', 'completed', 'units', 'villas',
          'developer', 'master', 'area', 'escrow', 'description']
STATUSES = {'ACTIVE', 'FINISHED', 'NOT_STARTED', 'PENDING', 'CONDITIONAL_ACTIVATING', 'FRIEZED', 'CANCELLED'}


class Stop(Exception):
    """A check failed. Nothing is published."""


class Run:
    """Collects every check so the run can be explained afterwards."""
    def __init__(self, started=None, area=''):
        self.started = started or dt.datetime.now()
        self.area = area   # set when this area runs next to others, so its lines can be told apart
        self.checks = []
        self.clock = []    # [step, first second, last second]
        self.taken, self.held = '', 0   # the DLD date and the positions that wait for a person, for the report

    def say(self, text):
        sys.stdout.write(''.join(f"{self.area+' | ' if self.area else ''}{line}\n" for line in text.split('\n')))
        sys.stdout.flush()

    def check(self, step, name, ok, detail='', stop=True):
        self.checks.append((f'{step}, {self.area}' if self.area else step, name, 'pass' if ok else ('stop' if stop else 'warning'), str(detail)))
        self.say(f"   {'PASS' if ok else ('STOP' if stop else 'WARN')}  {name}{': ' + str(detail) if detail != '' else ''}")
        if not ok and stop:
            raise Stop(f'{step}: {name}. {detail}')

    def step(self, text):
        self.close()
        self.clock.append([text, self.now(), None])
        self.say(f'{text}   [{self.now()} s]')

    def now(self):
        return int((dt.datetime.now()-self.started).total_seconds())

    def close(self):
        if self.clock and self.clock[-1][2] is None:
            self.clock[-1][2] = self.now()


def num(v):
    """A normal number, or None. The words nan and inf are blanks in some exports."""
    try:
        value = float(v)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def real_date(text):
    """True for a day that exists, written as 2026-12-28."""
    try:
        return bool(re.fullmatch(r'(19|20|21)\d\d-\d\d-\d\d', text)) and bool(dt.date.fromisoformat(text))
    except ValueError:
        return False


# ---------------------------------------------------------------- 1. intake

# Our name, the column in the full export (Dubai Pulse), the column in the DLD web page's file
COLUMNS = [('number', 'project_number', 'PROJECT_NUMBER'), ('project_id', 'project_id', None), ('name_ar', 'project_name', None), ('name_en', None, 'PROJECT_EN'),
           ('status', 'project_status', 'PROJECT_STATUS'), ('percent', 'percent_completed', 'PERCENT_COMPLETED'), ('start', 'project_start_date', 'START_DATE'),
           ('due', 'project_end_date', 'END_DATE'), ('completed', 'completion_date', 'COMPLETION_DATE'), ('units', 'no_of_units', 'CNT_UNIT'), ('villas', 'no_of_villas', 'CNT_VILLA'),
           ('developer', 'developer_name', 'DEVELOPER_EN'), ('master', 'master_project_en', 'MASTER_PROJECT_EN'), ('area', 'area_name_en', 'AREA_EN'),
           ('escrow', 'escrow_agent_name', None), ('description', 'project_description_en', 'DESCRIPTION_EN')]
NEEDED = {'number', 'status', 'percent', 'start', 'due', 'completed', 'master', 'area'}
FREE_TEXT = 'DESCRIPTION_EN'   # the only long text in the web page's file. DLD does not escape its quotes, so it can break a row


def number_or_blank(text):
    return text.strip().lower() in ('', 'nan') or num(text) is not None


def straight(cells):
    """The columns hold the kind of value they should. A shifted row puts words where numbers belong."""
    return all(number_or_blank(cells.get(c) or '') for c in ('no_of_units', 'no_of_villas', 'percent_completed', 'CNT_LAND', 'CNT_BUILDING', 'CNT_VILLA', 'CNT_UNIT', 'PERCENT_COMPLETED'))


def mend(cells, head, areas):
    """Read a broken row of the web page's file from both ends, around the free text that broke it. None unless every other column is certain."""
    if FREE_TEXT not in head or len(cells) < len(head):
        return None
    at = head.index(FREE_TEXT)
    after = len(head)-at-1
    row = dict(zip(head[:at], cells[:at])) | dict(zip(head[at+1:], cells[-after:]))
    counts = [row[c] for c in ('CNT_LAND', 'CNT_BUILDING', 'CNT_VILLA', 'CNT_UNIT') if c in row]
    dates = [row['START_DATE'][:10], row['END_DATE'][:10], *([row['COMPLETION_DATE'][:10]] if row['COMPLETION_DATE'] else [])]
    sure = row['PROJECT_NUMBER'].isdigit() and row['PROJECT_STATUS'] in STATUSES and num(row['PERCENT_COMPLETED']) is not None and all(map(real_date, dates)) \
        and len(counts) == 4 and all(c.isdigit() for c in counts) and row['AREA_EN'] in areas
    return dict(row, **{FREE_TEXT: ''}) if sure else None


def read_rows(path):
    """The columns, the good rows, the rows mended with certainty and the rows that cannot be trusted, as project numbers or line numbers."""
    with open(path, encoding='utf-8-sig', newline='') as handle:
        reader = csv.reader(handle)
        head = next(reader, [])
        raw = [(reader.line_num, cells) for cells in reader if cells]
    key = next((c for c in ('project_number', 'PROJECT_NUMBER') if c in head), None)
    if not key:
        return head, [], [], []
    at = head.index(key)
    starts = lambda cells: len(cells) > at and cells[at].strip().isdigit()
    good, torn = [], []
    for line, cells in raw:
        row = dict(zip(head, cells))
        if len(cells) == len(head) and starts(cells) and straight(row):
            good.append(row)
        elif not starts(cells) and torn and torn[-1][2] == len(good):   # the rest of the broken row just above it
            old = torn[-1][1]
            torn[-1][1] = old[:-1]+[f'{old[-1]} {cells[0]}']+cells[1:]
        else:
            torn.append([line, cells, len(good)])
    areas = {r.get('AREA_EN') for r in good} - {'', None}
    mended, lost = [], []
    for line, cells, _ in torn:
        row = mend(cells, head, areas)
        if row:
            mended.append(row)
        else:
            lost.append(int(cells[at]) if starts(cells) else f'line {line}')
    return head, good, mended, lost


def read_dld(path):
    """Read either official layout (Dubai Pulse or the DLD open data page) into one shape.
    Returns the projects, the file's date, the missing columns, and what happened to broken rows."""
    head, good, mended, lost = read_rows(path)
    pulse = 'project_number' in head
    names = {ours: full if pulse else page for ours, full, page in COLUMNS}
    missing = sorted(names[k] for k in NEEDED if names[k] not in head)
    broken = dict(mended=[], lost=lost)
    if missing:
        return [], '', missing, broken
    out = []
    for r in good+mended:
        p = {k: (r.get(c) or '').strip() for k, c in names.items()}
        p.update(number=int(p['number']), percent=num(p['percent']), units=int(num(p['units']) or 0), villas=int(num(p['villas']) or 0), **{k: p[k][:10] for k in ('start', 'due', 'completed')})
        out.append(p)
    broken['mended'] = [int(r[names['number']]) for r in mended]
    stamps = sorted({(r.get('load_timestamp') or '')[:10] for r in good} - {''}) if pulse else []
    found = re.search(r'\d{4}-\d{2}-\d{2}', Path(path).name)
    return out, next((s for s in stamps if not real_date(s)), max(stamps, default='')) or (found[0] if found else ''), [], broken


def database(path=None):
    db = sqlite3.connect(path or DB)
    db.row_factory = sqlite3.Row
    db.executescript(f'''
      create table if not exists snapshots(taken text primary key, file text, rows integer, added text);
      create table if not exists projects({', '.join(FIELDS)}, taken text, primary key(number, taken));
      create table if not exists changes(number integer, taken text, previous text, field text, old text, new text, primary key(number, taken, field));
      create table if not exists positions(number integer primary key, lon real, lat real, level text, reason text, fam text, osm text, developer text, decided_by text, updated text, looked text);
      create table if not exists runs(started text primary key, finished text, community text, result text, detail text);
      create table if not exists checks(started text, step text, name text, result text, detail text);''')
    if 'seen' not in [c[1] for c in db.execute('pragma table_info(projects)')]:
        db.execute('alter table projects add column seen text')   # when DLD last listed this record
    return db


def fill_gaps(run, db, rows, taken, mended=()):
    """The DLD web page's file leaves out some facts. The last known ones are kept. A mended row also keeps its last clean description."""
    last = {}
    for r in db.execute('select * from projects where taken < ? order by taken', (taken,)):
        last.setdefault(r['number'], {}).update({k: r[k] for k in ('project_id', 'name_ar', 'master', 'escrow', 'area', 'description') if r[k]})
    blank = 0
    for r in rows:
        old = last.get(r['number'], {})
        for k in ('project_id', 'name_ar', 'master', 'escrow', 'area')+(('description',) if r['number'] in mended else ()):
            r[k] = r[k] or old.get(k, '')
        blank += not r['master'] and not old
    run.check('intake', 'New projects name their community', not blank, f'{blank} new projects have no community yet, so they are listed by area', stop=False)


def keep_the_rest(run, db, rows, taken, last, again=False):
    """The web page's file covers only the start dates that were chosen. Every other record stays as it was, with the date it was last seen."""
    if not last:
        return rows
    mine, old = {r['number'] for r in rows}, [dict(r) for r in db.execute('select * from projects where taken=?', (last['taken'],))]
    due = {r['number'] for r in old if r['start'][:4] == taken[:4] and r['start'] <= last['taken'] and r['status'] not in ('FINISHED', 'CANCELLED')}
    run.check('intake', "The page's file covers this year's projects", len(due & mine) >= .8*len(due), f'{len(due & mine)} of {len(due)} known ones, {len(rows)} in the file')
    rest = {r['number']: dict(r, seen=r['seen'] or last['taken']) for r in old}
    if not again:
        rest.update({r['number']: dict(r) for r in db.execute('select * from projects where taken=?', (taken,))})   # an earlier file from the same day
    rest = [r for n, r in rest.items() if n not in mine]
    run.check('intake', 'This file is a partial update', True, f'{len(rows)} refreshed, {len(rest)} kept from earlier files')
    return rows+rest


def already(db, taken, size):
    """True when this date is saved with at least as many records read straight from DLD."""
    return bool(db.execute('select 1 from snapshots where taken=?', (taken,)).fetchone()) and db.execute('select count(*) from projects where taken=? and (seen is null or seen=taken)', (taken,)).fetchone()[0] >= size


def check_broken(run, broken, rows, old):
    """DLD's file can hold rows whose columns shifted. They never replace good data. Returns the last good records that stay."""
    lost, kept = broken['lost'], [old[n] for n in broken['lost'] if n in old and n not in {r['number'] for r in rows}]
    if broken['mended']:
        run.check('intake', 'Every row has its columns in place', False, f"{len(broken['mended'])} broken rows were read with certainty from both ends: {broken['mended'][:8]}", stop=False)
    run.check('intake', 'Every row can be read', not lost, f'{len(lost)} broken rows were left out: {lost[:8]}. {len(kept)} of them keep their last good record' if lost else '', stop=len(lost) > max(3, .01*len(rows)))
    return kept


def check_dates(run, rows, taken):
    today = dt.date.today().isoformat()
    run.check('intake', 'The file has a date', taken, '' if taken else 'Put the day it was downloaded in its name, for example projects-2026-12-28.csv')
    run.check('intake', 'The date of the file is a real day', real_date(taken), taken)
    run.check('intake', 'The file is not from the future', taken <= today, taken)
    bad = [r['number'] for r in rows for k in ('start', 'due', 'completed') if r[k] and not real_date(r[k])]
    run.check('intake', 'Dates can be read', not bad, bad[:5] or '')
    bad = [r['number'] for r in rows if r['completed'] > taken]
    run.check('intake', 'No project was completed after the date of the file', not bad, bad[:5] or '', stop=False)


def check_names(run, db, rows, taken):
    """An area or community that was never seen before can be new, or a sign of a broken row."""
    known = {k: {r[0] for r in db.execute(f'select distinct {k} from projects where taken < ?', (taken,))} for k in ('area', 'master')}
    new = sorted({f"{r[k]} ({r['number']})" for r in rows for k in known if r[k] and known[k] and r[k] not in known[k]})
    run.check('intake', 'Every area and community is a known one', not new, ', '.join(new[:8]), stop=False)


def intake(run, db, path, again=False):
    """Check a DLD file, save it as a dated snapshot and record what changed. again: read a saved file a second time and replace its snapshot."""
    run.step(f'1. Intake: {Path(path).name}')
    rows, taken, missing, broken = read_dld(path)
    run.check('intake', 'All needed columns are present', not missing, ', '.join(missing))
    partial = bool(rows) and not any(r['project_id'] for r in rows)   # the web page's file
    ids = [r['number'] for r in rows]
    run.check('intake', 'Each project number appears once', rows and len(ids) == len(set(ids)), f'{len(ids)} projects')
    odd = sorted({r['status'] for r in rows} - STATUSES)
    run.check('intake', 'Every status is a known one', not odd, ', '.join(odd), stop=False)
    bad = [r['number'] for r in rows if r['percent'] is not None and not 0 <= r['percent'] <= 100]
    run.check('intake', 'Reported progress is between 0 and 100', not bad, bad[:5] or '')
    check_dates(run, rows, taken)
    for r in rows:
        r['seen'] = taken
    last = db.execute('select * from snapshots where taken < ? order by taken desc limit 1', (taken,)).fetchone()
    old = {r['number']: dict(r, seen=r['seen'] or last['taken']) for r in db.execute('select * from projects where taken=?', (last['taken'],))} if last else {}
    kept = check_broken(run, broken, rows, old)
    if partial:
        fill_gaps(run, db, rows, taken, broken['mended'])
        rows = keep_the_rest(run, db, rows, taken, last, again)
    else:
        rows = rows+kept
    check_names(run, db, [r for r in rows if r['seen'] == taken], taken)
    ids = {r['number'] for r in rows}
    if last:
        run.check('intake', 'The file is complete compared with the last one', len(rows) >= .95*last['rows'], f"{len(rows)} now, {last['rows']} on {last['taken']}")
        gone = sorted((set(old) | {r[0] for r in db.execute('select number from projects where taken=?', (taken,))}) - ids)
        # DLD does drop records: 33 of 3,039 between June and November 2026.
        run.check('intake', 'No project disappeared', not gone, f'{len(gone)} missing: {gone[:8]}' if gone else '', stop=len(gone) > .02*len(old))
    if not again and already(db, taken, sum(r['seen'] == taken for r in rows)):
        run.say(f'   Snapshot {taken} is already saved.')
        return taken
    with db:   # the snapshot and its changes are saved together or not at all
        save_snapshot(db, rows, taken, Path(path).name)
        order = [r[0] for r in db.execute('select taken from snapshots order by taken')]
        found = [(a, b, compare(db, a, b)) for a, b in zip(order, order[1:]) if taken in (a, b)]
    for a, b, counts in found:
        if not again or b == taken:   # a repair rebuilds the next one too
            run.say(f'   Changes from {a} to {b}: {counts}')
    return taken


def save_snapshot(db, rows, taken, file):
    """A fuller file from the same day takes the place of the smaller one."""
    db.execute('delete from projects where taken=?', (taken,))
    db.execute('delete from snapshots where taken=?', (taken,))
    db.execute('insert into snapshots values(?,?,?,?)', (taken, file, len(rows), dt.datetime.now().isoformat(timespec='seconds')))
    db.executemany(f"insert into projects values({','.join('?'*(len(FIELDS)+2))})", [[r[k] for k in FIELDS]+[taken, r['seen']] for r in rows])


def from_page(r):
    """Only the DLD web page's file gives English project names, so they show which layout a record came from."""
    return bool(r['name_en'])


def status_change(db, was, r, before):
    """(old status, new status, date of the old one), or None.
    The web page's file never says NOT_STARTED: its ACTIVE covers both, so a move between those two is only a change when full exports show it."""
    a, b, since = was['status'], r['status'], before
    if from_page(r) and (a, b) == ('NOT_STARTED', 'ACTIVE'):
        return None
    if from_page(was) and not from_page(r) and a == 'ACTIVE' and b in ('ACTIVE', 'NOT_STARTED'):
        clear = db.execute("select status, taken from projects where number=? and taken <= ? and not (status='ACTIVE' and name_en<>'') order by taken desc limit 1", (r['number'], before)).fetchone()
        a, since = (clear['status'], clear['taken']) if clear and clear['status'] == 'NOT_STARTED' else (b, before)
    return (a, b, since) if a != b else None


def compare(db, before, after):
    """Record every field that differs between two snapshots. The caller saves the result."""
    old = {r['number']: r for r in db.execute('select * from projects where taken=?', (before,))}
    log = []
    for r in db.execute('select * from projects where taken=?', (after,)).fetchall():
        if r['number'] not in old:
            log.append((r['number'], after, before, 'new project', None, r['status']))
            continue
        was = old[r['number']]
        status = status_change(db, was, r, before)
        if status:
            log.append((r['number'], after, status[2], 'status', *status[:2]))
        for k in ('percent', 'start', 'due', 'completed')+(('units',) if from_page(was) == from_page(r) else ()):   # the two layouts count units differently
            a, b = was[k], r[k]
            if a != b and (a or b):
                log.append((r['number'], after, before, k, a, b))
    db.execute('delete from changes where taken=?', (after,))
    db.executemany('insert into changes values(?,?,?,?,?,?)', log)
    return dict(collections.Counter(x[3] for x in log))


def buildings_index(cache):
    """English names, plots and floors by project, taken once from the large DLD buildings export."""
    source = sorted(DATA.glob('buildings_*.csv'))[-1]
    small = cache/f'{source.stem}.json'
    if not small.exists():
        out = {}
        with open(source, encoding='utf-8-sig', newline='') as handle:
            for b in csv.DictReader(handle):
                if b['project_id']:
                    x = out.setdefault(b['project_id'], dict(names=[], plots=[], floors=[], types=[]))
                    for key, value in (('names', b['project_name_en'].strip()), ('plots', int(num(b['parcel_id'])) if num(b['parcel_id']) else None),
                                       ('floors', b['floors'] if b['floors'] not in ('', '0') else None), ('types', b['property_sub_type_en'])):
                        if value and value not in x[key]:
                            x[key].append(value)
        save(small, out)
    return json.loads(small.read_text(encoding='utf-8'))


# ---------------------------------------------------------------- 2. locate

COMMUNITY = "coalesce(nullif(p.master, ''), p.area)"   # DLD leaves the community blank for some projects, so their registry area is used instead


def read_reviews(db):
    """A person's decision in the review file always wins over the automatic one."""
    if not REVIEW.exists():
        return 0
    done = 0
    with open(REVIEW, encoding='utf-8-sig', newline='') as handle:
        for r in csv.DictReader(handle):
            choice = (r.get('decision') or '').strip().lower()
            if choice not in ('approve', 'move', 'photos', 'unknown'):   # photos: dated images fit the registry dates
                continue
            lon, lat = (num(r['new_lon']), num(r['new_lat'])) if choice == 'move' else (num(r['suggested_lon']), num(r['suggested_lat']))
            if choice != 'unknown' and not (lon and lat and 54.8 < lon < 55.7 and 24.6 < lat < 25.5):
                raise Stop(f"locate: the review of project {r['number']} has no usable position.")
            old = db.execute('select * from positions where number=?', (r['number'],)).fetchone()
            with db:
                db.execute('insert or replace into positions values(?,?,?,?,?,?,?,?,?,?,?)', (int(r['number']), lon if choice != 'unknown' else None, lat if choice != 'unknown' else None,
                           {'unknown': 'review', 'photos': 'photos'}.get(choice, 'person'), r.get('comment') or f'Decision: {choice}', old and old['fam'], old and old['osm'], old and old['developer'], 'person', dt.date.today().isoformat(), dt.date.today().isoformat()))
            done += 1
    return done


def write_reviews(db, taken):
    rows = db.execute(f'''select p.number, p.area, {COMMUNITY} master, x.* from positions x join projects p on p.number = x.number and p.taken = ?
                         where x.level = 'review' order by {COMMUNITY}, p.number''', (taken,)).fetchall()
    names = {r['number']: r['name_en'] or r['name_ar'] for r in db.execute('select number, name_en, name_ar from projects where taken=?', (taken,))}
    with open(REVIEW, 'w', encoding='utf-8-sig', newline='') as handle:
        w = csv.writer(handle)
        w.writerow(['number', 'name', 'community', 'why_held', 'suggested_lon', 'suggested_lat', 'map_link', 'decision', 'new_lon', 'new_lat', 'comment'])
        for r in rows:
            link = f"https://www.openstreetmap.org/?mlat={r['lat']}&mlon={r['lon']}#map=18/{r['lat']}/{r['lon']}" if r['lat'] else ''
            w.writerow([r['number'], names[r['number']], r['master'], r['reason'], r['lon'], r['lat'], link, '', '', '', ''])
    return len(rows)


def refresh_places(run, cache):
    """Open Overture places support positions. They are renewed monthly, and the old file is kept if that fails."""
    file = cache/'overture-places.parquet'
    if file.exists() and time.time()-file.stat().st_mtime < 30*86400:
        return
    r = subprocess.run([sys.executable, '-X', 'utf8', str(Path(__file__).with_name('fetch_overture.py'))], capture_output=True, text=True, encoding='utf-8')
    run.check('locate', 'Open map places were renewed', r.returncode == 0, r.stderr[-200:].strip(), stop=False)


def researched():
    """Points found by reading public pages, each with at least two sources and a second check. They still need a person's look."""
    path = DATA/'researched-positions.json'
    return {p['number']: p for p in json.loads(path.read_text(encoding='utf-8'))} if path.exists() else {}


def place(run, db, com, projects, cache):
    run.step(f"2. Locate: {com['name']}")
    try:
        found, box = locator.locate(projects, cache, f"osm-{com['slug']}")
    except ValueError as why:
        run.check('locate', 'Enough projects have a named place on the map', False, why)
    more = researched()
    for n, d in found.items():
        if n in more and (d['level'] == 'review' or more[n].get('instead')):   # 'instead' marks a researched point that is better than the automatic one
            found[n] = {**d, 'point': (more[n]['lon'], more[n]['lat']), 'level': 'sources', 'reason': '', 'fam': None, 'osm': None, 'developer': None}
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
                db.execute('insert or replace into positions values(?,?,?,?,?,?,?,?,?,?,?)', (n, p[0], p[1], d['level'], d['reason'], d['fam'], d['osm'], d['developer'], 'auto', dt.date.today().isoformat(), was['looked'] if same else None))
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


# ---------------------------------------------------------------- 3 and 4. satellite data

def fetch_satellite(run, com, box, months, cache, share=8):
    run.step(f"3. Satellite: {com['name']}")
    raw = cache/'sentinel'
    raw.mkdir(exist_ok=True)
    key = com['slug']
    boxes = cache/f'box-{key}.json'
    # Keep the first box while every point still fits, so saved months stay usable.
    if boxes.exists():
        old = json.loads(boxes.read_text())[key]
        if old[0] <= box[0]+.003 and old[1] <= box[1]+.003 and old[2] >= box[2]-.003 and old[3] >= box[3]-.003:
            box = old
        else:
            for f in raw.glob(f'{key}-s[12]-*'):
                f.unlink()   # written by this program for the old area
    save(boxes, {key: box})
    r = subprocess.run([sys.executable, '-X', 'utf8', str(Path(__file__).with_name('fetch_monthly_sentinel.py')), str(raw), key, ','.join(months), str(boxes), str(share)], capture_output=True, text=True, encoding='utf-8')
    run.check('satellite', 'The download program finished', r.returncode == 0, r.stderr[-300:])
    metas = [json.loads(f.read_text()) for f in raw.glob(f'{key}-s[12]-*.json')]
    wrong = [m['scene'] for m in metas if m['date'][:7] != m['month']]
    run.check('satellite', 'Each scene was taken in the month it stands for', not wrong, wrong[:3] or f'{len(metas)} scenes')
    orbits = {m['orbit'] for f in raw.glob(f'{key}-s1-*.json') for m in [json.loads(f.read_text())]}
    run.check('satellite', 'Radar uses one viewing angle throughout', len(orbits) == 1, f'orbit {orbits}')
    full = [m for m in months if m >= '2017-01'][:-1]
    for kind, label in (('s1', 'radar'), ('s2', 'optical')):
        have = sum((raw/f'{key}-{kind}-{m}.json').exists() for m in full)
        run.check('satellite', f'At least 85% of months have {label}', have >= .85*len(full), f'{have} of {len(full)}')
    return raw, box


def drop_shadow(sites):
    """In deep shadow a band can fall below zero, and the index then leaves its real range of -1 to 1. Such a month has no usable value."""
    count = {}
    for k, v in sites.items():
        bad = [i for i, x in enumerate(v['optical']) if x and not (-1 <= x[0] <= 1 and -1 <= x[1] <= 1)]
        for i in bad:
            v['optical'][i] = None
        if bad:
            count[k] = len(bad)
    return count


def measure(run, com, sites, raw, months, folder):
    run.step(f"4. Measure: {com['name']}")
    sig = json.loads(json.dumps(sampler.sample(sites, raw, months, folder)))
    x0, y0, x1, y1 = sig['frames'][com['slug']]['bbox']
    out = [k for k, v in sites.items() if not (x0 < v[1] < x1 and y0 < v[2] < y1)]
    run.check('measure', 'Every project is inside the satellite area', not out, out[:5] or f'{len(sites)} projects')
    thin = [k for k, v in sig['sites'].items() if sum(x is not None for x in v['radar']) < 80]
    run.check('measure', 'Every project has enough radar months', not thin, thin[:5] or '')
    # Some towers reflect strongly and steadily: Jaddaf Waterfront project 623 stays near 32 dB in 85 months, Business Bay project 41 near 25 dB.
    dropped = drop_shadow(sig['sites'])
    many = [k for k, n in dropped.items() if n > .05*len(months)]
    run.check('measure', 'Few optical months are lost to deep shadow', not many, many[:5] or f'{sum(dropped.values())} months left empty')
    odd = [k for k, v in sig['sites'].items() if any(x and not (-35 < x[0] < 40 and -45 < x[1] < 30) for x in v['radar']) or any(x and not (-1 <= x[0] <= 1 and -1 <= x[1] <= 1) for x in v['optical'])]
    run.check('measure', 'Values are physically possible', not odd, odd[:5] or '')
    return sig


# ---------------------------------------------------------------- 5. sharp photos

_local = threading.local()


def ask_esri(job):
    key, layer, (x, y) = job
    if not hasattr(_local, 's'):
        _local.s = requests.Session()
    p = dict(geometry=f'{x},{y}', geometryType='esriGeometryPoint', sr=4326, layers='all', tolerance=0, returnGeometry='false', f='json',
             mapExtent=f'{x-.015},{y-.015},{x+.015},{y+.015}', imageDisplay='512,512,96')
    for _ in range(3):
        try:
            with photos.GATE:
                answer = _local.s.get(layer+'/identify', params=p, timeout=40)
            found = [h['attributes'] for h in answer.json()['results']]
            return key, (x, y), [(a['SRC_DATE'], int(a['MinMapLevel']), int(a['MaxMapLevel']), a.get('NICE_DESC'), a.get('SRC_RES'), a.get('SRC_DESC')) for a in found if len(a.get('SRC_DATE') or '') == 8]
        except (requests.RequestException, KeyError, ValueError):
            time.sleep(1)
    return key, (x, y), None


def esri_releases(cache):
    """The list of Esri's dated releases, read once for all areas."""
    try:
        releases = requests.get(RELEASES, timeout=30).json()
        save(cache/'wayback-releases.json', releases)
    except (requests.RequestException, ValueError):
        releases = json.loads((cache/'wayback-releases.json').read_text()) if (cache/'wayback-releases.json').exists() else json.loads(sorted(DATA.glob('esri-fresh-config-*.json'))[-1].read_text(encoding='utf-8-sig'))
    return releases


def fetch_photos(run, com, sites, kinds, box, cache, releases):
    run.step(f"5. Photos: {com['name']}")
    pts = [v[1:3] for v in sites.values()]
    mid = [sorted(p[i] for p in pts)[len(pts)//2] for i in (0, 1)]
    spots = {'middle': tuple(mid)}
    for name, k in (('west', lambda p: p[0]), ('east', lambda p: -p[0]), ('south', lambda p: p[1]), ('north', lambda p: -p[1])):
        spots[name] = tuple(min(pts, key=k))
    index_file = cache/f"wayback-{com['slug']}.json"
    index = json.loads(index_file.read_text()) if index_file.exists() else {}
    for name in spots:   # keep the first sampling points, so saved answers stay usable when one project changes
        at = index.get(name, {}).get('at')
        if at and box[0] <= at[0] <= box[2] and box[1] <= at[1] <= box[3]:
            spots[name] = tuple(at)
    def fill(name, keys, again=5):
        todo = [(k, releases[k]['metadataLayerUrl'], spots[name]) for k in keys if k not in index.get(name, {}).get('rows', {}) or index[name]['at'] != list(spots[name])]
        if index.get(name, {}).get('at') != list(spots[name]):
            index[name] = dict(at=list(spots[name]), rows={})
        with cf.ThreadPoolExecutor(8) as pool:
            for i, (key, _, rows) in enumerate(pool.map(ask_esri, todo)):
                if rows is not None:
                    index[name]['rows'][key] = rows
                if i % 20 == 19:   # keep what has arrived, in case the run is interrupted
                    save(index_file, index)
        save(index_file, index)
        if again and any(k not in index[name]['rows'] for k in keys):
            time.sleep(10)   # Esri drops some answers when busy. Only the missing ones are asked again
            fill(name, keys, again-1)
    fill('middle', releases)
    release = lambda k: releases[k]['itemTitle'][-11:-1]
    slug = com['slug']
    zooms = {slug: {k: dict(release=release(k), rows=r) for k, r in index['middle']['rows'].items()}}
    photos.setup(cache/'tiles', 3600, releases, zooms)
    run.check('photos', 'Esri dates were read for nearly every release', len(zooms[slug]) >= .97*len(releases), f'{len(zooms[slug])} of {len(releases)}')
    # One date is only used if the edges of the community show the same capture date as the middle.
    used = {d['key'] for z in (17, 18) for d in photos.merged(slug, z)}
    for name in ('west', 'east', 'south', 'north'):
        fill(name, used)
    dates = lambda name, k, z: {r[0] for r in index[name]['rows'].get(k, []) if r[1] <= z <= r[2]}
    mixed = {(k, z) for k in used for z in (17, 18) if any(dates('middle', k, z) != dates(n, k, z) for n in ('west', 'east', 'south', 'north'))}
    for k, z in mixed:
        zooms[slug][k]['rows'] = [r for r in zooms[slug][k]['rows'] if not r[1] <= z <= r[2]] if (k, 35-z) in mixed else \
                                 [[r[0], max(r[1], 18) if z == 17 else r[1], min(r[2], 17) if z == 18 else r[2], *r[3:]] for r in zooms[slug][k]['rows']]
    left = len(photos.merged(slug, 18))
    run.check('photos', 'Capture dates match across the community', not mixed, f'{len(mixed)} release and zoom pairs dropped, {left} dates left', stop=False)
    run.check('photos', 'At least three dated captures remain', left >= 3, left)
    plan = [(k, slug, v[1:3], 17 if kinds[k] == 'Community' else 18) for k, v in sites.items()]
    result = photos.sheets(plan, slug, box, f'ms-thumbs-{slug}.jpg')
    run.check('photos', 'Every image tile was downloaded', bool(result))
    craft = {(k, r[0]): r[5] for k, x in index['middle']['rows'].items() for r in x if len(r) > 5}
    keyed = {release(k): k for k in releases}
    for f in result['sites'].values():
        for d in f['dates']:
            d['satellite'] = craft.get((keyed[d['release']], d['date'].replace('-', ''))) or ''
    result = json.loads(json.dumps(result))
    find = closer.finder([index[n]['rows'] for n in ('middle', 'west', 'east', 'south', 'north')])
    photos.setup(cache/'tiles', 3600, releases, zooms)   # a fresh time limit for the closer tiles
    run.check('photos', 'Every closer tile was downloaded', closer.closeups({k: (sites[k][1:3], f) for k, f in result['sites'].items()}, find))
    days = {d['date']: d for f in result['sites'].values() for d in f['dates']}
    result['wide'] = closer.overview(slug, box, [days[d] for d in sorted(days)], find)
    run.check('photos', 'The area has at least three sharp overview photos', bool(result['wide']) and len(result['wide']['dates']) >= 3, len((result['wide'] or {}).get('dates', [])), stop=False)
    # One release is stitched from strips taken on different days, so each photo gets the date Esri lists at its own project.
    points = {k: v[1:3] for k, v in sites.items()}
    big = [*((result['wide'] or {}).get('dates', [])), *result['maps'].values()]
    used = {strips.key_zoom(d['url'])[0] for f in result['sites'].values() for d in f['dates']}
    for d in result['maps'].values():
        d['key'] = keyed[d['release']]
    shapes = strips.fetch(slug, list(points.values()), used | {d['key'] for d in big}, releases, cache)
    lost = sorted(k for k, s in shapes.items() if s is None)
    run.check('photos', 'Esri gave the shapes of every photo strip', not lost, lost[:5] or f'{len(shapes)} releases', stop=False)
    changes, unclear = strips.correct(result['sites'], points, shapes)
    run.check('photos', 'Every photo has one Esri date at its project', not unclear, f'{len(changes)} dates set from the project\'s own strip, {len(unclear)} unclear', stop=False)
    for d in big:
        d['also'] = strips.others(shapes[d.pop('key')], points.values(), d['date'])
    few = [k for k, f in result['sites'].items() if len(f['dates']) < 3]
    run.check('photos', 'Every project has at least three captures', not few, few[:5] or '', stop=False)
    late = [k for k, f in result['sites'].items() if [d['date'] for d in f['dates']] != sorted({d['date'] for d in f['dates']}) or any(d['date'] > d['release'] for d in f['dates'])]
    run.check('photos', 'Photo dates are in order and never after their release', not late, late[:5] or '')
    return result


# ---------------------------------------------------------------- 3 to 5 for several areas at once

def join_in(gate, folder):
    """Runs once in every area's process: the shared Esri limit, and the waiting folder for new images."""
    photos.GATE = strips.GATE = gate
    photos.SAT = Path(folder)


def one_area(job):
    """Satellite, measure and photos for one area. Returns its results and checks instead of raising, so no area hides another's."""
    com, sites, kinds, box, past, months, cache, releases, share, started, alone = job
    run, out = Run(started, '' if alone else com['name']), dict(slug=com['slug'], stop=None)
    try:
        raw, box = fetch_satellite(run, com, box, past, cache, share)
        out['sig'] = measure(run, com, sites, raw, months, photos.SAT)
        out['pics'] = fetch_photos(run, com, sites, kinds, box, cache, releases)
    except Stop as why:
        out['stop'] = f"{com['name']}, {why}"
    except Exception as why:   # one broken area must not leave the others without an answer
        out['stop'] = f"{com['name']}: the program failed. {type(why).__name__}: {why}"
        run.checks.append((com['name'], 'The program finished', 'stop', out['stop']))
        run.say(f"   STOP  The program finished: {type(why).__name__}: {why}")
    run.close()
    run.say(f"Finished: {com['name']}   [{run.now()} s]")
    return dict(out, checks=run.checks, clock=run.clock)


def all_areas(run, jobs, together, folder):
    """Every area gets its own process. Together they make at most 12 Esri requests at a time, the same as one area alone."""
    if together == 1:
        was = photos.SAT
        photos.SAT = folder
        try:
            results = []
            for job in jobs:
                results.append(one_area(job))
                if results[-1]['stop']:
                    break
        finally:
            photos.SAT = was
    else:
        with multiprocessing.Manager() as manager, cf.ProcessPoolExecutor(together, initializer=join_in, initargs=(manager.BoundedSemaphore(12), str(folder))) as pool:
            results = list(pool.map(one_area, jobs))
    for r in results:
        run.checks += r['checks']
        run.clock += r['clock']
    failed = [r['stop'] for r in results if r['stop']]
    if failed:
        raise Stop(' '.join(failed))
    return {r['slug']: r for r in results}


def look_sheet(com, recs, pics):
    """The newest photo of every placed project with its measured circle, for one quick look by a person."""
    placed = [p for p in recs if p['point']]
    across, cell = 7, 230
    sheet = Image.new('RGB', (across*cell, -(-len(placed)//across)*(cell+22)), 'white')
    pen = ImageDraw.Draw(sheet)
    for i, p in enumerate(placed):
        f = pics['sites'][p['id']]
        n = len(f['dates'])-1
        with Image.open(photos.SAT/f['file']) as all_dates:
            x, y = n % f['columns']*512, n//f['columns']*512
            photo = all_dates.crop((x+106, y+106, x+406, y+406)).resize((225, 225))
        r = (120 if p['kind'] == 'Community' else 30)/f['span']*512*.75
        ImageDraw.Draw(photo).ellipse((112-r, 112-r, 112+r, 112+r), outline='yellow', width=2)
        x, y = i % across*cell, i//across*(cell+22)
        sheet.paste(photo, (x, y+18))
        pen.text((x+2, y+3), f"{p['number']} {p['name'][:20]} {p['status'][:6].lower()} {p['percent'] or 0:.0f}%", fill='black')
    path = SAT/f"review-{com['slug']}.jpg"
    sheet.save(path, quality=88)
    return path


# ---------------------------------------------------------------- records, build, publish

def title(name):
    if not name.isupper() and not name.islower():
        return re.sub(r'\s+', ' ', name)
    small = {'BY', 'AT', 'THE', 'OF', 'AND'}
    return ' '.join(w.lower() if i and w in small else w if re.fullmatch(r'[IVX]+|[A-Z]*\d+[A-Z\d]*', w) else w.capitalize() for i, w in enumerate(name.upper().split()))


def basics(r, x):
    """Display name and type from the registry row and the buildings export."""
    name = title(re.sub(r'\s+', ' ', ([n for n in x['names'] if re.search(r'\w', n)] or [n for n in (r['name_en'], r['name_ar'], f"Project {r['number']}") if re.search(r'\w', n or '')])[0]).strip())
    villas = 'Villa' in x['types'] or r['villas'] > 0
    kind = ('Community' if max(r['villas'], len(x['plots'])) >= 100 else 'Villas and townhouses') if villas else 'Hotel apartments' if re.search('hotel', name+' '+r['description'], re.I) else 'Apartments'
    return name, kind


EMPTY = dict(names=[], plots=[], floors=[], types=[])
SAME_PLACE = {'Palm Jabal Ali': 'Palm Jebel Ali'}   # the site already uses this spelling


def compact(data):
    return json.dumps(data, ensure_ascii=False, separators=(',', ':'))


def dubai_list(db, extra, ids, taken, folder):
    """Every project in the registry, small enough to send with the page, plus what changed between exports."""
    lists = dict(place=[], area=[], developer=[], escrow=[])
    def ref(kind, value):
        if value not in lists[kind]:
            lists[kind].append(value)
        return lists[kind].index(value)
    rows = []
    for r in db.execute('select * from projects where taken=? order by number', (taken,)):
        x = extra.get(r['project_id'] or ids.get(r['number'], ''), EMPTY)
        name, kind = basics(r, x)
        place = SAME_PLACE.get(r['master'], title(r['master'])) if r['master'] else r['area']
        rows.append([r['number'], name, r['name_ar'], kind, r['status'], r['percent'], r['start'], r['due'], r['completed'], r['units'], r['villas'], ref('place', place), ref('area', r['area']),
                     ref('developer', r['developer']), ref('escrow', r['escrow']), (x['floors'] or [None])[0], str(x['plots'][0]) if len(x['plots']) == 1 else None, re.sub(r'\s+', ' ', r['description'])[:400], r['seen'] or taken])
    changes = collections.defaultdict(list)
    for c in db.execute("select * from changes where field in ('new project', 'status', 'percent', 'start', 'due', 'completed') order by taken desc"):
        changes[c['number']].append([c['previous'], c['taken'], c['field'], c['old'], c['new']])
    data = dict(snapshot=taken, rows=rows, changes=changes, **lists)
    save(folder/'dubai-registry.json', compact(data))
    return len(rows)


def reviewed(com):
    """Details a person already checked for this community, by project number."""
    return {p['number']: p for p in json.loads((DATA/com['reviewed']).read_text(encoding='utf-8'))} if com.get('reviewed') else {}


RECHECK = "This location is approximate. The point falls inside another project's outline, so we are checking it again."
EVIDENCE = {'O': 'named in OpenStreetMap', 'F': 'point published on a project page', 'R': 'registry plot order', 'I': 'checked against dated images'}


def in_others_outline(points):
    """{project: the other project whose outline holds its point}. points: {project number: point}."""
    path = DATA/'feature-outlines.json'
    shapes = [(o['number'], o['shape']) for o in json.loads(path.read_text(encoding='utf-8'))['projects']] if path.exists() else []
    return {n: other for n, p in points.items() if p for other, shape in shapes if other != n and strips.inside(*p, [shape])}


def records(com, rows, extra, pos, taken):
    known, more = reviewed(com), researched()
    how = {'verified': 'Matched automatically. Two independent sources agree.', 'plots': 'Matched automatically. One published point, supported by the DLD plot order.', 'person': 'Reviewed by hand.',
           'sources': 'Found by reading public pages. At least two sources agree.', 'photos': 'One published point, and dated photos of it fit the registry dates.'}
    crossed = in_others_outline({n: (p['lon'], p['lat']) for n, p in pos.items() if p['level'] != 'review'})
    out = []
    for r in rows:
        x, p = extra.get(r['project_id'], EMPTY), pos[r['number']]
        ok = p['level'] != 'review'
        name, kind = basics(r, x)
        flags = []
        if r['status'] == 'ACTIVE' and r['due'] and r['due'] < (r['seen'] or taken):   # the record's own date, not today's file
            flags.append(f'The registry end date passed before the {taken[:4]} snapshot, while the project was still active.')
        if r['status'] == 'FINISHED' and r['percent'] is not None and r['percent'] < 99.5:
            flags.append('The registry marks this project finished but reports less than 100% progress. Both values are shown as supplied.')
        links = ([['OpenStreetMap object', locator_link(p['osm'])]] if ok and p['osm'] else []) + ([['Project page (fam Properties)', f"{locator.FAM}buildings/{p['fam']}"]] if ok and p['fam'] else [])
        if p['level'] == 'sources':
            links = [['Position source: '+u.split('/')[2].removeprefix('www.'), u] for u in more[r['number']]['sources']]
        out.append(dict(id=f"{com['prefix']}-{r['number']}", number=r['number'], name=name, arabic=r['name_ar'], kind=kind, status=r['status'], percent=r['percent'],
                        start=r['start'], due=r['due'], completed=r['completed'], units=r['units'], villas=r['villas'], description=r['description'], escrow=r['escrow'],
                        developerRecord=r['developer'], developer=p['developer'] if ok else None, floors=(x['floors'] or [None])[0], parcel=str(x['plots'][0]) if len(x['plots']) == 1 else None,
                        snap=r['seen'] or taken, point=[p['lon'], p['lat']] if ok else None, match={'verified': 'good', 'person': 'good', 'plots': 'good', 'photos': 'good', 'sources': 'good'}.get(p['level'], 'unconfirmed'),
                        positionText=(how[p['level']]+' This is a point, not a plot boundary.') if ok else 'Waiting for a position check. '+p['reason'],
                        area=com['name'], flags=flags, links=links))
        out[-1]['official'] = next((n for n in [*x['names'], r['name_en']] if n), '')
        k = known.get(r['number'])
        if k:
            ev = [EVIDENCE[c] for c in k['evidence']]
            out[-1].update({f: k[f] for f in ('name', 'kind', 'developer', 'floors', 'plotArea', 'plotCode', 'parcel', 'match')})
            out[-1]['flags'] = ([k['note']] if k['note'] else [])+flags
            out[-1]['links'] = [x for x in (['OpenStreetMap object', k['osm']], ['Project page (fam Properties)', k['listing']]) if x[1]]
            out[-1]['positionText'] = ('Matched using ' if k['match'] == 'good' else 'Approximate, from ')+(', '.join(ev[:-1])+' and '+ev[-1] if len(ev) > 1 else ev[0])+'. This is a point, not a plot boundary.' if k['point'] else 'Not confirmed.'
        if r['number'] in crossed:
            out[-1].update(match='approximate', positionText=RECHECK)
    return out


def keep_reviewed(db, com):
    """Positions a person checked before the pipeline existed count as a person's decision."""
    today = dt.date.today().isoformat()
    with db:
        for n, k in reviewed(com).items():
            if not db.execute("select 1 from positions where number=? and decided_by='person'", (n,)).fetchone():
                lon, lat = k['point'] or (None, None)
                db.execute('insert or replace into positions values(?,?,?,?,?,?,?,?,?,?,?)', (n, lon, lat, 'person' if k['point'] else 'review', 'Reviewed on 22 December 2026.' if k['point'] else 'No source gives a reliable position.',
                           None, None, k['developer'], 'person', today, today))


def locator_link(ref):
    return 'https://www.openstreetmap.org/'+ref


REMOVED = {'exploratory', 'verdes'}   # early study pins taken off the site on 23 December 2026: neither matched a real DLD project


def page_data(html):
    """The JSON a built page carries."""
    start = html.index('{', html.index('id="evidence"'))
    return json.JSONDecoder().raw_decode(html, start)[0]


def check_script(run, page):
    """A typing mistake in the page script leaves the site blank, so test it before publishing. Needs Node.js."""
    node = shutil.which('node')
    if not node:
        run.check('build', 'The page script was tested', False, 'Node.js is not installed', stop=False)
        return
    code = page.with_suffix('.check.js')
    for feature, text in re.findall(r'<script(?: data-feature="([^"]*)")?>(.*?)</script>', page.read_text(encoding='utf-8'), re.S):
        code.write_text(text, encoding='utf-8')
        r = subprocess.run([node, '--check', str(code)], capture_output=True, text=True, encoding='utf-8')
        run.check('build', f"The {feature+' feature' if feature else 'page'} script has no typing mistakes", r.returncode == 0, r.stderr.strip()[-200:])


def page_files(data, slugs=None):
    """Every image file the page uses, or only those of the chosen areas."""
    if slugs is not None:
        data = {**data, 'projects': [p for p in data['projects'] if p.get('community') in slugs],
                **{k: {a: v for a, v in data.get(k, {}).items() if a in slugs} for k in ('frames', 'maps', 'thumbs', 'wide')}}
    P = data['projects']
    files = {f['file'] for f in data['frames'].values()} | {m['file'] for m in data['maps'].values()} | {t['file'] for t in data.get('thumbs', {}).values()} | {p['frames']['file'] for p in P if p.get('frames')}
    return files | {p['frames']['close']['file'] for p in P if (p.get('frames') or {}).get('close')} | {d['file'] for w in data.get('wide', {}).values() for d in w['dates']}


def check_page(run, new, live, db, taken, slugs, waiting=None):
    """Read the built page back and compare it with the registry, the images and the live page."""
    data = page_data(new.read_text(encoding='utf-8'))
    P = data['projects']
    run.check('build', 'Project IDs are unique', len({p['id'] for p in P}) == len(P), f'{len(P)} projects on the page')
    reg = {r['number']: r for r in db.execute('select * from projects where taken=?', (taken,))}
    mine = [p for p in P if p.get('community') in slugs]
    wrong = [p['id'] for p in mine for k in ('status', 'percent', 'start', 'due', 'completed', 'units', 'villas') if p[k] != reg[p['number']][k]]
    run.check('build', 'Page values equal the DLD file', mine and not wrong, wrong[:5] or f'{len(mine)} projects compared')
    leak = [p['id'] for p in mine if not p['point'] and (p.get('frames') or p['id'] in data['signals'])]
    run.check('build', 'Held projects show no images or charts', not leak, leak[:5] or f"{sum(not p['point'] for p in mine)} held")
    bare = [p['id'] for p in mine if p['point'] and not (p.get('frames') and p['id'] in data['signals'])]
    run.check('build', 'Placed projects have both images and charts', not bare, bare[:5] or f"{sum(bool(p['point']) for p in mine)} placed")
    files = page_files(data)
    ours = page_files(data, slugs)
    lost = [f for f in files if not (SAT/f).is_file() and not (waiting and f in ours and (waiting/f).is_file())]
    run.check('build', 'Every image on the page exists', not lost, lost[:5] or f'{len(files)} files')
    text = new.with_name('demo-dubai.js').read_text(encoding='utf-8')
    dubai = json.loads(text[text.index('{'):].rstrip().rstrip(';'))
    run.check('build', 'Every DLD project is on the site', {r[0] for r in dubai['rows']} == set(reg), f"{len(dubai['rows'])} of {len(reg)}")
    wrong = [r[0] for r in dubai['rows'] if r[4:11] != [reg[r[0]][k] for k in ('status', 'percent', 'start', 'due', 'completed', 'units', 'villas')]]
    run.check('build', 'The Dubai list equals the DLD file', not wrong, wrong[:5] or '')
    if live.exists():
        old = {p['id']: p for p in page_data(live.read_text(encoding='utf-8'))['projects']}
        now = {p['id']: p for p in P}
        gone = [i for i in old if i not in now and i not in REMOVED]
        run.check('build', 'No project vanished from the site', not gone, gone[:5] or '')
        moved = [i for i, p in old.items() if i in now and now[i].get('community') not in slugs and any(p.get(k) != now[i].get(k) for k in ('point', 'status', 'percent', 'due'))]
        run.check('build', 'Other communities did not change', not moved, moved[:5] or '')
    return data


def shown_places(waiting, slug):
    """The points drawn on the area's last photo sheet. A location without a photo was never shown to anyone."""
    path = Path(waiting)/f'community-{slug}.json'
    if not path.exists():
        return {}
    saved = json.loads(path.read_text(encoding='utf-8'))
    photo = lambda i: (f := ((saved['photos']['sites'].get(i) or {}).get('close') or {}).get('file')) and (path.parent/'images'/f).is_file()
    return {p['number']: tuple(p['point']) for p in saved['projects'] if p['point'] and photo(p['id'])}


def sheet_code(shown):
    """A short code for the exact points on the photo sheets, so a look cannot be used for newer sheets."""
    return hashlib.sha256(json.dumps(sorted((n, *p) for n, p in shown.items())).encode()).hexdigest()[:6]


def approve(db, asked):
    """Record a person's look. It covers only the points on the photo sheet the person saw, and only while the location is still there."""
    now = {r['number']: r for r in db.execute("select * from positions where level<>'review' and looked is null")}
    fine = [n for n, p in asked.items() if n in now and p[0] and now[n]['lon'] and locator.metres(p, (now[n]['lon'], now[n]['lat'])) < 15]
    with db:
        db.executemany('update positions set looked=? where number=?', [(dt.date.today().isoformat(), n) for n in fine])
    return fine


def report(run, db, names, result, taken, held):
    stamp = run.started.strftime('%Y-%m-%d-%H%M%S')
    path = PROJECT/'Notes'/'Run Logs'/f'pipeline-run-{stamp}.md'
    if path.exists():   # two short runs in the same second
        stamp += dt.datetime.now().strftime('-%f')
        path = path.with_name(f'pipeline-run-{stamp}.md')
    lines = [f'# Pipeline run, {run.started:%d %B %Y, %H:%M}', '', f"**Result:** {result}", f"**Communities:** {', '.join(names)}", f'**DLD snapshot:** {taken}',
             f'**Positions waiting for a person:** {held} (see Data/position-review.csv)', f'**Time:** {(dt.datetime.now()-run.started).seconds/60:.1f} minutes', '', '| Step | Check | Result | Detail |', '|---|---|---|---|']
    run.close()
    lines[7:7] = ['', '**Seconds per step:** '+', '.join(f'{k} {b-a}' for k, a, b in run.clock)]
    lines += [f"| {s} | {n} | {r} | {d.replace('|', '/')} |" for s, n, r, d in run.checks]
    path.parent.mkdir(parents=True, exist_ok=True)
    save(path, '\n'.join(lines)+'\n')
    with db:
        db.execute('insert into runs values(?,?,?,?,?)', (stamp, dt.datetime.now().isoformat(timespec='seconds'), ', '.join(names), result, taken))
        db.executemany('insert into checks values(?,?,?,?,?)', [(stamp, *c) for c in run.checks])
    run.area = ''
    run.say(f'\n{result}\nReport: {path.relative_to(PROJECT)}')


def publish(run, data, slugs, waiting, cache):
    """Put the checked images, data and page in place, all or nothing."""
    images = [(waiting/'images'/f, SAT/f) for f in sorted(page_files(data, slugs))]
    pairs = [(a, b) for a, b in images if a.is_file() and not (b.is_file() and filecmp.cmp(a, b, shallow=False))]
    pairs += [(waiting/f, DATA/f) for f in [f'community-{s}.json' for s in sorted(slugs)]+['dubai-registry.json']]
    pairs += [(cache/'demo-dubai.js', PROJECT/'demo-dubai.js'), (cache/'site-new.html', PROJECT/'demo.html')]
    live, stamp = PROJECT/'demo.html', f'{run.started:%Y%m%d-%H%M%S}'
    if live.exists():
        shutil.copy2(live, cache/f'site-before-{stamp}.html')
    SAT.mkdir(parents=True, exist_ok=True)
    replace_all(pairs, cache/f'publish-{stamp}')
    return 'Published to the local site.'


def build(run, db, taken, slugs, waiting, cache):
    """Build a test copy of the site from the waiting data and check it."""
    run.step('6. Build and check the site')
    new = cache/'site-new.html'
    r = subprocess.run([sys.executable, '-X', 'utf8', str(BUILDER), '--out', str(new), '--waiting', str(waiting), '--areas', ','.join(sorted(slugs))], capture_output=True, text=True, encoding='utf-8')
    run.check('build', 'The site builder finished', r.returncode == 0, (r.stderr or r.stdout)[-300:].strip())
    check_script(run, new)
    return check_page(run, new, PROJECT/'demo.html', db, taken, slugs, waiting/'images')


def plain_ids(db):
    return {r['number']: r['project_id'] for r in db.execute("select number, project_id from projects where project_id<>'' order by taken")}


def area_rows(db, com, taken, ids):
    rows = [dict(r) for r in db.execute(f'select * from projects p where taken=? and {COMMUNITY}=? order by number', (taken, com['master']))]
    for r in rows:
        r['project_id'] = r['project_id'] or ids.get(r['number'], '')
    return rows


def positions(db, rows):
    pos = {r['number']: dict(r) for r in db.execute('select * from positions')}
    return {r['number']: pos[r['number']] for r in rows if r['number'] in pos}


def check_outlines(run, recs):
    crossed = in_others_outline({p['number']: p['point'] for p in recs})
    run.check('locate', "No point falls inside another project's outline", not crossed, 'Shown as approximate until checked: '+', '.join(f'{a} in {b}' for a, b in crossed.items()) if crossed else '', stop=False)


def update(run, db, args, chosen, cache):
    """A normal run: read the newest DLD file, renew the chosen areas and publish. Returns (result, DLD date, positions held)."""
    if args.dld:
        source = args.dld
    else:
        dated = [(found[0], p) for p in DATA.glob('projects[-_]*.csv') if (found := re.search(r'20\d\d-\d\d-\d\d', p.name))]
        run.check('intake', 'There is a dated DLD file in Data', dated, '' if dated else 'Save it as, for example, projects-2026-12-28.csv')
        source = max(dated)[1]
    run.taken = intake(run, db, source)
    if args.intake_only:
        return 'Saved as history.'
    taken = run.taken = db.execute('select max(taken) from snapshots').fetchone()[0]   # an older file only adds history
    refresh_places(run, cache)
    extra, ids = buildings_index(cache), plain_ids(db)
    n = read_reviews(db)
    hold_projects(run, db, args.hold, chosen, taken)
    asked = {k: v for c in chosen for k, v in shown_places(cache/'waiting', c['slug']).items()} if args.looked else {}
    if args.looked:
        right = bool(asked) and args.looked == sheet_code(asked)
        run.check('look', 'The code belongs to the latest photo sheets', right, '' if right else 'Look at the sheets again, then use the new code')
    if n:
        run.say(f'   {n} decisions read from the review file.')
    today = dt.date.today()
    months = [f'{y}-{m:02}' for y in range(2016, today.year+1) for m in range(1, 13)]
    past = [m for m in months if m <= f'{today:%Y-%m}']
    together = min(args.together, len(chosen))
    waiting = cache/'waiting'   # new data and images stay here until everything has passed
    (waiting/'images').mkdir(parents=True, exist_ok=True)
    SAT.mkdir(parents=True, exist_ok=True)
    jobs, details, sheets = [], {}, []
    for com in chosen:
        rows = area_rows(db, com, taken, ids)
        run.check('locate', f"DLD lists projects for {com['name']}", bool(rows), len(rows))
        keep_reviewed(db, com)
        pos, box = place(run, db, com, [to_locate(r, extra) for r in rows], cache)
        recs = details[com['slug']] = records(com, rows, extra, pos, taken)
        check_outlines(run, recs)
        kinds = {p['id']: p['kind'] for p in recs}
        sites = {p['id']: (com['slug'], *p['point'], 120 if p['kind'] == 'Community' else 30) for p in recs if p['point']}
        jobs.append((com, sites, kinds, box, past, months, cache, None, 8 if together == 1 else 5, run.started, together == 1))
    run.close()
    run.say(f'Finished: locations   [{run.now()} s]')
    releases = esri_releases(cache)
    done = all_areas(run, [(*j[:7], releases, *j[8:]) for j in jobs], together, waiting/'images')
    for com in chosen:
        recs, sig, pics = details[com['slug']], done[com['slug']]['sig'], done[com['slug']]['pics']
        was, photos.SAT = photos.SAT, waiting/'images'
        try:
            sheets.append(str(look_sheet(com, recs, pics).relative_to(PROJECT)))
        finally:
            photos.SAT = was
        data = dict(slug=com['slug'], name=com['name'], prefix=com['prefix'], intro=com.get('intro', ''), reviewed=bool(com.get('reviewed')), snapshot=taken, months=months,
                    projects=recs, signals=sig['sites'], scenes=sig['scenes'], frames=sig['frames'], photos=pics)
        save(waiting/f"community-{com['slug']}.json", compact(data))
    dubai_list(db, extra, ids, taken, waiting)
    read_reviews(db)   # decisions typed in while this run was busy must not be overwritten. They count from the next run
    run.held = write_reviews(db, taken)
    if args.looked:
        fine = approve(db, asked)
        run.check('look', 'A person looked at the new positions', True, f'{len(fine)} confirmed on this run')
    slugs = {c['slug'] for c in chosen}
    data = build(run, db, taken, slugs, waiting, cache)
    run.step('7. Publish to the local site')
    shown = {p['number'] for recs in details.values() for p in recs}
    unseen = [r[0] for r in db.execute("select x.number from positions x join projects p on p.number=x.number and p.taken=? where x.level<>'review' and x.looked is null", (taken,)) if r[0] in shown]
    code = sheet_code({k: v for c in chosen for k, v in shown_places(waiting, c['slug']).items()})
    if args.no_publish:
        return 'Checked, not published.'+(f' {len(unseen)} new positions need a look. The code for these photo sheets is {code}.' if unseen else '')
    run.check('publish', 'Every new position has been looked at once', not unseen,
              f"{len(unseen)} new. Open {', '.join(sheets)}, then run again with the same areas and --looked {code}, and --hold <numbers> for any that look wrong" if unseen else '')
    return publish(run, data, slugs, waiting, cache)


def hold_projects(run, db, text, chosen, taken):
    hold = {x.strip() for x in text.split(',') if x.strip()}
    known = {str(r[0]) for c in chosen for r in db.execute(f'select x.number from positions x join projects p on p.number=x.number and p.taken=? where {COMMUNITY}=?', (taken, c['master']))}
    run.check('look', 'Every number to hold is a project in these areas', not hold-known, ', '.join(sorted(hold-known)))
    with db:
        for x in hold:
            db.execute("update positions set level='review', decided_by='person', updated=?, reason='Held after a look at the image. The point is not clearly on this building.' where number=?",
                       (dt.date.today().isoformat(), int(x)))


def to_locate(r, extra):
    """What the matcher needs to know about one project."""
    x = extra.get(r['project_id'], EMPTY)
    return dict(number=r['number'], names=x['names'] or [n for n in [r['name_en']] if n], area=r['area'], plots=x['plots'], completed=r['completed'], large=r['villas'] >= 20)


def repair(run, db, args, chosen, cache):
    """Read the saved files of the DLD web page again, rebuild their snapshots and changes, and publish the records.
    Positions, approvals, points, photos and satellite values stay exactly as they are. Nothing is downloaded."""
    files = [(r['taken'], DATA/r['file']) for r in db.execute("select * from snapshots s where exists (select 1 from projects p where p.taken=s.taken and p.seen=s.taken and p.name_en<>'') order by taken")]
    lost = [p.name for _, p in files if not p.is_file()]
    run.check('intake', 'Every file to read again is in Data', files and not lost, ', '.join(lost) or f'{len(files)} files')
    copy = cache/f'milestone-before-repair-{run.started:%Y%m%d-%H%M%S}.db'
    with contextlib.closing(sqlite3.connect(copy)) as safe:
        db.backup(safe)
    run.say(f'   The database was copied to {copy}')
    for _, path in files:
        intake(run, db, path, again=True)
    taken = run.taken = db.execute('select max(taken) from snapshots').fetchone()[0]
    extra, ids = buildings_index(cache), plain_ids(db)
    waiting = cache/'repair'
    waiting.mkdir(exist_ok=True)
    for com in chosen:
        name = f"community-{com['slug']}.json"
        old = json.loads((DATA/name).read_text(encoding='utf-8'))
        rows = area_rows(db, com, taken, ids)
        pos = positions(db, rows)
        run.check('repair', f"{com['name']} has the same projects", {r['number'] for r in rows} == {p['number'] for p in old['projects']} == set(pos), len(rows))
        recs = records(com, rows, extra, pos, taken)
        moved = [p['number'] for p, q in zip(recs, sorted(old['projects'], key=lambda p: p['number'])) if p['point'] != q['point']]
        run.check('repair', f"{com['name']} keeps every point", not moved, moved[:5] or '')
        check_outlines(run, recs)
        save(waiting/name, compact(dict(old, snapshot=taken, projects=recs)))
    dubai_list(db, extra, ids, taken, waiting)
    slugs = {c['slug'] for c in chosen}
    data = build(run, db, taken, slugs, waiting, cache)
    run.step('7. Publish to the local site')
    return 'Checked, not published.' if args.no_publish else publish(run, data, slugs, waiting, cache)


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
    ap.add_argument('--repair', action='store_true', help='read the saved DLD web page files again and republish the records. Downloads nothing')
    args = ap.parse_args()
    cache = Path(args.cache)
    lock = only_one(cache)
    try:
        return run_once(args, cache)
    finally:
        lock.close()


def run_once(args, cache):
    chosen = [c for c in json.loads(CONFIG.read_text(encoding='utf-8')) if not args.community or c['slug'] in args.community.split(',')]
    if not chosen or args.community and len(chosen) != len(set(args.community.split(','))):
        raise SystemExit('That community is not in Data/pipeline-communities.json.')
    if args.repair and (args.community or args.dld or args.looked or args.hold or args.intake_only):
        raise SystemExit('--repair works on every area and every saved file, so use it only with --cache or --no-publish.')
    with contextlib.closing(database()) as db:
        run, code = Run(), 0
        try:
            result = (repair if args.repair else update)(run, db, args, chosen, cache)
        except Stop as why:
            result, code = f'Stopped. The live site was not changed. {why}', 1
        except Exception as why:   # a bug or a full disk must also end with a report, and with the site as it was
            traceback.print_exc()
            run.checks.append(('program', 'The program finished', 'stop', f'{type(why).__name__}: {why}'))
            result, code = f'Stopped. The live site was not changed. The program failed: {type(why).__name__}: {why}', 1
        if code or not args.intake_only:
            report(run, db, [c['name'] for c in chosen], result, run.taken, run.held)
        return code


if __name__ == '__main__':
    raise SystemExit(main())
