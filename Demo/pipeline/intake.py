"""Step 1: read a DLD file, check it, and save it as a dated snapshot with what changed."""
import collections
import csv
import datetime as dt
import json
import re
import sqlite3
from pathlib import Path

from safe_files import save

from . import common
from .common import num, real_date

FIELDS = ['number', 'project_id', 'name_ar', 'name_en', 'status', 'percent', 'start', 'due', 'completed', 'units', 'villas',
          'developer', 'master', 'area', 'escrow', 'description']
STATUSES = {'ACTIVE', 'FINISHED', 'NOT_STARTED', 'PENDING', 'CONDITIONAL_ACTIVATING', 'FRIEZED', 'CANCELLED'}
# Our name, the column in the full export (Dubai Pulse), the column in the DLD web page's file
COLUMNS = [
    ('number', 'project_number', 'PROJECT_NUMBER'),
    ('project_id', 'project_id', None),
    ('name_ar', 'project_name', None),
    ('name_en', None, 'PROJECT_EN'),
    ('status', 'project_status', 'PROJECT_STATUS'),
    ('percent', 'percent_completed', 'PERCENT_COMPLETED'),
    ('start', 'project_start_date', 'START_DATE'),
    ('due', 'project_end_date', 'END_DATE'),
    ('completed', 'completion_date', 'COMPLETION_DATE'),
    ('units', 'no_of_units', 'CNT_UNIT'),
    ('villas', 'no_of_villas', 'CNT_VILLA'),
    ('developer', 'developer_name', 'DEVELOPER_EN'),
    ('master', 'master_project_en', 'MASTER_PROJECT_EN'),
    ('area', 'area_name_en', 'AREA_EN'),
    ('escrow', 'escrow_agent_name', None),
    ('description', 'project_description_en', 'DESCRIPTION_EN'),
]
NEEDED = {'number', 'status', 'percent', 'start', 'due', 'completed', 'master', 'area'}
FREE_TEXT = 'DESCRIPTION_EN'   # the only long text in the web page's file. DLD does not escape its quotes, so it can break a row
PAGE_COUNTS = ('CNT_LAND', 'CNT_BUILDING', 'CNT_VILLA', 'CNT_UNIT')
NUMBERS = ('no_of_units', 'no_of_villas', 'percent_completed', 'PERCENT_COMPLETED', *PAGE_COUNTS)


def number_or_blank(text):
    return text.strip().lower() in ('', 'nan') or num(text) is not None


def straight(cells):
    """The columns hold the kind of value they should. A shifted row puts words where numbers belong."""
    return all(number_or_blank(cells.get(c) or '') for c in NUMBERS)


def mend(cells, head, areas):
    """Read a broken row of the web page's file from both ends, around the free text that broke it.
    None unless every other column is certain."""
    if FREE_TEXT not in head or len(cells) < len(head):
        return None
    at = head.index(FREE_TEXT)
    after = len(head)-at-1
    row = dict(zip(head[:at], cells[:at])) | dict(zip(head[at+1:], cells[-after:]))
    dates = [row['START_DATE'], row['END_DATE'], *filter(None, [row['COMPLETION_DATE']])]
    sure = (row['PROJECT_NUMBER'].isdigit() and row['PROJECT_STATUS'] in STATUSES and num(row['PERCENT_COMPLETED']) is not None
            and all(real_date(d[:10]) for d in dates) and all(row.get(c, '').isdigit() for c in PAGE_COUNTS) and row['AREA_EN'] in areas)
    return dict(row, **{FREE_TEXT: ''}) if sure else None


def read_rows(path):
    """The columns, the good rows, the rows mended with certainty, and the rows that cannot be trusted as project or line numbers."""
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
        p.update({k: p[k][:10] for k in ('start', 'due', 'completed')})
        p.update(number=int(p['number']), percent=num(p['percent']), units=int(num(p['units']) or 0), villas=int(num(p['villas']) or 0))
        out.append(p)
    broken['mended'] = [int(r[names['number']]) for r in mended]
    stamps = sorted({(r.get('load_timestamp') or '')[:10] for r in good} - {''}) if pulse else []
    found = re.search(r'\d{4}-\d{2}-\d{2}', Path(path).name)
    return out, next((s for s in stamps if not real_date(s)), max(stamps, default='')) or (found[0] if found else ''), [], broken


