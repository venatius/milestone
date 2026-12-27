"""Choose the 30 projects to label, the 20/10 split and the 3 pilot projects. Run once, before anyone labels.

    python -X utf8 features/stages/choose.py

The order comes from a fixed hash of the project number, so nobody picks favourites. DLD status and start date are used
here only, to get a mix of finished and active projects. They never reach the labelling page or the model.
"""
import datetime, hashlib, math

import sites

MIN_APART = 60   # metres. Each signal circle has a 30 m radius, so circles of chosen projects never overlap
# (area, group): (projects for building, projects for the final test)
MIX = {('Al Furjan', 'active'): (7, 3), ('Al Furjan', 'finished, started 2018 or later'): (5, 3), ('Al Furjan', 'finished, started before 2018'): (1, 1),
       ('Arjan', 'active'): (3, 2), ('Arjan', 'finished, started 2018 or later'): (3, 1), ('Arjan', 'finished, started before 2018'): (1, 0)}
PILOT = 3


def order(purpose, number): return hashlib.sha256(f'milestone stages {purpose} {number}'.encode()).hexdigest()


def group(site):
    if site['status'] == 'ACTIVE': return 'active'
    if site['status'] != 'FINISHED' or not site['start']: return None
    return 'finished, started '+('2018 or later' if site['start'] >= '2018-01-01' else 'before 2018')


def metres(a, b): return math.hypot((a[0]-b[0])*100900, (a[1]-b[1])*110800)


def choose(all_sites, shapes):
    """[(site, split)]. Needs an outline with clear edges, an exact location, nine dated photos and a 30 m circle."""
    ready = [s for s in all_sites.values() if s['number'] in shapes and shapes[s['number']].get('certain') is not False and s['match'] == 'good'
             and s['radius'] == 30 and len([p for p in s['photos'] if p['photo_date']]) == 9 and s['radar'] and s['optical']]
    chosen = []
    for (area, wanted), (building, test) in MIX.items():
        picked = []
        for s in sorted((s for s in ready if s['area'] == area and group(s) == wanted), key=lambda s: order('choose', s['number'])):
            if len(picked) == building+test: break
            if all(metres(s['point'], c['point']) >= MIN_APART for c, _ in chosen+[(p, 0) for p in picked]): picked.append(s)
        if len(picked) < building+test: raise SystemExit(f'Only {len(picked)} projects fit: {area}, {wanted}')
        picked.sort(key=lambda s: order('split', s['number']))
        chosen += [(s, 'test' if i < test else 'building') for i, s in enumerate(picked)]
    return chosen


def main():
    if sites.PROJECT_LIST.exists(): raise SystemExit('projects.json already exists. The list and the split are fixed, so it is not made again.')
    chosen = choose(sites.load(), sites.outlines())
    pilot = {s['number'] for s, _ in sorted((c for c in chosen if c[1] == 'building'), key=lambda c: order('pilot', c[0]['number']))[:PILOT]}
    chosen.sort(key=lambda c: (c[0]['number'] not in pilot, order('show', c[0]['number'])))   # pilot first, then building and test mixed together
    sites.write(sites.PROJECT_LIST, dict(made_on=datetime.date.today().isoformat(), made_by='features/stages/choose.py',
        projects=[dict(number=s['number'], area=s['area'], split=split, pilot=s['number'] in pilot, photos=s['photos']) for s, split in chosen]))
    print(len(chosen), 'projects saved,', sum(len(s['photos']) for s, _ in chosen), 'photos')


if __name__ == '__main__': main()
