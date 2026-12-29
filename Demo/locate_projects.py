"""Suggest a map position for each DLD project and decide whether it is safe to publish without a person.

Sources: building pages on fam Properties (published coordinates and DLD area name), named
objects in OpenStreetMap, and named places in Overture Maps (open data) as a supporting source. Results are points, never plot boundaries.
"""
import collections
import html
import json
import math
import os
import re
import threading
import time
import concurrent.futures as cf

import requests

from safe_files import save

UA = {'User-Agent': 'Mozilla/5.0 (compatible; student-research)'}
FAM = 'https://famproperties.com/'
AGREE = 80      # metres: two sources closer than this support each other
CONFLICT = 150  # metres: further apart than this is a disagreement
GENERIC = {'by', 'the', 'at', 'in', 'of', 'and', 'residence', 'residences', 'residency', 'tower', 'towers', 'building',
           'bldg', 'apartment', 'apartments', 'dubai', 'project', 'developer', 'developers', 'development', 'developments',
           'properties', 'real', 'estate', 'hotel', 'serviced'}
_local = threading.local()


def metres(a, b):
    return math.hypot((a[0]-b[0])*100900, (a[1]-b[1])*110800)


def words(name):
    name = html.unescape(name or '').lower().replace('&', ' and ')
    return re.findall(r'[a-z]+|\d+', name)


def exact_key(name):
    return ''.join(w for w in words(name) if w not in ('by', 'the', 'at'))


def loose_key(name):
    kept = sorted({w for w in words(name) if w not in GENERIC})
    return ' '.join(kept) if sum(map(len, kept)) >= 4 else ''


def fetch(url, path=None, tries=3):
    if path and path.exists() and time.time()-path.stat().st_mtime < 30*86400:   # refresh monthly
        return path.read_text(encoding='utf-8')
    if not hasattr(_local, 's'):
        _local.s = requests.Session()
    for i in range(tries):
        try:
            r = _local.s.get(url, headers=UA, timeout=40)
            if r.status_code == 404:
                return ''
            r.raise_for_status()
            if path:
                save(path, r.text)
            time.sleep(.25)
            return r.text
        except requests.RequestException:
            if i == tries-1:
                raise
            time.sleep(2*(i+1))


def fam_index(cache):
    """Every building page the site lists in its own sitemap, keyed by name."""
    slugs = set()
    for part in ('projects', 'hubs', 'communities'):
        text = fetch(f'{FAM}sitemaps/{part}.xml', cache/f'sitemap-{part}.xml')
        slugs |= set(re.findall(r'https://famproperties\.com/buildings/([a-z0-9-]+)', text))
    exact, loose = collections.defaultdict(set), collections.defaultdict(set)
    for s in slugs:
        exact[exact_key(s.replace('-', ' '))].add(s)
        if loose_key(s.replace('-', ' ')):
            loose[loose_key(s.replace('-', ' '))].add(s)
    return exact, loose


def fam_page(slug, cache):
    """The few facts used from a project page. They are kept in a small file, because security software scans the large pages slowly."""
    page, small = cache/f'fam-{slug}.html', cache/f'fam-{slug}.json'
    if small.exists() and time.time()-small.stat().st_mtime < 30*86400:
        return json.loads(small.read_text(encoding='utf-8'))
    facts = read_fam(slug, fetch(f'{FAM}buildings/{slug}', page))
    if page.exists():
        save(small, facts)
        os.utime(small, (page.stat().st_atime, page.stat().st_mtime))   # both are renewed on the same day
    return facts


def read_fam(slug, text):
    geo = re.search(r'"geo":\{"@type":"GeoCoordinates","latitude":([\d.]+),"longitude":([\d.]+)\}', text)
    if not geo:
        return None
    place = re.search(r'"containedInPlace":\{"@type":"Place","name":"([^"]*)"', text)
    dev = re.search(r'"name":"Developer","value":"([^"]*)"', text)
    return dict(slug=slug, point=[float(geo[2]), float(geo[1])], developer=html.unescape(dev[1]) if dev else None,
                area=html.unescape(place[1]).replace(', Dubai', '').strip() if place else '')


