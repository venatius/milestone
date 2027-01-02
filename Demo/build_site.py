"""Build demo.html from the page code in Demo/site and the dated evidence files. Standard library only."""
import argparse, collections, csv, datetime, json, re, statistics, zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parent
SNAPSHOT = '2026-11-01'
EV = {'O': 'named in OpenStreetMap', 'F': 'point published on a project page', 'R': 'registry plot order', 'I': 'checked against dated images'}
STUDY = {  # id: name, kind, area, developer, registry number, radius, position text
 'village': ('Jebel Ali Village', 'Community', 'Jebel Ali Village', 'Nakheel', 2285, 150, 'A point near the central amenity. The circle covers surrounding villas.'),
 'frond': ('Palm Jebel Ali Frond F', 'Villas and townhouses', 'Palm Jebel Ali', 'Nakheel', 3354, 120, 'A point on Frond F from a public project page. A second registry project, 4128, covers 44 more plots on the same frond.'),
 'naya': ('Naya at District One', 'Apartments', 'District One', 'Nakheel', 2674, 80, 'A point from a public project page.'),
 'como': ('Como Residences', 'Apartments', 'Palm Jumeirah', 'Nakheel', 2565, 60, 'Matched to a named object in OpenStreetMap.'),
 'mall': ('Dubai Hills Mall', 'Mall', 'Dubai Hills Estate', 'Emaar', None, 120, 'Matched to a named object in OpenStreetMap.'),
}
STUDY_LINKS = {'naya': 'https://www.madena.ae/projects/naya', 'como': 'https://www.openstreetmap.org/way/656917025', 'mall': 'https://www.openstreetmap.org/way/797700047', 'frond': 'https://offplan.ae/projects/palm-jebel-ali-villas-frond-f'}
CASES = {'Palm Jebel Ali · Frond F': 'frond', 'Como Residences': 'como', 'Dubai Hills Mall': 'mall', 'Naya at District One': 'naya', 'Orchid by Azizi': 'af-1513', 'Jebel Ali Village': 'village'}
SEEN = {  # earlier team image reviews, kept from the previous demo
 'af-1513': [('2019-08-29', 'Roof visible', 'Apartment roofs are visible here and in the 2016 capture.'), ('2025-11-23', 'External works', 'Surrounding roads and landscaping are visible.')],
 'village': [('2022-09-21', 'Baseline', 'Earlier housing and the central amenity are visible.'), ('2024-01-22', 'New villas rising', 'Open work areas, a changed layout and new rows of building forms are visible.'), ('2025-11-23', 'Roofs and roads', 'Rows of roofed villas and paved roads are visible.')],
}

HERO = 'business-bay'   # the area behind the title of the start page
STORIES = [   # the walk-through on the start page: clear pictures, no late project. The dates are of the close photos, and the nearest Sentinel-2 scene is used when there are none
 dict(id='village', dates=('2022-09-21', '2025-11-23'), shows='Older housing in September 2022. A new street layout with rows of new villas in November 2025.', lesson='Here the two agree: the new villas are visible before the registry recorded the completion.',
      coarse=('Older streets in September 2022. A new street layout in November 2025.', 'The new layout is visible before the registry recorded the completion. One square of this image is 10 m wide, too coarse to show single homes.')),
 dict(id='naya', dates=('2025-03-19', '2025-11-23'), shows='Open ground in March 2025. A building rising on the same spot in November 2025.', lesson='The pictures show that building work is going on. They cannot confirm the reported percentage.',
      coarse=('Open ground in March 2025. Structures with long shadows on the same spot in November 2025.', 'The ground clearly changed. These pictures cannot confirm the reported percentage.')),
 dict(id='frond', dates=('2024-01-22', '2025-10-27'), shows='Bare sand in January 2024. Ground works along the frond in October 2025.', lesson='Early work is visible. No picture can tell you whether an end date will be met.',
      coarse=('Plain sand in January 2024. Long lines along the frond in October 2025.', 'Early work is visible. No picture can tell you whether an end date will be met.')),
]

FEATURES = {'outlines': 'Project outline', 'stages': 'Construction stage', 'forecast': 'Completion forecast', 'developers': 'Developer record', 'alerts': 'Worth checking', '3d': '3D view'}   # name: title on the project page, in page order
FOLDERS = {'3d': 'view-3d'}   # folder name when it differs


