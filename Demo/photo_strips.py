"""The capture date of each photo at the project itself.

One Esri release is stitched from strips taken on different days, so two projects in the same area can have different dates in the same release.
This reads the strip shapes Esri publishes and gives every photo the date of the strip its project stands on.
The Monday update does this by itself. To check and correct the saved area files:

    python -X utf8 Demo/photo_strips.py            shows what differs, changes nothing
    python -X utf8 Demo/photo_strips.py --save     corrects the area files in Data/
"""
import argparse, concurrent.futures as cf, contextlib, json, time
from pathlib import Path
from urllib.parse import parse_qs, urlparse
import requests
from safe_files import only_one, save

DATA = Path(__file__).resolve().parent.parent/'Data'
CACHE = Path.home()/'.milestone-cache'
GATE = contextlib.nullcontext()   # run_pipeline.py puts the shared Esri limit here


def inside(x, y, rings):
    """Is the point inside the shape? Holes count as outside."""
    odd = False
    for ring in rings:
        for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
            if (y1 > y) != (y2 > y) and x < (x2-x1)*(y-y1)/(y2-y1)+x1: odd = not odd
    return odd


def key_zoom(url):
    """The Esri release number and zoom level in a photo's link."""
    q = parse_qs(urlparse(url).fragment)
    return q['active'][0], int(q['mapCenter'][0].split(',')[2])


def ask(layer, box, until, split=1):
    """Every strip that touches the box, or None. A box too big for Esri to answer is asked again in four parts, until the time is up."""
    shape = dict(xmin=box[0], ymin=box[1], xmax=box[2], ymax=box[3], spatialReference=dict(wkid=4326))
    p = dict(geometry=json.dumps(shape), geometryType='esriGeometryEnvelope', sr=4326, layers='all', tolerance=0, returnGeometry='true', maxAllowableOffset=.00001, f='json',
             mapExtent=','.join(map(str, box)), imageDisplay='512,512,96')
    for _ in range(2):
        if time.time() > until: return None
        try:
            with GATE: found = requests.get(layer+'/identify', params=p, timeout=max(1, min(60, until-time.time()))).json()['results']
            rows = [(h['attributes'], h['geometry']['rings']) for h in found if len(h['attributes'].get('SRC_DATE') or '') == 8]
            return [dict(date=a['SRC_DATE'], lo=a['MinMapLevel'], hi=a['MaxMapLevel'], sat=a.get('SRC_DESC'), who=a.get('NICE_DESC'), res=a.get('SRC_RES'), rings=r) for a, r in rows]
        except (requests.RequestException, KeyError, ValueError): time.sleep(2)
    if not split: return None
    x, y = (box[0]+box[2])/2, (box[1]+box[3])/2
    out = [ask(layer, b, until, split-1) for b in ([box[0], box[1], x, y], [x, box[1], box[2], y], [box[0], y, x, box[3]], [x, y, box[2], box[3]])]
    return None if None in out else [s for part in out for s in part]


def fetch(slug, points, keys, releases, cache=CACHE, seconds=240):
    """{release number: strips} covering all the points. Saved answers are reused while they still cover the area."""
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    box = [min(xs)-.003, min(ys)-.003, max(xs)+.003, max(ys)+.003]
    (Path(cache)/'strips').mkdir(parents=True, exist_ok=True)
    until = time.time()+seconds
    def one(key):
        f = Path(cache)/'strips'/f'{slug}-{key}.json'
        old = json.loads(f.read_text()) if f.exists() else None
        if old and old['box'][0] <= min(xs) and old['box'][1] <= min(ys) and old['box'][2] >= max(xs) and old['box'][3] >= max(ys): return key, old['strips']
        strips = ask(releases[key]['metadataLayerUrl'], box, until)
        if strips is not None: save(f, dict(box=box, strips=strips))
        return key, strips
    with cf.ThreadPoolExecutor(8) as pool: return dict(pool.map(one, sorted(keys)))


