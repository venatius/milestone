"""Write Data/feature-stages.json: the model's stage for every project with a confirmed location, one record for each dated photo.

    python -X utf8 features/stages/make.py             leaves out the 10 test projects
    python -X utf8 features/stages/make.py --final     includes them. Only after the final test, when Rayyan asks
    python -X utf8 features/stages/make.py --example   write example-stages.json, with no stages in it

It learns from labels-building.json only and never reads labels-test.json, with or without --final.
"""
import argparse, datetime

import labels, model, settings as cfg, sites
from evaluate import need_choice

FILE = sites.PROJECT/'Data'/'feature-stages.json'
EXAMPLE = sites.HERE/'example-stages.json'


def handover(records): return dict(made_on=datetime.date.today().isoformat(), made_by='features/stages', projects=records)


def covered(all_sites, shapes, locked=()):
    """(sites to include, {number: why it was skipped}). An outline is not needed: the signals come from a circle either way."""
    keep, skipped = [], {}
    for n in sorted(set(all_sites) | set(shapes)):
        s = all_sites.get(n)
        why = ('has an outline but is not in the area files' if s is None else 'no confirmed location' if not s['point'] else 'no monthly signals' if not s['radar'] and not s['optical']
               else 'no dated photo since '+cfg.FIRST_PHOTO[:4] if not any(x['photo_date'] for x in s['photos']) else 'locked test project' if n in locked else None)
        if why: skipped[n] = why
        else: keep.append(s)
    return keep, skipped


def records(keep, made, use_change):
    out = []
    for s in keep:
        for x in s['photos']:
            if not x['photo_date']: continue
            stage, confidence = model.answer(made, model.inputs(model.measure(s, x['photo_date']), use_change))
            out.append(dict(number=s['number'], stage=stage, photo_date=x['photo_date'], confidence=confidence))
    return out


def ready(got, listed):
    """Stop unless every photo of the building projects has a label."""
    want = {k for k, p in labels.expected(listed).items() if p['split'] == 'building'}
    if want-set(got): raise SystemExit(f'{len(want-set(got))} photos of the building projects have no label yet, so nothing was written.')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--final', action='store_true'); ap.add_argument('--example', action='store_true'); args = ap.parse_args()
    listed = sites.read(sites.PROJECT_LIST)['projects']
    if args.example:
        five = [p for p in listed if p['split'] == 'building'][:5]
        sites.write(EXAMPLE, handover([dict(number=p['number'], stage=None, photo_date=x['photo_date'], confidence=None) for p in five for x in p['photos'][-2:]])); print('Saved', EXAMPLE.name); return
    got = labels.load(sites.HERE/'labels-building.json', listed, labels.NAME); ready(got, listed); need_choice()
    all_sites, shapes = sites.load(), sites.outlines()
    made = model.fit(model.examples(got, all_sites, listed, 'building'), cfg.USE_CHANGE_FROM_START)
    keep, skipped = covered(all_sites, shapes, () if args.final else {p['number'] for p in listed if p['split'] == 'test'})
    out = records(keep, made, cfg.USE_CHANGE_FROM_START); sites.write(FILE, handover(out))
    print(f"Saved {len(out)} records for {len(keep)} projects: {sum(s['number'] in shapes for s in keep)} with an outline and {sum(s['number'] not in shapes for s in keep)} shown by their circle")
    print('null:', sum(r['stage'] is None for r in out), ' unsure:', sum(r['stage'] == 'unsure' for r in out))
    for title, group in (('Only one photo date, so nothing to compare', [s['number'] for s in keep if sum(bool(x['photo_date']) for x in s['photos']) < 2]), ('Included, but the location is only approximate', [s['number'] for s in keep if s['match'] != 'good']),
                         *((f'Skipped, {why}', [n for n, w in skipped.items() if w == why]) for why in dict.fromkeys(skipped.values()))):
        if group: print(f'{title} ({len(group)}):', ', '.join(map(str, group)))


if __name__ == '__main__': main()
