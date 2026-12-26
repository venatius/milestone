"""Project outlines: write the shape of each chosen project into Data/feature-outlines.json. Shapes come from OpenStreetMap or from traced.json.

    python -X utf8 features/outlines/make.py                              refresh the shapes
    python -X utf8 features/outlines/make.py --checked Rayyan 1370 1699   record who checked which projects

Only record a check that the named person really made. If a shape changes later, its check is removed.
"""
import argparse, datetime, json, math
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
FILE = PROJECT/'Data'/'feature-outlines.json'
TRACED = Path(__file__).with_name('traced.json')   # shapes traced from a dated satellite photo, for projects nobody has mapped yet
# DLD project number: OpenStreetMap way. Each was compared with the satellite photo of 23 November 2025 before it was added.
SHAPES = {
    # Al Furjan
    1370: 498373909, 1509: 921431449, 1510: 921431450, 1511: 921431454, 1512: 921431452, 1513: 921431453,
    1534: 509407454, 1569: 921431447, 1572: 921433714, 1573: 921433713, 1574: 921433712, 1699: 921111594,
    1711: 1058610642, 1737: 921433716, 1738: 921433715, 1739: 921433711, 1749: 921111593, 1762: 921472022,
    1763: 921472028, 1783: 921111595, 1789: 921113426, 1810: 921113427, 1814: 921113429, 1822: 921113428,
    1858: 921472025, 1918: 921472024, 1985: 921472020, 2078: 921113433, 2209: 1058610639, 2276: 1353182632,
    2376: 1353185092, 2427: 1070310535, 2431: 921128597, 2491: 1147835615, 2497: 1200969812, 2546: 921790215,
    2624: 1585900745, 2748: 1353327897, 2749: 1353327898, 2936: 1058516180, 3511: 1471619861,
    # Arjan
    181: 359677330, 335: 309091420, 474: 359677599, 638: 309091416, 639: 309091413, 1442: 309091434,
    1443: 309091408, 1691: 700386487, 1715: 700386484, 2044: 1075265017, 2154: 1075265016, 2173: 723237270,
    2219: 1083776010, 2280: 1492079521, 2313: 1492079524, 2416: 1448277870, 2446: 1448277869, 2566: 1492079522,
    2651: 1491454426, 2814: 1491454428,
    # Jumeirah Village Triangle, Jaddaf Waterfront, Dubai Creek Harbour, Business Bay
    2472: 1591210814, 2991: 1571554227, 1492: 483146953, 2188: 1490454305, 2621: 1529316673, 2815: 1529540614, 3041: 1530057093,
}


def area(shape):
    """Square metres inside a shape. Good enough for one building: it treats the ground as flat."""
    lon0, lat0 = shape[0]
    east = 111320*math.cos(math.radians(lat0))
    xy = [((x-lon0)*east, (y-lat0)*110850) for x, y in shape]
    return round(abs(sum(x1*y2-x2*y1 for (x1, y1), (x2, y2) in zip(xy, xy[1:])))/2)


def fetch(ways):
    import requests
    r = requests.post('https://overpass-api.de/api/interpreter', data={'data': f"[out:json][timeout:60];way(id:{','.join(map(str, ways))});out tags geom meta;"},
                      headers={'User-Agent': 'student-map-pipeline/1.0'}, timeout=90)
    r.raise_for_status()
    return {w['id']: w for w in r.json()['elements']}


def record(number, way, old=None):
    return finish(number, [[round(p['lon'], 6), round(p['lat'], 6)] for p in way['geometry']], old, method='OpenStreetMap', drawn_by='OpenStreetMap contributors',
                  source=f"https://www.openstreetmap.org/way/{way['id']}", source_name=way['tags'].get('name:en') or way['tags'].get('name'), source_date=way['timestamp'][:10])


def traced(t, old=None):
    return finish(t['number'], t['shape'], old, method='traced', drawn_by='Team Origin, traced from an Esri satellite photo', source=t['photo'], source_name=None, source_date=t['photo_date'], certain=t['certain'])


def finish(number, shape, old, **origin):
    if len(shape) < 4 or shape[0] != shape[-1]: raise SystemExit(f'Project {number}: the shape is not closed')
    same = bool(old) and old['shape'] == shape
    return dict(number=number, shape=shape, area_m2=area(shape), **origin, checked_by=old['checked_by'] if same else None, checked_on=old['checked_on'] if same else None)


def check(records, name, numbers, today):
    """Record who looked at which outlines."""
    known = {r['number']: r for r in records}
    for n in numbers:
        if n not in known: raise SystemExit(f'Project {n} has no outline')
        known[n].update(checked_by=name, checked_on=today)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--checked', nargs='+', metavar=('NAME', 'NUMBER'), help='who checked, then the project numbers'); args = ap.parse_args()
    today = datetime.date.today().isoformat()
    saved = json.loads(FILE.read_text(encoding='utf-8')) if FILE.is_file() else dict(projects=[])
    if args.checked:
        if len(args.checked) < 2: raise SystemExit('Give the name, then at least one project number')
        records = saved['projects']; check(records, args.checked[0], map(int, args.checked[1:]), today)
    else:
        old, ways = {r['number']: r for r in saved['projects']}, fetch(SHAPES.values())
        missing = [n for n, w in SHAPES.items() if w not in ways]
        if missing: raise SystemExit(f'OpenStreetMap no longer has the shape for {missing}')
        records = [record(n, ways[w], old.get(n)) for n, w in SHAPES.items()]+[traced(t, old.get(t['number'])) for t in json.loads(TRACED.read_text(encoding='utf-8'))]
        records.sort(key=lambda r: r['number'])
        if len({r['number'] for r in records}) != len(records): raise SystemExit('A project has two outlines')
    out = dict(made_on=today, made_by='features/outlines', licence='Shapes marked OpenStreetMap are © OpenStreetMap contributors, under the Open Database Licence (ODbL). https://www.openstreetmap.org/copyright', projects=records)
    FILE.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print(len(records), 'outlines saved,', sum(bool(r['checked_by']) for r in records), 'checked by a person')


if __name__ == '__main__': main()
