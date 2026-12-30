"""Steps 3 to 5 for several areas at the same time."""
import concurrent.futures as cf
import multiprocessing
from pathlib import Path

import fetch_site_frames as photos
import photo_strips as strips

from . import photo_sheets, satellite
from .common import Run, Stop

def join_in(gate, folder):
    """Runs once in every area's process: the shared Esri limit, and the waiting folder for new images."""
    photos.GATE = strips.GATE = gate
    photos.SAT = Path(folder)


def one_area(job):
    """Satellite, measure and photos for one area. Returns its results and checks instead of raising, so no area hides another's."""
    com, sites, kinds, box, past, months, cache, releases, share, started, alone = job
    run, out = Run(started, '' if alone else com['name']), dict(slug=com['slug'], stop=None)
    try:
        raw, box = satellite.fetch_satellite(run, com, box, past, cache, share)
        out['sig'] = satellite.measure(run, com, sites, raw, months, photos.SAT)
        out['pics'] = photo_sheets.fetch_photos(run, com, sites, kinds, box, cache, releases)
    except Stop as why:
        out['stop'] = f"{com['name']}, {why}"
    except Exception as why:   # one broken area must not leave the others without an answer
        out['stop'] = f"{com['name']}: the program failed. {type(why).__name__}: {why}"
        run.checks.append((com['name'], 'The program finished', 'stop', out['stop']))
        run.say(f"   STOP  The program finished: {type(why).__name__}: {why}")
    run.close()
    run.say(f"Finished: {com['name']}   [{run.now()} s]")
    return dict(out, checks=run.checks, clock=run.clock)


def all_areas(run, jobs, together, folder):
    """Every area gets its own process. Together they make at most 12 Esri requests at a time, the same as one area alone."""
    if together == 1:
        was = photos.SAT
        photos.SAT = folder
        try:
            results = []
            for job in jobs:
                results.append(one_area(job))
                if results[-1]['stop']:
                    break
        finally:
            photos.SAT = was
    else:
        with multiprocessing.Manager() as manager:
            limit = (manager.BoundedSemaphore(12), str(folder))
            with cf.ProcessPoolExecutor(together, initializer=join_in, initargs=limit) as pool:
                results = list(pool.map(one_area, jobs))
    for r in results:
        run.checks += r['checks']
        run.clock += r['clock']
    failed = [r['stop'] for r in results if r['stop']]
    if failed:
        raise Stop(' '.join(failed))
    return {r['slug']: r for r in results}