def database(path=None):
    db = sqlite3.connect(path or common.DB)
    db.row_factory = sqlite3.Row
    db.executescript(f'''
      create table if not exists snapshots(taken text primary key, file text, rows integer, added text);
      create table if not exists projects({', '.join(FIELDS)}, taken text, primary key(number, taken));
      create table if not exists changes(number integer, taken text, previous text, field text, old text, new text,
                                         primary key(number, taken, field));
      create table if not exists positions(number integer primary key, lon real, lat real, level text, reason text, fam text, osm text,
                                           developer text, decided_by text, updated text, looked text);
      create table if not exists runs(started text primary key, finished text, community text, result text, detail text);
      create table if not exists checks(started text, step text, name text, result text, detail text);''')
    if 'seen' not in [c[1] for c in db.execute('pragma table_info(projects)')]:
        db.execute('alter table projects add column seen text')   # when DLD last listed this record
    return db


def fill_gaps(run, db, rows, taken, mended=()):
    """The DLD web page's file leaves out some facts. The last known ones are kept. A mended row also keeps its last clean description."""
    last = {}
    for r in db.execute('select * from projects where taken < ? order by taken', (taken,)):
        last.setdefault(r['number'], {}).update({k: r[k] for k in ('project_id', 'name_ar', 'master', 'escrow', 'area', 'description')
                                                 if r[k]})
    blank = 0
    for r in rows:
        old = last.get(r['number'], {})
        for k in ('project_id', 'name_ar', 'master', 'escrow', 'area')+(('description',) if r['number'] in mended else ()):
            r[k] = r[k] or old.get(k, '')
        blank += not r['master'] and not old
    run.check('intake', 'New projects name their community', not blank,
              f'{blank} new projects have no community yet, so they are listed by area', stop=False)


def keep_the_rest(run, db, rows, taken, last, again=False):
    """The web page's file covers only the start dates that were chosen.
    Every other record stays as it was, with the date it was last seen."""
    if not last:
        return rows
    mine = {r['number'] for r in rows}
    old = [dict(r) for r in db.execute('select * from projects where taken=?', (last['taken'],))]
    ended = ('FINISHED', 'CANCELLED')
    due = {r['number'] for r in old if r['start'][:4] == taken[:4] and r['start'] <= last['taken'] and r['status'] not in ended}
    run.check('intake', "The page's file covers this year's projects", len(due & mine) >= .8*len(due),
              f'{len(due & mine)} of {len(due)} known ones, {len(rows)} in the file')
    rest = {r['number']: dict(r, seen=r['seen'] or last['taken']) for r in old}
    if not again:
        # an earlier file from the same day
        rest.update({r['number']: dict(r) for r in db.execute('select * from projects where taken=?', (taken,))})
    rest = [r for n, r in rest.items() if n not in mine]
    run.check('intake', 'This file is a partial update', True, f'{len(rows)} refreshed, {len(rest)} kept from earlier files')
    return rows+rest


def already(db, taken, size):
    """True when this date is saved with at least as many records read straight from DLD."""
    if not db.execute('select 1 from snapshots where taken=?', (taken,)).fetchone():
        return False
    fresh = db.execute('select count(*) from projects where taken=? and (seen is null or seen=taken)', (taken,)).fetchone()[0]
    return fresh >= size


def check_broken(run, broken, rows, old):
    """DLD's file can hold rows whose columns shifted. They never replace good data. Returns the last good records that stay."""
    lost, read = broken['lost'], {r['number'] for r in rows}
    kept = [old[n] for n in lost if n in old and n not in read]
    if broken['mended']:
        said = f"{len(broken['mended'])} broken rows were read with certainty from both ends: {broken['mended'][:8]}"
        run.check('intake', 'Every row has its columns in place', False, said, stop=False)
    said = f'{len(lost)} broken rows were left out: {lost[:8]}. {len(kept)} of them keep their last good record' if lost else ''
    run.check('intake', 'Every row can be read', not lost, said, stop=len(lost) > max(3, .01*len(rows)))
    return kept