def at(strips, point, zoom):
    """What Esri lists at this point: {date: strip}. Usually one date. Overlapping strips give more."""
    return {s['date']: s for s in strips if int(s['lo']) <= zoom <= int(s['hi']) and inside(*point, s['rings'])}


def correct(sites, points, strips):
    """Give each photo the date at its own project. Returns (changes, unclear). An unclear photo keeps its date and is reported.
    Unclear means Esri lists no date or several there, or None when Esri did not answer for that release."""
    changes, unclear = [], []
    for sid, f in sites.items():
        for d in f['dates']:
            key, zoom = key_zoom(d['url'])
            if strips[key] is None: unclear.append((sid, d['release'], d['date'], None)); continue
            here = at(strips[key], points[sid], zoom)
            if d['date'].replace('-', '') in here and len(here) == 1: continue
            if len(here) != 1: unclear.append((sid, d['release'], d['date'], sorted(here))); continue
            (day, s), = here.items(); day = f'{day[:4]}-{day[4:6]}-{day[6:]}'
            changes.append((sid, d['release'], d['date'], day))
            d.update(date=day, provider=s['who'], resolution=s['res'], satellite=s['sat'] or '')
    return changes, unclear


def others(strips, points, date):
    """The other capture dates in one photo of a whole area, at any of its projects. None are known when Esri did not answer."""
    days = {day for p in points for day in at(strips or [], p, 17)}-{date.replace('-', '')}
    return [f'{d[:4]}-{d[4:6]}-{d[6:]}' for d in sorted(days)]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--save', action='store_true', help='correct the area files'); ap.add_argument('--seconds', type=int, default=240, help='how long to wait for Esri in each area'); ap.add_argument('--data', type=Path, default=DATA, help='folder with the area files')
    args = ap.parse_args()
    lock = only_one(CACHE) if args.save else None   # an update must not write the same files
    releases = json.loads((CACHE/'wayback-releases.json').read_text()) if (CACHE/'wayback-releases.json').exists() else \
        requests.get('https://s3-us-west-2.amazonaws.com/config.maptiles.arcgis.com/waybackconfig.json', timeout=30).json()
    total = 0
    for file in sorted(args.data.glob('community-*.json')):
        text = file.read_text(encoding='utf-8'); area = json.loads(text)
        sites, points = area['photos']['sites'], {p['id']: p['point'] for p in area['projects'] if p['point']}
        strips = fetch(area['slug'], list(points.values()), {key_zoom(d['url'])[0] for f in sites.values() for d in f['dates']}, releases, seconds=args.seconds)
        changes, unclear = correct(sites, points, strips); total += len(changes)
        print(f"{area['name']}: {len(changes)} dates differ, in {len({c[0] for c in changes})} of {len(sites)} projects. {len(unclear)} unclear.")
        for r, was, now in sorted({c[1:] for c in changes}): print(f'   release {r}: {was} should be {now}, {sum(c[1:] == (r, was, now) for c in changes)} projects')
        says = lambda days: 'Esri did not answer, so not checked' if days is None else f"Esri lists {' and '.join(days) or 'no date'}"
        kept = [(r, was, says(days)) for _, r, was, days in unclear]
        for r, was, why in sorted(set(kept)): print(f'   release {r}: {was} kept, {why}, {kept.count((r, was, why))} projects')
        wrong = [k for k, f in sites.items() if [d['date'] for d in f['dates']] != sorted({d['date'] for d in f['dates']})]
        if wrong: raise SystemExit(f'Dates out of order or repeated: {wrong[:5]}. Nothing saved for this area.')
        if args.save and changes: save(file, json.dumps(area, ensure_ascii=False, separators=(',', ':')))
    print(total, 'dates', 'corrected' if args.save else 'would change')
    if lock: lock.close()


if __name__ == '__main__': main()