def features(project, numbers, example=False):
    """The team's features that are ready: each needs Data/feature-<name>.json and features/<folder>/page.js. Returns the data and the page scripts."""
    data, scripts = [], []
    places = [(n, t, project/'Data'/f'feature-{n}.json', project/'features'/FOLDERS.get(n, n)/'page.js') for n, t in FEATURES.items()]
    if example: places.append(('example', 'Example feature', project/'features'/'example'/'feature-example.json', project/'features'/'example'/'page.js'))
    for name, title, file, page in places:
        if not file.is_file() and not page.is_file(): continue
        if not (file.is_file() and page.is_file()):
            print(f'Not shown yet: {name}. {(page if file.is_file() else file).relative_to(project).as_posix()} is missing'); continue
        def bad(why): raise SystemExit(f'Feature {name}: {why}')
        try: got = json.loads(file.read_text(encoding='utf-8'), parse_constant=lambda x: bad(f'{x} is not allowed in {file.name}. Use null'))
        except ValueError as e: bad(f'{file.name} is not valid JSON ({e})')
        kind = 'developers' if name == 'developers' else 'projects'
        if not isinstance(got, dict) or not isinstance(got.get(kind), list): bad(f'{file.name} needs a "{kind}" list')
        try:
            if not re.fullmatch(r'\d{4}-\d\d-\d\d', got.get('made_on')): raise ValueError
            datetime.date.fromisoformat(got['made_on'])
        except (TypeError, ValueError): bad(f'{file.name} needs "made_on" as a date like 2027-01-20')
        for r in got[kind]:
            if not isinstance(r, dict): bad(f'every item in "{kind}" must be a record in curly brackets')
            ids = r.get('project_numbers') if kind == 'developers' else [r.get('number')]
            if not isinstance(ids, list) or not ids: bad('every developer needs a "project_numbers" list')
            for n in ids:
                if type(n) is not int or n not in numbers: bad(f'{n!r} is not a DLD project number. Write it as a plain number, without quotes')
        code = page.read_text(encoding='utf-8-sig')
        if re.search(r'</script|<!--', code, re.I): bad('page.js must not contain </script or <!--')
        data.append(dict(name=name, title=title, made_on=got['made_on'], records=got[kind]))
        scripts.append(f'<script data-feature="{name}">(()=>{{\n{code}\n}})()</script>')
    return data, '\n'.join(scripts)


def template():
    """The page from its parts: page.html holds the frame, the .css files the look, and the numbered .js files run in order as one script."""
    parts = {'CSS': ''.join(f.read_text(encoding='utf-8') for f in sorted((ROOT/'site').glob('*.css'))), 'JS': ''.join(f.read_text(encoding='utf-8') for f in sorted((ROOT/'site').glob('*.js')))}
    return re.sub('@@(CSS|JS)@@', lambda m: parts[m[1]], (ROOT/'site'/'page.html').read_text(encoding='utf-8'))


def load(name):
    path = PROJECT/'Data'/name
    if not path.is_file(): raise SystemExit(f'Missing input: {name}')
    return json.loads(path.read_text(encoding='utf-8'))


def rows(name):
    with open(PROJECT/'Data'/name, encoding='utf-8-sig', newline='') as h: yield from csv.DictReader(h)


def study_records():
    """The DLD records of the study sites and the size of that export. The public copy has a small saved extract instead of the raw file."""
    if (PROJECT/'Data'/'projects_2026-11-01_18-17-23_0001.csv').is_file():
        dld = list(rows('projects_2026-11-01_18-17-23_0001.csv'))
        return {int(p['project_number']): p for p in dld if p['project_number']}, len(dld)
    small = load('study-registry-2026-11-01.json')
    return {int(k): v for k, v in small['projects'].items()}, small['rows']


def number(v):
    try: return float(v)
    except (TypeError, ValueError): return None


