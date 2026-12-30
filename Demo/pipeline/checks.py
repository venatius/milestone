"""The checks between the built page and the DLD file, and the look by a person."""
import datetime as dt
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

import locate_projects as locator

from . import common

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
        run.check('build', f"The {feature+' feature' if feature else 'page'} script has no typing mistakes", r.returncode == 0,
                  r.stderr.strip()[-200:])


def page_files(data, slugs=None):
    """Every image file the page uses, or only those of the chosen areas."""
    if slugs is not None:
        parts = {k: {a: v for a, v in data.get(k, {}).items() if a in slugs} for k in ('frames', 'maps', 'thumbs', 'wide')}
        data = {**data, **parts, 'projects': [p for p in data['projects'] if p.get('community') in slugs]}
    P = data['projects']
    files = {x['file'] for k in ('frames', 'maps', 'thumbs') for x in data.get(k, {}).values()}
    files |= {p['frames']['file'] for p in P if p.get('frames')} | {d['file'] for w in data.get('wide', {}).values() for d in w['dates']}
    return files | {p['frames']['close']['file'] for p in P if (p.get('frames') or {}).get('close')}


def check_page(run, new, live, db, taken, slugs, waiting=None):
    """Read the built page back and compare it with the registry, the images and the live page."""
    data = page_data(new.read_text(encoding='utf-8'))
    P = data['projects']
    run.check('build', 'Project IDs are unique', len({p['id'] for p in P}) == len(P), f'{len(P)} projects on the page')
    reg = {r['number']: r for r in db.execute('select * from projects where taken=?', (taken,))}
    mine = [p for p in P if p.get('community') in slugs]
    wrong = [p['id'] for p in mine for k in ('status', 'percent', 'start', 'due', 'completed', 'units', 'villas')
             if p[k] != reg[p['number']][k]]
    run.check('build', 'Page values equal the DLD file', mine and not wrong, wrong[:5] or f'{len(mine)} projects compared')
    leak = [p['id'] for p in mine if not p['point'] and (p.get('frames') or p['id'] in data['signals'])]
    run.check('build', 'Held projects show no images or charts', not leak, leak[:5] or f"{sum(not p['point'] for p in mine)} held")
    bare = [p['id'] for p in mine if p['point'] and not (p.get('frames') and p['id'] in data['signals'])]
    run.check('build', 'Placed projects have both images and charts', not bare, bare[:5] or f"{sum(bool(p['point']) for p in mine)} placed")
    files = page_files(data)
    ours = page_files(data, slugs)
    lost = [f for f in files if not (common.SAT/f).is_file() and not (waiting and f in ours and (waiting/f).is_file())]
    run.check('build', 'Every image on the page exists', not lost, lost[:5] or f'{len(files)} files')
    text = new.with_name('demo-dubai.js').read_text(encoding='utf-8')
    dubai = json.loads(text[text.index('{'):].rstrip().rstrip(';'))
    run.check('build', 'Every DLD project is on the site', {r[0] for r in dubai['rows']} == set(reg), f"{len(dubai['rows'])} of {len(reg)}")
    wrong = [r[0] for r in dubai['rows'] if r[4:11] != [reg[r[0]][k]
                                                        for k in ('status', 'percent', 'start', 'due', 'completed', 'units', 'villas')]]
    run.check('build', 'The Dubai list equals the DLD file', not wrong, wrong[:5] or '')
    if live.exists():
        old = {p['id']: p for p in page_data(live.read_text(encoding='utf-8'))['projects']}
        now = {p['id']: p for p in P}
        gone = [i for i in old if i not in now and i not in REMOVED]
        run.check('build', 'No project vanished from the site', not gone, gone[:5] or '')
        moved = [i for i, p in old.items() if i in now and now[i].get('community') not in slugs
                 and any(p.get(k) != now[i].get(k) for k in ('point', 'status', 'percent', 'due'))]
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
