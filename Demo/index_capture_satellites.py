"""Record which satellite took each high-resolution capture, from Esri's own metadata (SRC_DESC)."""
import concurrent.futures as cf, json, re, time
from pathlib import Path
from urllib.parse import parse_qs, urlparse
import requests
DATA = Path(__file__).resolve().parent.parent/'Data'
OUT = DATA/'capture-satellites-2026-12-22.json'
config = json.loads((DATA/'esri-fresh-config-2026-11-19.json').read_text(encoding='utf-8-sig'))
done = json.loads(OUT.read_text()) if OUT.exists() else {}
jobs = {}
for sid, site in json.loads((DATA/'site-frames-2026-12-22.json').read_text())['sites'].items():
    for d in site['dates']:
        q = parse_qs(urlparse(d['url']).fragment)
        jobs.setdefault(('furjan' if sid.startswith('af-') or sid == 'exploratory' else sid)+' '+d['date'], (q['active'][0], *map(float, q['mapCenter'][0].split(',')[:2])))

def ask(item):
    name, (key, x, y) = item
    p = dict(geometry=f'{x},{y}', geometryType='esriGeometryPoint', sr=4326, layers='all', tolerance=0, returnGeometry='false', f='json',
             mapExtent=f'{x-.015},{y-.015},{x+.015},{y+.015}', imageDisplay='512,512,96')
    for _ in range(3):
        try:
            rows = [r['attributes'] for r in requests.get(config[key]['metadataLayerUrl']+'/identify', params=p, timeout=25).json()['results']]
            return name, sorted({r.get('SRC_DESC', '') for r in rows if r.get('SRC_DATE') == name.split()[1].replace('-', '')})
        except Exception: time.sleep(1)
    return name, None

with cf.ThreadPoolExecutor(8) as ex:
    for name, codes in ex.map(ask, [j for j in jobs.items() if j[0] not in done]):
        if codes is not None: done[name] = codes; OUT.write_text(json.dumps(done, indent=0, sort_keys=True))
print(len(done), 'of', len(jobs)); print({n: c for n, c in done.items() if n.startswith('furjan') or len(c) != 1}); print(sorted({c for v in done.values() for c in v}))