def aligned(projects, signals, months):
    span = list(range(-12, 61)); lines = []
    for p in projects:
        if p['kind'] not in ('Apartments', 'Hotel apartments') or p['status'] != 'FINISHED' or not p['point'] or not '2018-02' <= p['start'][:7] <= '2023-12': continue
        v = [x[0] if x else None for x in signals[p['id']]['radar']]; s = months.index(p['start'][:7])
        base = [x for x in v[s-12:s] if x is not None]
        if len(base) < 8: continue
        b = statistics.mean(base); line = {}
        for k in span:
            w = [v[i] for i in (s+k-1, s+k, s+k+1) if 0 <= i < len(v) and v[i] is not None]
            if s+k < len(v) and w: line[k] = statistics.median(w)-b
        lines.append(line)
    out = dict(month=[], med=[], q1=[], q3=[], n=len(lines))
    for k in span:
        a = [l[k] for l in lines if k in l]
        if len(a) < max(6, .6*len(lines)): continue
        q = statistics.quantiles(a, n=4)
        out['month'].append(k); out['q1'].append(round(q[0], 2)); out['med'].append(round(q[1], 2)); out['q3'].append(round(q[2], 2))
    if out['n'] < 6 or 0 not in out['month']: return None   # too few finished projects to describe a pattern
    at = dict(zip(out['month'], out['med']))
    pts = [k for k in (12, 24, 36, 48) if k in at]
    out['text'] = 'Median change from the baseline: ' + ', '.join(f'{at[k]:+.1f} dB after {k//12} year{"s" if k > 12 else ""}' for k in pts) + f'. This describes {len(lines)} finished projects that started between 2018 and 2023. It is a pattern in past sites, not a test of how well radar predicts progress.'
    return out


