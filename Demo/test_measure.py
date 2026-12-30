"""Checks on the satellite values, on photo dates and on areas that run at the same time.

    python -X utf8 Demo/test_measure.py
Uses small made-up pictures in a temporary folder. It needs no database and no internet.
"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

import photo_strips as strips
import sample_monthly_sites as sampler
from pipeline import areas, common, photo_sheets, satellite

BOX = [55.10, 25.00, 55.11, 25.01]   # about one kilometre: 100 by 110 squares of 10 metres
SITE = (55.1073, 25.0078)            # in the north-east, so a picture that is upside down or mirrored misses it


class Sampling(unittest.TestCase):
    """One bright site of 40 metres on a dark background. sample() must read exactly its values."""
    W, H = 100, 110

    def setUp(self):
        self.box = tempfile.TemporaryDirectory()
        self.addCleanup(self.box.cleanup)
        self.dir = Path(self.box.name)
        x = BOX[0]+(np.arange(self.W)+.5)/self.W*(BOX[2]-BOX[0])
        y = BOX[3]-(np.arange(self.H)+.5)/self.H*(BOX[3]-BOX[1])   # the first row is the north
        self.away = np.hypot((x[None]-SITE[0])*100900, (y[:, None]-SITE[1])*110800)
        self.site = self.away <= 40

    def picture(self, inside, outside):
        return np.stack([np.where(self.site, a, b) for a, b in zip(inside, outside)]).astype('f4')

    def save(self, kind, month, bands, mask=None, **meta):
        info = dict(date=f'{month}-15', scene=f'{kind}-{month}', bbox=BOX, baseline=None, orbit=1) | meta
        (self.dir/f't-{kind}-{month}.json').write_text(json.dumps(info), encoding='utf-8')
        np.savez(self.dir/f't-{kind}-{month}.npz', a=bands, mask=np.ones((self.H, self.W), bool) if mask is None else mask)

    def read(self, *months, radius=30):
        got = sampler.sample({'p': ('t', *SITE, radius)}, self.dir, list(months), self.dir)
        return got['sites']['p']

    def optical(self, month='2026-01', baseline='05.00', offset=1000, cloudy=0, **more):
        """Reflectance in blue, green, red, near infrared, shortwave infrared, and the class of each square."""
        a = self.picture([500, 800, 1000, 4000, 2000, 4], [3000, 3000, 3000, 1000, 5000, 4])
        a[:5] += offset
        cells = np.argwhere(self.away <= 30)
        for r, c in cells[:round(cloudy*len(cells))]:
            a[:, r, c] = [9000, 9000, 9000, 9000, 9000, 9]   # class 9: thick cloud
        self.save('s2', month, a, baseline=baseline, **more)

    PLANTS = [.6, -.2, .077]   # (4000-1000)/5000, (2000+1000-4000-500)/7500, and the mean of blue, green and red

    def test_radar_keeps_its_place_size_and_band_order(self):
        self.save('s1', '2026-01', self.picture([1, .1], [.01, .001]))
        self.assertEqual(self.read('2026-01')['radar'], [[0, -10]])
        far = self.read('2026-01', radius=90)['radar'][0]   # a wider circle takes in the dark ground around it
        self.assertLess(far[0], -10)

    def test_plants_and_bare_ground_have_the_right_sign(self):
        self.optical()
        self.assertEqual(self.read('2026-01')['optical'], [self.PLANTS])

    def test_the_offset_is_removed_only_from_newer_processing(self):
        self.optical('2021-06', baseline='02.14', offset=0)
        self.optical('2023-06', baseline='05.09')
        self.assertEqual(self.read('2021-06', '2023-06')['optical'], [self.PLANTS]*2)

    def test_clouds_do_not_count(self):
        self.optical('2026-01', cloudy=.2)
        self.optical('2026-02', cloudy=.5)
        self.assertEqual(self.read('2026-01', '2026-02')['optical'], [self.PLANTS, None])

    def test_a_month_without_enough_data_stays_empty(self):
        self.save('s1', '2026-01', self.picture([1, .1], [.01, .001]), mask=~self.site)
        self.assertEqual(self.read('2026-01', '2026-02')['radar'], [None, None])


class Download(unittest.TestCase):
    """The checks after the satellite download, with saved files and no download."""
    MONTHS = [f'2026-{m:02}' for m in range(1, 11)]

    def run_with(self, orbit=lambda m: 166, date=lambda m: f'{m}-10', months=MONTHS):
        with tempfile.TemporaryDirectory() as box:
            raw = Path(box)/'sentinel'
            raw.mkdir()
            for kind in ('s1', 's2'):
                for m in months:
                    (raw/f't-{kind}-{m}.json').write_text(json.dumps(dict(scene=m, month=m, date=date(m), orbit=orbit(m) if kind == 's1' else 1)), encoding='utf-8')
            with mock.patch.object(satellite.subprocess, 'run', return_value=mock.Mock(returncode=0, stderr='')):
                satellite.fetch_satellite(common.Run(), dict(name='T', slug='t'), BOX, self.MONTHS, Path(box))

    def stops(self, word, **change):
        with self.assertRaises(common.Stop) as why:
            self.run_with(**change)
        self.assertIn(word, str(why.exception))

    def test_a_good_download_passes(self): self.run_with()
    def test_two_viewing_angles_stop(self): self.stops('one viewing angle', orbit=lambda m: 166 if m < '2026-05' else 57)
    def test_a_scene_from_another_month_stops(self): self.stops('month it stands for', date=lambda m: '2025-12-30')
    def test_too_many_missing_months_stop(self): self.stops('85% of months', months=self.MONTHS[:6])


def fake_satellite(run, com, box, months, cache, share):
    run.check('satellite', 'Made up', com['slug'] != 'bad', com['slug'])
    if com['slug'] == 'crash':
        raise OSError('disk full')
    return None, box


class Shadow(unittest.TestCase):
    def test_only_the_impossible_month_is_left_empty(self):
        sites = {'a': {'optical': [[.2, .1, .3], [2.1, .4, .1], None, [-1, 1, .2]]}, 'b': {'optical': [[.5, 0, .2]]}}
        self.assertEqual(satellite.drop_shadow(sites), {'a': 1})
        self.assertEqual(sites['a']['optical'], [[.2, .1, .3], None, None, [-1, 1, .2]])


class Together(unittest.TestCase):
    """Several areas at once: a failure in one must stop the run, and no area may lose its answer."""
    def setUp(self):
        self.box = tempfile.TemporaryDirectory()
        self.was = satellite.fetch_satellite, satellite.measure, photo_sheets.fetch_photos
        satellite.fetch_satellite = fake_satellite
        satellite.measure = lambda run, com, *a: {'sites': com['slug']}
        photo_sheets.fetch_photos = lambda run, com, *a: {'photo': com['slug']}

    def tearDown(self):
        satellite.fetch_satellite, satellite.measure, photo_sheets.fetch_photos = self.was
        self.box.cleanup()

    def jobs(self, run, *slugs):
        return [(dict(slug=s, name=s.title()), {}, {}, [], [], [], Path(self.box.name), {}, 5, run.started, False) for s in slugs]

    def test_every_area_gets_its_own_answer(self):
        run = common.Run()
        done = areas.all_areas(run, self.jobs(run, 'one', 'two'), 1, Path(self.box.name))
        self.assertEqual({k: v['pics']['photo'] for k, v in done.items()}, {'one': 'one', 'two': 'two'})
        self.assertEqual([c[0] for c in run.checks], ['satellite, One', 'satellite, Two'])

    def test_one_failed_or_broken_area_stops_the_run(self):
        for slugs in (('one', 'bad'), ('crash', 'one')):
            with self.assertRaises(common.Stop):
                areas.all_areas(common.Run(), self.jobs(common.Run(), *slugs), 1, Path(self.box.name))

    def test_separate_processes_share_one_limit_and_report_a_failure(self):
        """Real processes. The areas have no usable data, so both must come back as failed, not hang or vanish."""
        satellite.fetch_satellite, satellite.measure, photo_sheets.fetch_photos = self.was
        run = common.Run()
        jobs = [(j[0], *j[1:3], None, *j[4:]) for j in self.jobs(run, 'one', 'two')]
        with self.assertRaises(common.Stop) as why:
            areas.all_areas(run, jobs, 2, Path(self.box.name))
        self.assertIn('One', str(why.exception))
        self.assertIn('Two', str(why.exception))

    def test_tiles_are_saved_whole_even_when_two_areas_want_the_same_one(self):
        import concurrent.futures as cf
        import fetch_site_frames as photos
        class Answer:
            content = b'x'*200_000
            def raise_for_status(self): pass
        photos.setup(Path(self.box.name)/'tiles', 60, {'k': {'itemURL': 'u'}}, {})
        photos.L = type('L', (), {'s': type('S', (), {'get': staticmethod(lambda *a, **k: Answer())})()})()
        try:
            with cf.ThreadPoolExecutor(12) as pool:
                self.assertTrue(all(pool.map(photos.tile, [('k', 1, 2, 3)]*60)))
        finally:
            photos.L = __import__('threading').local()
        self.assertEqual([f.stat().st_size for f in (Path(self.box.name)/'tiles').iterdir()], [200_000])


class PhotoDates(unittest.TestCase):
    """Two strips side by side in one release: the west was taken on 8 April, the east on 20 February."""
    WEST, EAST = [[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]], [[1, 0], [2, 0], [2, 1], [1, 1], [1, 0]]

    def strip(self, date, ring, lo='16', hi='19'):
        return dict(date=date, lo=lo, hi=hi, sat='LG01', who='Vantor', res='0.34', rings=[ring])

    def photo(self, date='2025-04-08'):
        return dict(dates=[dict(date=date, release='2026-01-29', provider='x', resolution='1', satellite='LG02', url='https://livingatlas.arcgis.com/wayback/#active=7&mapCenter=55.1%2C25.1%2C18')])

    def fix(self, point, shapes, date='2025-04-08'):
        sites = {'a': self.photo(date)}
        changes, unclear = strips.correct(sites, {'a': point}, {'7': shapes})
        return sites['a']['dates'][0], changes, unclear

    def test_each_project_gets_the_date_of_its_own_strip(self):
        both = [self.strip('20250408', self.WEST), self.strip('20250220', self.EAST)]
        self.assertEqual(self.fix((.5, .5), both)[0]['date'], '2025-04-08')
        got, changes, unclear = self.fix((1.5, .5), both)
        self.assertEqual((got['date'], got['satellite'], got['provider'], unclear), ('2025-02-20', 'LG01', 'Vantor', []))
        self.assertEqual(changes, [('a', '2026-01-29', '2025-04-08', '2025-02-20')])

    def test_an_unclear_date_is_kept_and_reported(self):
        two = [self.strip('20250408', self.WEST), self.strip('20250220', self.WEST)]
        for shapes in (two, [self.strip('20250220', self.EAST)]):
            got, changes, unclear = self.fix((.5, .5), shapes)
            self.assertEqual((got['date'], changes, len(unclear)), ('2025-04-08', [], 1))

    def test_a_strip_for_another_zoom_level_does_not_count(self):
        self.assertEqual(strips.at([self.strip('20250220', self.WEST, hi='17')], (.5, .5), 18), {})

    def test_a_hole_in_a_strip_is_outside_it(self):
        self.assertFalse(strips.inside(.5, .5, [self.WEST, [[.4, .4], [.6, .4], [.6, .6], [.4, .6], [.4, .4]]]))

    def test_other_dates_in_an_area_photo_are_listed(self):
        both = [self.strip('20250408', self.WEST), self.strip('20250220', self.EAST)]
        self.assertEqual(strips.others(both, [(.5, .5), (1.5, .5)], '2025-04-08'), ['2025-02-20'])

if __name__ == '__main__':
    unittest.main(buffer=True)