def usable(text):
    """OpenStreetMap's answer, or None. A server that ran out of time still answers 'OK', with part of the map and a remark."""
    try:
        answer = json.loads(text)
    except ValueError:
        return None
    return answer['elements'] if 'elements' in answer and 'remark' not in answer else None


def ask_overpass(query, cache_file, wait=10):
    """OpenStreetMap answers are kept for a month. An incomplete one is asked again and never kept."""
    if cache_file.exists() and time.time()-cache_file.stat().st_mtime < 30*86400:
        found = usable(cache_file.read_text(encoding='utf-8'))
        if found is not None:
            return found
    for i in range(4):
        r = requests.post('https://overpass-api.de/api/interpreter', data={'data': query}, headers={'User-Agent': 'student-map-pipeline/1.0'}, timeout=90)
        found = usable(r.text) if r.ok else None
        if found is not None:
            save(cache_file, r.text)
            return found
        time.sleep(wait*(i+1))
    r.raise_for_status()
    raise ValueError('OpenStreetMap gave only part of the map. Try again later.')


def osm_names(bbox, cache_file):
    """Named buildings and sites in the box, from OpenStreetMap."""
    w, s, e, n = bbox
    area = f'({s},{w},{n},{e})'
    found = ask_overpass(f'[out:json][timeout:60];(nwr["name"]["building"]{area};nwr["name"]["landuse"]{area};nwr["name"]["place"]{area};);out center tags;', cache_file)
    exact, loose = collections.defaultdict(list), collections.defaultdict(list)
    for e in found:
        c = e.get('center') or e
        item = dict(ref=f"{e['type']}/{e['id']}", point=[c['lon'], c['lat']])
        for name in {e['tags'].get('name:en'), e['tags'].get('name'), e['tags'].get('alt_name')} - {None}:
            if exact_key(name):
                exact[exact_key(name)].append(item)
            if loose_key(name):
                loose[loose_key(name)].append(item)
    return exact, loose


def overture_names(bbox, cache):
    """Named places in the box from the open Overture Maps file, saved by fetch_overture.py."""
    exact, file = collections.defaultdict(list), cache/'overture-places.parquet'
    if file.exists():
        import duckdb
        w, s, e, n = bbox
        for i, name, lon, lat in duckdb.connect().execute(f"select id, \"name\", lon, lat from '{file.as_posix()}' where confidence >= .3 and lon between {w} and {e} and lat between {s} and {n}").fetchall():
            if exact_key(name):
                exact[exact_key(name)].append(dict(ref=i, point=[lon, lat]))
    return exact


def edge(p, line):
    """Metres from a point to the nearest part of a line."""
    best = 1e9
    xy = [((g['lon']-p[0])*100900, (g['lat']-p[1])*110800) for g in line]
    for (ax, ay), (bx, by) in zip(xy, xy[1:]):
        dx, dy = bx-ax, by-ay
        t = max(0, min(1, -(ax*dx+ay*dy)/((dx*dx+dy*dy) or 1)))
        best = min(best, math.hypot(ax+t*dx, ay+t*dy))
    return best


def inside(p, ring):
    hit = False
    for a, b in zip(ring, ring[1:]):
        if (a['lat'] > p[1]) != (b['lat'] > p[1]) and p[0] < (b['lon']-a['lon'])*(p[1]-a['lat'])/(b['lat']-a['lat'])+a['lon']:
            hit = not hit
    return hit