def check_dates(run, rows, taken):
    today = dt.date.today().isoformat()
    run.check('intake', 'The file has a date', taken, '' if taken
              else 'Put the day it was downloaded in its name, for example projects-2026-12-28.csv')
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
    """Check a DLD file, save it as a dated snapshot and record what changed.
    again: read a saved file a second time and replace its snapshot."""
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
    old = {}
    if last:
        old = {r['number']: dict(r, seen=r['seen'] or last['taken'])
               for r in db.execute('select * from projects where taken=?', (last['taken'],))}
    kept = check_broken(run, broken, rows, old)
    if partial:
        fill_gaps(run, db, rows, taken, broken['mended'])
        rows = keep_the_rest(run, db, rows, taken, last, again)
    else:
        rows = rows+kept
    check_names(run, db, [r for r in rows if r['seen'] == taken], taken)
    ids = {r['number'] for r in rows}
    if last:
        run.check('intake', 'The file is complete compared with the last one', len(rows) >= .95*last['rows'],
                  f"{len(rows)} now, {last['rows']} on {last['taken']}")
        gone = sorted((set(old) | {r[0] for r in db.execute('select number from projects where taken=?', (taken,))}) - ids)
        # DLD does drop records: 33 of 3,039 between June and November 2026.
        run.check('intake', 'No project disappeared', not gone, f'{len(gone)} missing: {gone[:8]}' if gone else '',
                  stop=len(gone) > .02*len(old))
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
    db.executemany(f"insert into projects values({','.join('?'*(len(FIELDS)+2))})",
                   [[r[k] for k in FIELDS]+[taken, r['seen']] for r in rows])


def from_page(r):
    """Only the DLD web page's file gives English project names, so they show which layout a record came from."""
    return bool(r['name_en'])


def status_change(db, was, r, before):
    """(old status, new status, date of the old one), or None.
    The web page's file never says NOT_STARTED. Its ACTIVE covers both, so a move between those two counts only
    when full exports show it."""
    a, b, since = was['status'], r['status'], before
    if from_page(r) and (a, b) == ('NOT_STARTED', 'ACTIVE'):
        return None
    if from_page(was) and not from_page(r) and a == 'ACTIVE' and b in ('ACTIVE', 'NOT_STARTED'):
        clear = db.execute("""select status, taken from projects where number=? and taken <= ? and not (status='ACTIVE' and name_en<>'')
                              order by taken desc limit 1""", (r['number'], before)).fetchone()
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
        # the two layouts count units differently
        for k in ('percent', 'start', 'due', 'completed')+(('units',) if from_page(was) == from_page(r) else ()):
            a, b = was[k], r[k]
            if a != b and (a or b):
                log.append((r['number'], after, before, k, a, b))
    db.execute('delete from changes where taken=?', (after,))
    db.executemany('insert into changes values(?,?,?,?,?,?)', log)
    return dict(collections.Counter(x[3] for x in log))


def buildings_index(cache):
    """English names, plots and floors by project, taken once from the large DLD buildings export."""
    source = sorted(common.DATA.glob('buildings_*.csv'))[-1]
    small = cache/f'{source.stem}.json'
    if not small.exists():
        out = {}
        with open(source, encoding='utf-8-sig', newline='') as handle:
            for b in csv.DictReader(handle):
                if b['project_id']:
                    x = out.setdefault(b['project_id'], dict(names=[], plots=[], floors=[], types=[]))
                    for key, value in (('names', b['project_name_en'].strip()),
                                       ('plots', int(num(b['parcel_id'])) if num(b['parcel_id']) else None),
                                       ('floors', b['floors'] if b['floors'] not in ('', '0') else None),
                                       ('types', b['property_sub_type_en'])):
                        if value and value not in x[key]:
                            x[key].append(value)
        save(small, out)
    return json.loads(small.read_text(encoding='utf-8'))


EMPTY = dict(names=[], plots=[], floors=[], types=[])