def gather(fresh=None, areas=()):
    """Everything the page shows, from the dated evidence files. `fresh` is a folder with new data for `areas` that is not published yet."""
    files = {f.name: f for f in (PROJECT/'Data').glob('community-*.json')}   # written by run_pipeline.py
    files.update({f'community-{a}.json': fresh/f'community-{a}.json' for a in areas})
    sources = [json.loads(files[n].read_text(encoding='utf-8')) for n in sorted(files)]
    piped = any(a['slug'] == 'furjan' for a in sources)
    furjan, sig, fr, case = [] if piped else load('al-furjan-projects-2026-12-22.json'), load('monthly-signals-2026-12-22.json'), load('site-frames-2026-12-22.json'), load('construction-evidence-2026-11-14.json')
    reg, dld = study_records()
    out = []
    for p in furjan:
        p = dict(p, area='Al Furjan', study=p['number'] == 1513, box='furjan' if p['point'] else None, radius=sig['sites'][p['id']]['radius'] if p['point'] else None)
        if not p['point']: p['positionText'] = 'Not confirmed.'
        else:
            ev = [EV[c] for c in p['evidence']]
            p['positionText'] = ('Matched using ' if p['match'] == 'good' else 'Approximate, from ') + (', '.join(ev[:-1])+' and '+ev[-1] if len(ev) > 1 else ev[0]) + '. This is a point, not a plot boundary.'
        p['flags'] = [p['note']] if p['note'] else []
        if p['status'] == 'ACTIVE' and p['due'] and p['due'] < SNAPSHOT: p['flags'].append(f'The registry end date passed before the {SNAPSHOT[:4]} snapshot, while the project was still active.')
        if p['status'] == 'FINISHED' and p['percent'] is not None and p['percent'] < 99.5: p['flags'].append('The registry marks this project finished but reports less than 100% progress. Both values are shown as supplied.')
        p['links'] = [x for x in (('OpenStreetMap object', p['osm']), ('Project page (fam Properties)', p['listing'])) if x[1]]
        out.append(p)
    for sid, (name, kind, area, dev, num, radius, text) in STUDY.items():
        r = reg.get(num, {})
        x0, y0, x1, y1 = sig['frames'][sig['siteBox'][sid]]['bbox']
        point = [round((x0+x1)/2, 6), round((y0+y1)/2, 6)]
        out.append(dict(id=sid, number=num, name=name, arabic=r.get('project_name', ''), kind=kind, area=area, developer=dev, status=r.get('project_status', 'NONE'), percent=number(r.get('percent_completed')),
            start=r.get('project_start_date', '')[:10], due=r.get('project_end_date', '')[:10], completed=r.get('completion_date', '')[:10], units=int(number(r.get('no_of_units')) or 0), villas=int(number(r.get('no_of_villas')) or 0),
            description=r.get('project_description_en', '').strip(), escrow=r.get('escrow_agent_name', ''), developerRecord=r.get('developer_name', ''), study=True, box=sig['siteBox'][sid], radius=radius, point=point, match='approximate',
            positionText=text, flags=[], links=[('Position source', STUDY_LINKS[sid])] if sid in STUDY_LINKS else []))
    autos = sorted(sources, key=lambda a: a['slug'] != 'furjan')
    index = {p['id']: p for p in out}
    names, sats = {'WV01': 'WorldView-1', 'WV02': 'WorldView-2', 'WV03': 'WorldView-3', 'WV03_VNIR': 'WorldView-3', 'WV04': 'WorldView-4', 'GE01': 'GeoEye-1', 'LG01': 'WorldView Legion 1', 'LG02': 'WorldView Legion 2', 'LG04': 'WorldView Legion 4'}, load('capture-satellites-2026-12-22.json')
    for sid, f in fr['sites'].items():
        for d in f['dates']:
            codes = sats.get(('furjan' if sid.startswith('af-') else sid)+' '+d['date'], [])
            d['satellite'] = ' / '.join(dict.fromkeys(names.get(c, c) for c in codes if c))
    order, near = fr['thumbs']['order'], load('study-closeups-2026-12-23.json')
    for sid, c in near['close'].items(): fr['sites'][sid]['close'] = c
    wide = {k: v for k, v in near['wide'].items() if v}
    for p in out:
        f = fr['sites'].get(p['id']); p['frames'] = f; p['thumb'] = order.index(p['id']) if p['id'] in order else None
        p['events'] = team_review(p['id'])
    communities = [] if piped else [dict(name='Al Furjan', box='furjan', intro='A Nakheel master community. ', aligned=None)]
    if piped: fr['sites'] = {k: v for k, v in fr['sites'].items() if not k.startswith('af-')}
    months, thumbs, maps, frames, signals = sig['months'], dict(main=fr['thumbs']), dict(fr['maps']), dict(sig['frames']), dict(sig['sites'])
    areas_scenes = [sig['scenes']]
    for a in autos:
        s, ph = a['slug'], a['photos']; months = max(months, a['months'], key=len)
        for p in a['projects']:
            f = ph['sites'].get(p['id'])
            for d in (f or dict(dates=[]))['dates']: d['satellite'] = names.get(d.get('satellite'), d.get('satellite') or '')
            out.append(dict(p, community=s, study=p['id'] == 'af-1513', box=s if p['point'] else None, set=s,  radius=a['signals'][p['id']]['radius'] if p['point'] else None, frames=f,
                            thumb=ph['thumbs']['order'].index(p['id']) if f else None, events=team_review(p['id'])))
        if ph.get('wide'): wide[s] = ph['wide']
        thumbs[s] = ph['thumbs']; maps.update(ph['maps']); frames.update(a['frames']); signals.update(a['signals'])
        areas_scenes.append(a['scenes'])
        communities.append(dict(name=a['name'], box=s, intro=a.get('intro', ''), auto=not a.get('reviewed'), aligned=aligned(a['projects'], a['signals'], a['months'])))
    if (PROJECT/'Data'/'dubai-map.json').is_file(): maps['dubai'] = load('dubai-map.json')   # the overview photo under the map page
    index = {p['id']: p for p in out}
    for c in case['projects']:
        p = index[CASES[c['name']]]
        for d, t, x, s in c['events']:
            if s == 'dld': continue
            p['events'].append(dict(date=d, title=t, text=x, source=case['sources'][s][0], url=case['sources'][s][1]))
        if not p.get('completed') and c['stage']: p['summary'] = None
    for p in out:
        for k in ('evidence', 'osm', 'listing', 'note', 'masterDeveloper', 'buildings', 'plots', 'summary'): p.pop(k, None)
    out.sort(key=lambda p: (not p['study'], p['name'].lower()))
    furjan_out = [p for p in out if p['id'].startswith('af-')]
    if not piped: communities[0]['aligned'] = aligned(furjan_out, sig['sites'], sig['months'])
    signals = {k: v for k, v in signals.items() if k in index}
    pad = lambda v: v+[None]*(len(months)-len(v))   # areas last updated in different years share one time axis
    used = {p['box'] for p in out if p['box']}; frames = {k: v for k, v in frames.items() if k in used}
    data = dict(snapshot=SNAPSHOT, wide=wide, months=months, projects=out, frames=frames, thumbs=thumbs, maps=maps, communities=communities,
                signals={k: dict(radar=pad(v['radar']), optical=pad(v['optical'])) for k, v in signals.items()},
                counts=dict(dld=dld, scenes=count_scenes(areas_scenes)))
    return data


def team_review(sid):
    """What the team saw on dated images. The page adds the registry's own dates itself."""
    return [dict(date=d, title=t, text=x, source='Team image review') for d, t, x in SEEN.get(sid, [])]


