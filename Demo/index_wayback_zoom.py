"""Record Esri Wayback capture dates per zoom level at one point per area (dates can differ by zoom)."""
import collections, concurrent.futures as cf, json, sys, threading, time
from pathlib import Path
import requests
PROJECT = Path(__file__).resolve().parent.parent
AREAS = {'furjan': (55.1435, 25.0265), 'village': (55.117054, 25.034937), 'verdes': (55.3758125, 25.0798125), 'mall': (55.23968, 25.1016),
         'como': (55.14543, 25.11116), 'naya': (55.287229, 25.157254), 'frond': (55.000749, 25.018663)}
OUT = PROJECT/'Data'/'wayback-zoom-index-2026-12-22.json'
L = threading.local()

def ask(job):
    area, key, rel = job
    x, y = AREAS[area]
    if not hasattr(L, 's'): L.s = requests.Session()
    p = dict(geometry=f'{x},{y}', geometryType='esriGeometryPoint', sr=4326, layers='all', tolerance=0, returnGeometry='false', f='json',
             mapExtent=f'{x-.015},{y-.015},{x+.015},{y+.015}', imageDisplay='512,512,96')
    for _ in range(3):
        try:
            r = L.s.get(rel['metadataLayerUrl']+'/identify', params=p, timeout=25).json()['results']
            return area, key, [(a['SRC_DATE'], int(a['MinMapLevel']), int(a['MaxMapLevel']), a.get('NICE_DESC'), a.get('SRC_RES')) for a in (h['attributes'] for h in r) if len(a.get('SRC_DATE', '')) == 8 and a.get('MinMapLevel','').isdigit()]
        except Exception: time.sleep(1)
    return area, key, None

def main():
    config = json.loads((PROJECT/'Data'/'esri-fresh-config-2026-11-19.json').read_text(encoding='utf-8-sig'))
    old = json.loads(OUT.read_text()) if OUT.exists() else {}
    index = json.loads((PROJECT/'Data'/'wayback-capture-index-2026-11-15.json').read_text())
    index['frond'] = json.loads((PROJECT/'Data'/'wayback-capture-index-2026-11-15-frond.json').read_text())['frond']
    wanted = {a: {f['release'] for f in index['exploratory' if a == 'furjan' else a]['captures']} for a in sys.argv[1:]}
    jobs = [(a, k, v) for a in sys.argv[1:] for k, v in config.items() if v['itemTitle'][-11:-1] in wanted[a] and k not in old.get(a, {})]
    t = time.time(); n = 0
    with cf.ThreadPoolExecutor(8) as ex:
        for area, key, rows in ex.map(ask, jobs):
            if rows is not None: old.setdefault(area, {})[key] = dict(release=config[key]['itemTitle'][-11:-1], rows=rows); n += 1; OUT.write_text(json.dumps(old, separators=(',', ':')))
    OUT.write_text(json.dumps(old, separators=(',', ':')))
    print(n, 'of', len(jobs), round(time.time()-t), 's')
    for a in sys.argv[1:]:
        z = collections.defaultdict(set)
        for v in old.get(a, {}).values():
            for d, lo, hi, *_ in v['rows']:
                for q in range(16, 20):
                    if lo <= q <= hi: z[q].add(d)
        print(a, {q: (len(s), sorted(s)) for q, s in sorted(z.items())})
main()
