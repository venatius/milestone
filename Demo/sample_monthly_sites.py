"""Sample monthly radar and optical rasters at every mapped project.

Usage: python sample_monthly_sites.py <raster folder written by fetch_monthly_sentinel.py>
Writes Data/monthly-signals-2026-12-22.json and the open-licence Sentinel-2 timeline sheets.
"""
import collections
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
from PIL import Image

PROJECT = Path(__file__).resolve().parent.parent
SITES = {'exploratory': ('furjan', 55.14615, 25.033904, 50), 'verdes': ('verdes', 55.3758125, 25.0798125, 50),
         'village': ('village', 55.117054, 25.034937, 150), 'mall': ('mall', 55.23968, 25.1016, 120),
         'como': ('como', 55.14543, 25.11116, 60), 'naya': ('naya', 55.287229, 25.157254, 80),
         'frond': ('frond', 55.000749, 25.018663, 120)}


def clean(value, digits):
    return None if not np.isfinite(value) else round(float(value), digits)


def sample(sites, raw, months, folder=PROJECT/'Images'/'Satellite'):
    """sites: {id: (box, lon, lat, radius in metres)}. Reads every site from the same area rasters."""
    RAW = Path(raw)
    by_box = collections.defaultdict(list)
    for key, (box, lon, lat, radius) in sites.items():
        by_box[box].append((key, lon, lat, radius))
    out = {key: dict(radius=v[3], radar=[None]*len(months), optical=[None]*len(months)) for key, v in sites.items()}
    scenes = collections.defaultdict(dict)
    frames = {}
    for box, members in by_box.items():
        masks = {}
        strip = []
        for i, month in enumerate(months):
            for kind in ('s1', 's2'):
                meta_path = RAW/f'{box}-{kind}-{month}.json'
                if not meta_path.exists():
                    continue
                meta = json.loads(meta_path.read_text())
                z = np.load(RAW/f'{box}-{kind}-{month}.npz')
                a, ok = z['a'], z['mask']
                h, w = ok.shape
                if not masks:
                    x0, y0, x1, y1 = meta['bbox']
                    gx = x0 + (np.arange(w)+.5)/w*(x1-x0)
                    gy = y1 - (np.arange(h)+.5)/h*(y1-y0)
                    for key, lon, lat, radius in members:
                        d = np.hypot((gx[None]-lon)*100900, (gy[:, None]-lat)*110800)
                        masks[key] = np.flatnonzero(d <= radius)
                scenes[box].setdefault(kind, {})[month] = dict(date=meta['date'], scene=meta['scene'])
                if kind == 's1':
                    good = (ok & (a[0] > 0) & (a[1] > 0)).ravel()
                    vv, vh = a[0].ravel(), a[1].ravel()
                    for key, cells in masks.items():
                        m = cells[good[cells]]
                        if len(m) >= .8*len(cells):
                            out[key]['radar'][i] = [clean((10*np.log10(vv[m])).mean(), 2), clean((10*np.log10(vh[m])).mean(), 2)]
                    continue
                offset = 1000 if float(meta['baseline'] or 0) >= 4 else 0
                b, g, r, n, s = ((a[j].astype(float)-offset)/10000 for j in range(5))
                scl = np.isin(a[5], [2, 4, 5, 6, 7]) & ok
                with np.errstate(divide='ignore', invalid='ignore'):
                    ndvi = (n-r)/(n+r)
                    bsi = (s+r-n-b)/(s+r+n+b)
                good = (scl & (n+r > 0) & (s+r+n+b > 0)).ravel()
                layers = [q.ravel() for q in (ndvi, bsi, (b+g+r)/3)]
                for key, cells in masks.items():
                    m = cells[good[cells]]
                    if len(m) >= .7*len(cells):
                        out[key]['optical'][i] = [clean(q[m].mean(), 3) for q in layers]
                rgb = np.stack([np.clip(q/.45, 0, 1)**.72*255 for q in (r, g, b)], -1).astype('u1')
                strip.append((month, meta['date'], rgb))
        if strip:
            h, w = strip[0][2].shape[:2]
            cols = 12
            sheet = Image.new('RGB', (w*cols, h*-(-len(strip)//cols)))
            for k, (_, _, rgb) in enumerate(strip):
                sheet.paste(Image.fromarray(rgb), (k % cols*w, k//cols*h))
            name = f'ms-s2-{box}.jpg'
            sheet.save(Path(folder)/name, quality=80, optimize=True)
            frames[box] = dict(file=name, width=w, height=h, columns=cols, dates=[d for _, d, _ in strip],
                               bbox=json.loads((RAW/f'{box}-s2-{strip[-1][0]}.json').read_text())['bbox'])
    return dict(generated=date.today().isoformat(), months=months, sites=out, scenes=scenes, frames=frames,
                  siteBox={k: v[0] for k, v in sites.items()},
                  source='Copernicus Sentinel-1 RTC and Sentinel-2 L2A, accessed through Microsoft Planetary Computer')


def main():
    furjan = json.loads((PROJECT/'Data'/'al-furjan-projects-2026-12-22.json').read_text(encoding='utf-8'))
    sites = dict(SITES)
    for p in furjan:
        if p['point']:
            sites[p['id']] = ('furjan', *p['point'], 120 if p['kind'] == 'Community' else 30)
    months = [f'{y}-{m:02}' for y in range(2016, 2027) for m in range(1, 13)]
    result = sample(sites, sys.argv[1], months)
    out, frames = result['sites'], result['frames']
    (PROJECT/'Data'/'monthly-signals-2026-12-22.json').write_text(json.dumps(result, separators=(',', ':')), encoding='utf-8')
    for key in list(SITES)+['af-1513', 'af-2395', 'af-2261']:
        v = out[key]
        print(key, sum(x is not None for x in v['radar']), sum(x is not None for x in v['optical']), v['radar'][-3:], v['optical'][-3:])
    print({k: (v['file'], len(v['dates'])) for k, v in frames.items()})


if __name__ == '__main__':
    main()