def ground_check(projects, out, bbox, cache_file):
    """A building cannot stand on a road or in a park, and an old finished one should be on the map."""
    w, s, e, n = bbox
    area = f'({s},{w},{n},{e})'
    ways = ask_overpass(f'[out:json][timeout:60];(way["highway"~"^(motorway|trunk|primary|secondary|tertiary|residential|unclassified|living_street)(_link)?$"]{area};'
                        f'way["leisure"~"^(park|pitch|garden|playground)$"]{area};way["building"]{area};);out tags geom;', cache_file)
    roads, parks, builds = ([x['geometry'] for x in ways if k in x['tags']] for k in ('highway', 'leisure', 'building'))
    for p in projects:
        d = out[p['number']]
        if d['level'] == 'review' or p.get('large'):
            continue
        at = d['point']
        if min((edge(at, g) for g in roads), default=999) < 10:
            d.update(level='review', reason='The suggested point is on a road.')
        elif any(inside(at, g) for g in parks):
            d.update(level='review', reason='The suggested point is in a park or sports pitch.')
        elif p.get('completed') and p['completed'] < f'{time.gmtime().tm_year-3}-01-01' and len(builds) > 100 and not any(inside(at, g) or edge(at, g) < 20 for g in builds):
            d.update(level='review', reason='The project finished years ago, but no mapped building is within 20 metres.')


def one_place(items):
    """A name is usable only if everything carrying it sits together."""
    if not items:
        return None
    first = items[0]
    return first if all(metres(first['point'], x['point']) <= AGREE for x in items) else None


def norm_area(s):
    return re.sub(r'[^a-z0-9]', '', (s or '').lower())


def plot_check(projects, out, near=4, radius=350):
    """DLD numbers neighbouring plots in sequence, so a right point sits near the plots numbered next to it."""
    plot = {p['number']: p['plots'] for p in projects if p.get('plots')}
    known = [(x, n) for n, xs in plot.items() for x in xs if out[n]['point'] and out[n]['level'] in ('verified', 'single')]
    for n, xs in plot.items():
        d = out[n]
        if d['level'] != 'single' or not d['point']:
            continue
        others = sorted((min(abs(x-y) for y in xs), m) for x, m in known if m != n)
        seen, close = [], []
        for step, m in others:
            if m not in seen and step <= 40:
                seen.append(m)
            if len(seen) == near:
                break
        close = [m for m in seen if metres(d['point'], out[m]['point']) <= radius]
        d['neighbours'] = [len(close), len(seen)]
    # Decide after every point has been compared, so the order of projects does not matter.
    for d in out.values():
        if d['level'] == 'single':
            hit, seen = d.get('neighbours', (0, 0))
            if hit >= 2:
                d.update(level='plots', reason=f'One source, and {hit} of {seen} neighbouring DLD plots sit nearby.')
            else:
                d.update(level='review', reason='Only one source, and the DLD plot order does not support it.')


