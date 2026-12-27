"""Compare two people's labels and list every difference. It never chooses between them.

    python -X utf8 features/stages/compare.py features/stages/labels-rayyan.json features/stages/labels-aayush.json

Differences go to labels-differences.json. Talk about each one and write the agreed stage in "settled". Then run the same
command again. When nothing is left to settle, it writes labels-agreed.json.
"""
import sys
from collections import Counter

import labels, settings as cfg, sites


def agreement(pairs):
    """(share the same, Cohen's kappa). Kappa is 1 for full agreement and 0 for what chance alone would give. None when it has no meaning."""
    n = len(pairs)
    if not n: return None, None
    same = sum(a == b for a, b in pairs)/n; left, right = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    chance = sum(left[s]*right[s] for s in left)/n**2
    return same, None if chance == 1 else (same-chance)/(1-chance)


def differences(a, b, names, before=()):
    """One row for each photo with two stages. A stage people already settled is kept only while both labels are unchanged."""
    settled = {(labels.key(r), r[names[0]], r[names[1]]): r['settled'] for r in before if set(names) <= set(r)}
    rows = []
    for k in a:
        if k in b and a[k]['stage'] != b[k]['stage']:
            one, two = a[k]['stage'], b[k]['stage']
            rows.append(dict(number=k[0], photo_date=k[1], release=k[2], **{names[0]: one, names[1]: two}, settled=settled.get((k, one, two))))
    return rows


def agreed(a, b, rows):
    """The final labels, or None while a difference is not settled."""
    chosen = {labels.key(r): r['settled'] for r in rows}
    if None in chosen.values(): return None
    out = []
    for k in a:
        if k not in b: continue
        stage = chosen.get(k, a[k]['stage']); one, two = a[k]['sign_of_work'], b[k]['sign_of_work']
        out.append(dict(number=k[0], photo_date=k[1], release=k[2], stage=stage, sign_of_work=one if stage == labels.BARE and one == two else None))
    return dict(name='agreed', definitions=cfg.DEFINITIONS, labels=out)


def main():
    if len(sys.argv) != 3: raise SystemExit(__doc__)
    listed = sites.read(sites.PROJECT_LIST)['projects']; files = [sites.read(p) if sites.Path(p).is_file() else {} for p in sys.argv[1:]]
    a, b = (labels.load(p, listed) for p in sys.argv[1:]); names = [f['name'] for f in files]
    if names[0] == names[1] or not set(names) <= set(cfg.LABELLERS): raise SystemExit('Give one file from each person')
    both = [k for k in a if k in b]
    if not both: raise SystemExit('The two files have no photo in common')
    share, kappa = agreement([(a[k]['stage'], b[k]['stage']) for k in both])
    print(f"Same stage on {share:.0%} of {len(both)} photos from {len({k[0] for k in both})} projects. Kappa: {'not defined' if kappa is None else f'{kappa:.2f}'}")
    if len(both) < max(len(a), len(b)): print(f'{len(set(a) ^ set(b))} photos have a label from only one person and are left out')
    bare = [(a[k]['sign_of_work'], b[k]['sign_of_work']) for k in both if a[k]['stage'] == b[k]['stage'] == labels.BARE]
    if bare: print(f'"{cfg.WORK_QUESTION}": same answer on {sum(x == y for x, y in bare)} of {len(bare)} photos you both called cleared ground')
    file = sites.HERE/'labels-differences.json'
    rows = differences(a, b, names, sites.read(file) if file.is_file() else ())
    wrong = [r for r in rows if r['settled'] is not None and r['settled'] not in cfg.STAGES]
    if wrong: raise SystemExit(f"{wrong[0]['settled']!r} is not a stage (project {wrong[0]['number']}). Use one of: {', '.join(cfg.STAGES)}")
    sites.write(file, rows)
    for r in rows: print(f"  {r['number']}  {r['photo_date']}  {names[0]}: {r[names[0]]}  |  {names[1]}: {r[names[1]]}  |  settled: {r['settled'] or 'not yet'}")
    final = agreed(a, b, rows)
    if final is None:
        (sites.HERE/'labels-agreed.json').unlink(missing_ok=True)   # an older agreed file would no longer match these labels
        print(f"{sum(r['settled'] is None for r in rows)} left to settle in {file.name}. No agreed file was written."); return
    sites.write(sites.HERE/'labels-agreed.json', final); print(f"Wrote labels-agreed.json with {len(final['labels'])} photos")


if __name__ == '__main__': main()
