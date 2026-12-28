"""Look for problems in the radar before using it. Needs no labels.

    python -X utf8 features/stages/check_signals.py
"""
from collections import Counter, defaultdict
from statistics import median

import model, sites


def satellite_steps(all_sites):
    """{satellite: [(date, sites, VV step, VH step)]}: how far each scene sits from the Sentinel-1A scenes just before and after it, in dB.
    One site can really change, so each step is the middle value over every site in one area."""
    found = defaultdict(lambda: defaultdict(list))
    for s in all_sites.values():
        rows = s['radar']
        for i, (date, craft, v) in enumerate(rows):
            if craft == 'S1A': continue
            before = next((r for r in reversed(rows[:i]) if r[1] == 'S1A'), None); after = next((r for r in rows[i+1:] if r[1] == 'S1A'), None)
            if before and after and model.days(before[0], after[0]) <= 130: found[craft][s['area'], date].append([v[k]-(before[2][k]+after[2][k])/2 for k in (0, 1)])
    return {craft: [(date, len(d), median(x[0] for x in d), median(x[1] for x in d)) for (_, date), d in sorted(by.items(), key=lambda q: q[0][1])] for craft, by in found.items()}


def main():
    all_sites = {n: s for n, s in sites.load().items() if s['radar']}
    print(len(all_sites), 'projects with radar. Scenes by satellite:', dict(Counter(r[1] for s in all_sites.values() for r in s['radar'])))
    for craft, rows in sorted(satellite_steps(all_sites).items()):
        print(f"{craft} against Sentinel-1A close in time: VV {median(r[2] for r in rows):+.2f} dB, VH {median(r[3] for r in rows):+.2f} dB "
              f"(area medians from {min(r[2] for r in rows):+.2f} to {max(r[2] for r in rows):+.2f} VV; {len(rows)} area and date pairs)")
    for craft in sorted({r[1] for s in all_sites.values() for r in s['radar']}-{'S1A', *satellite_steps(all_sites)}):
        print(f"{craft}: cannot be compared, no Sentinel-1A scenes on both sides of it. First used {min(r[0] for s in all_sites.values() for r in s['radar'] if r[1] == craft)}; the last photo is from {max(x['photo_date'] or '' for s in all_sites.values() for x in s['photos'])}")
    print('First 12 radar scenes:', dict(Counter(model.start_warning(s) or 'no warning' for s in all_sites.values())))
    print('Among the 30 chosen projects:', dict(Counter(model.start_warning(all_sites[p['number']]) or 'no warning' for p in sites.read(sites.PROJECT_LIST)['projects'])))
    for name, listed in (('all', [(n, x['photo_date']) for n, s in all_sites.items() for x in s['photos']]), ('chosen', [(p['number'], x['photo_date']) for p in sites.read(sites.PROJECT_LIST)['projects'] for x in p['photos']])):
        got = [model.measure(all_sites[n], d) for n, d in listed]
        print(f"Photos ({name}): {len(got)}. Too little data: {sum(g['levels'] is None for g in got)}. No change from start: {sum(g['changes'] is None for g in got)}. A new radar satellite involved: {sum(g['mixed_satellites'] for g in got)}")


if __name__ == '__main__': main()
