"""Project outlines: copy the shape of each chosen project from OpenStreetMap into Data/feature-outlines.json.

    python -X utf8 features/outlines/make.py                              refresh the shapes
    python -X utf8 features/outlines/make.py --checked Rayyan 1370 1699   record who checked which projects

Only record a check that the named person really made. If a shape changes later, its check is removed.
"""
import argparse, datetime, json, math
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
FILE = PROJECT/'Data'/'feature-outlines.json'
# DLD project number: OpenStreetMap way. Each way carries the project's name and was compared with the satellite photo on 26 December 2026.
SHAPES = {1370: 498373909, 1699: 921111594, 3511: 1471619861,        # Al Furjan
          2472: 1591210814, 2991: 1571554227,                        # Jumeirah Village Triangle
          1492: 483146953, 2188: 1490454305,                         # Jaddaf Waterfront, Dubai Creek Harbour
          2621: 1529316673, 2815: 1529540614, 3041: 1530057093}      # Business Bay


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
    shape = [[round(p['lon'], 6), round(p['lat'], 6)] for p in way['geometry']]
    if len(shape) < 4 or shape[0] != shape[-1]: raise SystemExit(f'Project {number}: the shape is not closed')
    same = bool(old) and old['shape'] == shape
    return dict(number=number, shape=shape, area_m2=area(shape), drawn_by='OpenStreetMap contributors', source=f"https://www.openstreetmap.org/way/{way['id']}",
                source_name=way['tags'].get('name:en') or way['tags'].get('name'), source_date=way['timestamp'][:10],
                checked_by=old['checked_by'] if same else None, checked_on=old['checked_on'] if same else None)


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
        records = [record(n, ways[w], old.get(n)) for n, w in SHAPES.items()]
    out = dict(made_on=today, made_by='features/outlines', licence='Shapes are from OpenStreetMap, under the Open Database Licence (ODbL). https://www.openstreetmap.org/copyright', projects=records)
    FILE.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print(len(records), 'outlines saved,', sum(bool(r['checked_by']) for r in records), 'checked by a person')


if __name__ == '__main__': main()