def count_scenes(areas):
    """How many different satellite scenes were read, and from when. One scene covers several areas, so it is counted once by its ID."""
    found = {'s1': {}, 's2': {}}
    for boxes in areas:
        for box in boxes.values():
            for kind, months in box.items():
                for x in months.values(): found[kind][x['scene']] = x['date']
    radar, optical = found['s1'].values(), found['s2'].values()
    return dict(radar=len(radar), optical=len(optical), radarFrom=min(radar)[:7], opticalFrom=min(optical)[:7], to=max([*radar, *optical])[:7])


def slug(name):
    return re.sub(r'[^a-z0-9]+', '-', name.lower())   # the same rule as slug() in Demo/site/05-places.js


def cuts(data, photos):
    """The small pictures the site needs: [(where it is used, file name, what it is cut from)]. make_covers.py makes the files.

    The source is a whole picture, or one tile of a sheet when it has `columns`. photos=False uses only the Sentinel-2 sheets."""
    frames, maps, wide, P = data['frames'], data['maps'], data['wide'], {p['id']: p for p in data['projects']}
    def tile(sheet, file, i, width, height, date): return dict(file=file, columns=sheet['columns'], count=len(sheet['dates']), tile=i, width=width, height=height, date=date)
    def scene(box, date=None):
        f = frames[box]; near = lambda i: abs(datetime.date.fromisoformat(f['dates'][i])-datetime.date.fromisoformat(date))
        i = min(range(len(f['dates'])), key=near) if date else len(f['dates'])-1
        return tile(f, f['file'], i, f['width'], f['height'], f['dates'][i])
    def view(box):
        if not photos: return scene(box)
        if box in maps: return dict(file=maps[box]['file'], date=maps[box]['date'])
        last = wide[box]['dates'][-1]; return dict(file=last['file'], date=last['date'])
    def close(sid, date):
        if not photos: return scene(P[sid]['box'], date)
        f = P[sid]['frames']; i = [d['date'] for d in f['dates']].index(date)
        return tile(f, f['close']['file'], i, 1, 1, date)
    name, out = 'ms-cover-' if photos else 'ms-cover-s2-', []
    if HERO in frames: out.append((('hero',), name+'hero.jpg', view(HERO)))
    for c in [*data['communities'], *(dict(name=p['area'], box=p['box']) for p in P.values() if p['box'] and not p.get('community'))]:
        s = slug(c['name'])
        if c['box'] in frames and ('places', s) not in [x[0] for x in out]: out.append((('places', s), f'{name}{s}.jpg', view(c['box'])))
    for n, s in enumerate(STORIES):
        if s['id'] in P: out += [(('stories', n, k), f"{name}story-{s['id']}-{k+1}.jpg", close(s['id'], d)) for k, d in enumerate(s['dates'])]
    if photos: out += [(('thumbs', k), f'{name}thumbs-{k}.jpg', dict(file=t['file'])) for k, t in data['thumbs'].items()]
    return out


def cut_note(src, origin):
    """What a small picture was cut from. make_covers.py keeps it inside the JPEG, so an old picture is never used for a newer photo."""
    # The Sentinel-2 pictures are shared through Git, which changes file times, so those go by content.
    mark = zlib.crc32(origin.read_bytes()) if origin.name.startswith('ms-s2-') else int(origin.stat().st_mtime)
    return json.dumps([src, origin.stat().st_size, mark]).encode()


def pictures(data, photos, fresh=None):
    """Which file the page uses for each picture: the small one when it is up to date, otherwise what it would be cut from."""
    folder = PROJECT/'Images'/'Satellite'
    def made(name, src):
        new = fresh/'images'/src['file'] if fresh else None
        origin = new if new and new.is_file() else folder/src['file']
        return (folder/name).is_file() and origin.is_file() and cut_note(src, origin) in (folder/name).read_bytes()[:4096]
    found = {where: dict(file=name, date=src.get('date')) if made(name, src) else src for where, name, src in cuts(data, photos)}
    for where, x in found.items():
        if where[0] == 'thumbs' and x['file'] != data['thumbs'][where[1]]['file']: data['thumbs'][where[1]]['small'] = x['file']
    hero = dict(found[('hero',)], place=next(c['name'] for c in data['communities'] if c['box'] == HERO)) if ('hero',) in found else None
    data['pictures'] = dict(hero=hero, places={w[1]: x for w, x in found.items() if w[0] == 'places'},
                            stories=[dict(id=s['id'], **dict(zip(('shows', 'lesson'), (s['shows'], s['lesson']) if photos else s['coarse'])), pictures=[found[('stories', n, k)] for k in (0, 1)]) for n, s in enumerate(STORIES) if ('stories', n, 0) in found])
    if photos: data['covers'] = {w[-1]: x['file'] for w, x in found.items() if w[0] in ('hero', 'places') and x['file'].startswith('ms-cover-')}