def locate(projects, cache, overpass_name):
    """projects: dicts with number, names, area. Returns {number: decision}."""
    fx, fl = fam_index(cache)
    want = {}
    for p in projects:
        ex = set().union(*(fx.get(exact_key(n), set()) for n in p['names'] if exact_key(n)), set())
        lo = set().union(*(fl.get(loose_key(n), set()) for n in p['names'] if loose_key(n)), set()) - ex
        want[p['number']] = (ex, lo)
    slugs = sorted(set().union(*(a | b for a, b in want.values()), set()))
    with cf.ThreadPoolExecutor(4) as pool:
        pages = dict(zip(slugs, pool.map(lambda s: fam_page(s, cache), slugs)))
    fam = {}
    # The two sites spell some areas differently, so learn the usual pairing from the exact name matches.
    pairs = collections.defaultdict(collections.Counter)
    for p in projects:
        for s in want[p['number']][0]:
            if pages[s]:
                pairs[p['area']][norm_area(pages[s]['area'])] += 1
    allowed = {a: {norm_area(a)} | {k for k, n in c.items() if n >= 5 and n >= .4*sum(c.values())} for a, c in pairs.items()}
    for p in projects:
        same = lambda s: pages[s] and norm_area(pages[s]['area']) in allowed.get(p['area'], {norm_area(p['area'])})
        ex, lo = ([pages[s] for s in sorted(group) if same(s)] for group in want[p['number']])
        fam[p['number']] = (one_place(ex), one_place(lo) if not ex else None, bool(want[p['number']][0]) and not ex)
    pts = [f[0]['point'] for f in fam.values() if f[0]]
    if len(pts) < 5:
        raise ValueError(f'Only {len(pts)} exact name matches. Too few to outline this community.')
    xs, ys = sorted(p[0] for p in pts), sorted(p[1] for p in pts)
    mid = [xs[len(xs)//2], ys[len(ys)//2]]
    spread = sorted(metres(mid, p) for p in pts)
    reach = max(600, 1.6*spread[int(.9*(len(spread)-1))])   # stops one bad point stretching the area
    core = [p for p in pts if metres(mid, p) <= reach]
    pad = .004
    bbox = [min(p[0] for p in core)-pad, min(p[1] for p in core)-pad, max(p[0] for p in core)+pad, max(p[1] for p in core)+pad]
    ox, ol = osm_names(bbox, cache/f'{overpass_name}.json')
    vx = overture_names(bbox, cache)
    out = {}
    for p in projects:
        fe, fo, elsewhere = fam[p['number']]
        oe = one_place([i for n in p['names'] for i in ox.get(exact_key(n), [])])
        oo = one_place([i for n in p['names'] for i in ol.get(loose_key(n), [])]) if loose_key(p['names'][0] if p['names'] else '') else None
        f, o = fe or fo, oe or oo
        v = one_place([i for n in p['names'] for i in vx.get(exact_key(n), [])])
        near = lambda x: bool(v and x) and metres(v['point'], x['point']) <= AGREE
        backed = 'OpenStreetMap' if near(oe) else 'the project page' if near(fe) else None   # an exact name in both
        d = dict(fam=f and f['slug'], osm=o and o['ref'], developer=f and f['developer'], checks=[])
        gap = metres(f['point'], o['point']) if f and o else None
        d['gap'] = None if gap is None else round(gap)
        point = (o if oe and gap is not None and gap <= AGREE else f or o or {}).get('point')
        d['point'] = point and [round(point[0], 6), round(point[1], 6)]
        if not point:
            d.update(level='review', reason='A page has this name, but in a different DLD area.' if elsewhere else 'No source gives a position for this name.')
        elif not bbox[0] <= point[0] <= bbox[2] or not bbox[1] <= point[1] <= bbox[3]:
            d.update(level='review', reason='The suggested point is outside the community.')
        elif backed and (gap is None or gap > AGREE):
            at = (oe if near(oe) else fe)['point']
            d['point'] = [round(at[0], 6), round(at[1], 6)]
            d.update(level='verified', reason=f"Overture Maps and {backed} agree within {max(metres(v['point'], at), 1):.0f} metres.")
        elif gap is not None and gap > AGREE:
            d.update(level='review', reason=f'The two sources are {gap:.0f} metres apart.')
        elif gap is not None:
            d.update(level='verified', reason=f'Two sources agree within {max(gap, 1):.0f} metres.')
        elif fe:
            d.update(level='single', reason='Exact name and DLD area match on one source.')
        else:
            d.update(level='review', reason='Only a partial name match, or OpenStreetMap alone.')
        out[p['number']] = d
    plot_check(projects, out)
    ground_check(projects, out, bbox, cache/f'ground-{overpass_name}.json')
    # Two different projects cannot share one published point.
    placed = [n for n, d in out.items() if d['point'] and d['level'] != 'review']
    for i, a in enumerate(placed):
        for b in placed[i+1:]:
            if metres(out[a]['point'], out[b]['point']) < 12:
                for n, m in ((a, b), (b, a)):
                    out[n].update(level='review', reason=f'Shares its point with project {m}.')
    return out, bbox
