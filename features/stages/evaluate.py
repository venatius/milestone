"""Test the stage model on projects it has not seen, against always picking the most common stage.

    python -X utf8 features/stages/evaluate.py           the 20 building projects, one left out at a time
    python -X utf8 features/stages/evaluate.py --final   the 10 locked test projects. Only Rayyan asks for this, once

Every score says how often the model matches our labels, not how accurate it is in the real world.
labels-test.json is opened only with --final.
"""
import argparse
from collections import Counter

import labels, model, settings as cfg, sites

ANSWERS = [*cfg.STAGES, None]


def most_common(rows):
    seen = Counter(r['stage'] for r in rows if r['stage'] in cfg.VISIBLE)
    return max(cfg.VISIBLE, key=lambda s: seen[s])


def leave_one_out(rows, use_change):
    """Answer for each project with a model trained on the other projects only. [(row, model's answer, baseline's answer)]"""
    out = []
    for n in sorted({r['number'] for r in rows}):
        others = [r for r in rows if r['number'] != n]; made, usual = model.fit(others, use_change), most_common(others)
        out += [(r, model.answer(made, model.inputs(r, use_change))[0], usual) for r in rows if r['number'] == n]
    return out


def by_stage(scored, which):
    """The share matched for each stage, averaged, so a common stage cannot hide the others. Always picking one of three stages gives 33%."""
    shares = [[x[which] == s for x in scored if x[0]['stage'] == s] for s in cfg.VISIBLE]
    shares = [sum(v)/len(v) for v in shares if v]
    return sum(shares)/len(shares) if shares else 0


def share(good, rows): return f"{good} of {len(rows)} photos ({good/len(rows):.0%}) from {len({r['number'] for r in rows})} projects" if rows else 'no photos'


def report(title, results):
    """Print one result with its counts. Photos labelled unsure show no clear stage, so they are counted but not scored."""
    scored = [x for x in results if x[0]['stage'] in cfg.VISIBLE]; rows = [r for r, _, _ in scored]
    print(f'\n{title}\n'+'-'*len(title))
    print('Model matches our labels:', share(sum(r['stage'] == a for r, a, _ in scored), rows))
    print('Always the most common: ', share(sum(r['stage'] == u for r, _, u in scored), rows))
    print(f'Average over the stages:  model {by_stage(scored, 1):.0%}, always the most common {by_stage(scored, 2):.0%}')
    clear = [x for x in scored if x[1] in cfg.VISIBLE]
    print('Matches when it chose:   ', share(sum(r['stage'] == a for r, a, _ in clear), [x[0] for x in clear]))
    print(f'Said unsure: {sum(a == "unsure" for _, a, _ in scored)}. No answer (null), too little data: {sum(a is None for _, a, _ in scored)}. Photos labelled unsure, not scored: {len(results)-len(scored)}')
    print('\nOur label (down) against the model (across)\n'+' '*20+''.join(f'{a or "null":>19}' for a in ANSWERS))
    for s in cfg.VISIBLE:
        mine = Counter(a for r, a, _ in scored if r['stage'] == s); print(f'{s:<20}'+''.join(f'{mine[a]:>19}' for a in ANSWERS))
    print()
    for s in cfg.VISIBLE:
        true = [x for x in scored if x[0]['stage'] == s]; said = [x for x in scored if x[1] == s]; projects = {x[0]['number'] for x in true}
        few = len(true) < cfg.MIN_STAGE_PHOTOS or len(projects) < cfg.MIN_STAGE_PROJECTS
        print(f"{s}: found {share(sum(a == s for _, a, _ in true), [x[0] for x in true])}. When it said this, it matched {sum(r['stage'] == s for r, _, _ in said)} of {len(said)} times."+(' Too few examples to judge.' if few else ''))
    mixed = [x for x in scored if x[0]['mixed_satellites']]
    print('Photos where a different radar satellite is involved:', share(sum(r['stage'] == a for r, a, _ in mixed), [x[0] for x in mixed])+' match' if mixed else 'none')


def flagged(all_sites, numbers):
    print('\nProjects whose first 12 radar scenes may already include construction:')
    found = [(n, w) for n in sorted(numbers) if (w := model.start_warning(all_sites[n]))]
    for n, w in found: print(f'  {n}: {w}')
    print(f'  {len(found)} of {len(numbers)} projects')
    return {n for n, _ in found}


def need_choice():
    if cfg.USE_CHANGE_FROM_START is None: raise SystemExit('Choose USE_CHANGE_FROM_START in settings.py first, from the results on the building projects.')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--final', action='store_true', help='score the 10 locked test projects'); args = ap.parse_args()
    if args.final: need_choice()
    listed, all_sites = sites.read(sites.PROJECT_LIST)['projects'], sites.load()
    got = labels.load(sites.HERE/'labels-building.json', listed, labels.NAME); rows = model.examples(got, all_sites, listed, 'building')
    if len({r['number'] for r in rows}) < 2: raise SystemExit('Label at least two building projects first')
    if args.final:
        test = model.examples(labels.load(sites.HERE/'labels-test.json', listed, labels.NAME), all_sites, listed, 'test')
        if not test: raise SystemExit('The test projects have no labels yet')
        made, usual = model.fit(rows, cfg.USE_CHANGE_FROM_START), most_common(rows)
        flagged(all_sites, {r['number'] for r in test})
        report('FINAL TEST: projects the model has never seen', [(r, model.answer(made, model.inputs(r, cfg.USE_CHANGE_FROM_START))[0], usual) for r in test]); return
    print('The 10 test projects are locked and not used here.')
    warned = flagged(all_sites, {r['number'] for r in rows})
    for title, use in (('WITHOUT change from start', False), ('WITH change from start', True)):
        results = leave_one_out(rows, use); report(title, results)
        for name, some in (('flagged', [x for x in results if x[0]['number'] in warned]), ('other', [x for x in results if x[0]['number'] not in warned])):
            scored = [x for x in some if x[0]['stage'] in cfg.VISIBLE]; print(f'On {name} projects the model matches our labels on', share(sum(r['stage'] == a for r, a, _ in scored), [x[0] for x in scored]))


if __name__ == '__main__': main()