def pack(data):
    """The page data in fewer bytes. unpack() in Demo/site/00-unpack.js puts it back, and test_site_pages.py compares the two."""
    def columns(name, rows, count, scale):
        if any(x is None or round(x*scale)/scale != x for r in rows if r for x in r): raise SystemExit(f'{name}: a signal value has more decimals than the page keeps')
        return [[None if r is None else round(r[k]*scale) for r in rows] for k in range(count)]
    def frames(p):
        f, out = p['frames'], []
        for d in f['dates']:
            m = re.fullmatch(r'https://livingatlas\.arcgis\.com/wayback/#active=(\d+)&mapCenter=([\d.]+)%2C([\d.]+)%2C(\d+)', d['url'])
            short = m and [m[2], m[3]] == [json.dumps(x) for x in p['point']]
            out.append([d['date'], d.get('provider'), d.get('satellite'), *([int(m[1]), int(m[4])] if short else [d['url']])])
        return {**{k: v for k, v in f.items() if k != 'zoom'}, 'dates': out}
    projects = [{k: v for k, v in dict(p, frames=frames(p) if p['frames'] else None).items() if k != 'events' or v} for p in data['projects']]
    signals = {k: dict(radar=columns(k, v['radar'], 2, 100), optical=columns(k, v['optical'], 3, 1000)) for k, v in data['signals'].items()}
    thumbs = {k: {a: b for a, b in t.items() if a != 'order'} for k, t in data['thumbs'].items()}
    return dict(data, projects=projects, signals=signals, thumbs=thumbs)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--out', default=str(PROJECT/'demo.html'))
    ap.add_argument('--waiting', help='folder with new data that is not published yet'); ap.add_argument('--areas', default='', help='areas to read from that folder')
    ap.add_argument('--no-photos', action='store_true', help='leave out the Esri photos, which may not be shared. Sentinel images, charts and the live map stay')
    ap.add_argument('--example', action='store_true', help='also show features/example, to see how a feature reaches the page'); args = ap.parse_args()
    fresh = Path(args.waiting) if args.waiting else None
    data = gather(fresh, [a for a in args.areas.split(',') if a])
    registry = ((fresh or PROJECT/'Data')/'dubai-registry.json').read_text(encoding='utf-8')
    data['features'], scripts = features(PROJECT, {r[0] for r in json.loads(registry)['rows']}, args.example)
    if args.no_photos: data.update(photos=False, wide={})
    pictures(data, not args.no_photos, fresh)
    esri = set() if args.no_photos else {*(v['file'] for x in (data['thumbs'], data['maps']) for v in x.values()), *(p['frames']['file'] for p in data['projects'] if p['frames'])}
    for name in {*(v['file'] for v in data['frames'].values()), *esri}:
        if not (PROJECT/'Images'/'Satellite'/name).is_file() and not (fresh and (fresh/'images'/name).is_file()): raise SystemExit(f'Missing image: {name}')
    html, scenes = template(), data['counts']['scenes']
    if html.count('@@DATA@@') != 1 or html.count('@@FEATURES@@') != 1: raise SystemExit('Template placeholder problem')
    text = json.dumps(pack(data), ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    fill = dict(DATA=text, FEATURES=scripts, YEARS=f"{scenes['opticalFrom'][:4]} to {scenes['to'][:4]}")
    Path(args.out).write_text(re.sub('@@(DATA|FEATURES|YEARS)@@', lambda m: fill[m[1]], html), encoding='utf-8')
    Path(args.out).with_name('demo-dubai.js').write_text('window.DUBAI='+registry+';\n', encoding='utf-8')
    print(f"Built {args.out}: {len(data['projects'])} projects with full pages, {scenes['radar']+scenes['optical']} different satellite scenes, {Path(args.out).stat().st_size/1e6:.2f} MB")


if __name__ == '__main__': main()
