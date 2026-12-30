"""Steps 3 and 4: download the monthly satellite data of one area and measure every project in it."""
import json
import subprocess
import sys

import sample_monthly_sites as sampler
from safe_files import save

from . import common

def fetch_satellite(run, com, box, months, cache, share=8):
    run.step(f"3. Satellite: {com['name']}")
    raw = cache/'sentinel'
    raw.mkdir(exist_ok=True)
    key = com['slug']
    boxes = cache/f'box-{key}.json'
    # Keep the first box while every point still fits, so saved months stay usable.
    if boxes.exists():
        old = json.loads(boxes.read_text())[key]
        if old[0] <= box[0]+.003 and old[1] <= box[1]+.003 and old[2] >= box[2]-.003 and old[3] >= box[3]-.003:
            box = old
        else:
            for f in raw.glob(f'{key}-s[12]-*'):
                f.unlink()   # written by this program for the old area
    save(boxes, {key: box})
    r = subprocess.run([sys.executable, '-X', 'utf8', str(common.DEMO/'fetch_monthly_sentinel.py'), str(raw), key, ','.join(months),
                        str(boxes), str(share)], capture_output=True, text=True, encoding='utf-8')
    run.check('satellite', 'The download program finished', r.returncode == 0, r.stderr[-300:])
    metas = [json.loads(f.read_text()) for f in raw.glob(f'{key}-s[12]-*.json')]
    wrong = [m['scene'] for m in metas if m['date'][:7] != m['month']]
    run.check('satellite', 'Each scene was taken in the month it stands for', not wrong, wrong[:3] or f'{len(metas)} scenes')
    orbits = {m['orbit'] for f in raw.glob(f'{key}-s1-*.json') for m in [json.loads(f.read_text())]}
    run.check('satellite', 'Radar uses one viewing angle throughout', len(orbits) == 1, f'orbit {orbits}')
    full = [m for m in months if m >= '2017-01'][:-1]
    for kind, label in (('s1', 'radar'), ('s2', 'optical')):
        have = sum((raw/f'{key}-{kind}-{m}.json').exists() for m in full)
        run.check('satellite', f'At least 85% of months have {label}', have >= .85*len(full), f'{have} of {len(full)}')
    return raw, box


def drop_shadow(sites):
    """In deep shadow a band can fall below zero, and the index then leaves its real range of -1 to 1. Such a month has no usable value."""
    count = {}
    for k, v in sites.items():
        bad = [i for i, x in enumerate(v['optical']) if x and not (-1 <= x[0] <= 1 and -1 <= x[1] <= 1)]
        for i in bad:
            v['optical'][i] = None
        if bad:
            count[k] = len(bad)
    return count


def measure(run, com, sites, raw, months, folder):
    run.step(f"4. Measure: {com['name']}")
    sig = json.loads(json.dumps(sampler.sample(sites, raw, months, folder)))
    x0, y0, x1, y1 = sig['frames'][com['slug']]['bbox']
    out = [k for k, v in sites.items() if not (x0 < v[1] < x1 and y0 < v[2] < y1)]
    run.check('measure', 'Every project is inside the satellite area', not out, out[:5] or f'{len(sites)} projects')
    thin = [k for k, v in sig['sites'].items() if sum(x is not None for x in v['radar']) < 80]
    run.check('measure', 'Every project has enough radar months', not thin, thin[:5] or '')
    # Some towers reflect strongly and steadily: Jaddaf Waterfront project 623 stays near 32 dB in 85 months.
    # Business Bay project 41 stays near 25 dB.
    dropped = drop_shadow(sig['sites'])
    many = [k for k, n in dropped.items() if n > .05*len(months)]
    run.check('measure', 'Few optical months are lost to deep shadow', not many, many[:5] or f'{sum(dropped.values())} months left empty')
    odd = [k for k, v in sig['sites'].items() if any(x and not (-35 < x[0] < 40 and -45 < x[1] < 30) for x in v['radar'])
           or any(x and not (-1 <= x[0] <= 1 and -1 <= x[1] <= 1) for x in v['optical'])]
    run.check('measure', 'Values are physically possible', not odd, odd[:5] or '')
    return sig
