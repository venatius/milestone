"""Tests for construction stages. Every label and signal in here is FAKE and made up for the test."""
import contextlib, copy, io, json, re, shutil, subprocess, tempfile, unittest
from pathlib import Path
from unittest import mock

import choose, compare, evaluate, label, labels, make, model, settings as cfg, sites

LISTED = sites.read(sites.PROJECT_LIST)['projects']
LEVEL = {'cleared ground': (-14, -22, .05, .12, .30), 'structure rising': (-6, -13, .04, .08, .22), 'visually complete': (-1, -8, .10, .04, .15)}   # FAKE


def fake_site(number=1, stage='structure rising', craft='S1A', months=36, **change):
    """FAKE site: a year of open ground, then the signals of one stage."""
    def series(part, code): return [(f'{2017+i//12}-{i%12+1:02}-10', code if i >= 12 else 'S1A', [v+.01*((i+number) % 3) for v in LEVEL['cleared ground' if i < 12 else stage][part]]) for i in range(months)]
    return dict(dict(number=number, name='FAKE', area='FAKE', kind='Apartments', point=[55.0, 25.0], match='good', status='ACTIVE', start='2018-01-01', radius=30,
                     photos=[dict(photo_date=d, release='2026-01-01', url='https://example.com/#mapCenter=55.0%2C25.0%2C17') for d in ('2019-06-15', '2019-12-15')],
                     radar=series(slice(0, 2), craft), optical=series(slice(2, 5), 'S2A')), **change)


def fake_labels(name='rayyan', stage='structure rising', keep=lambda p: True):
    """FAKE label file for the real list of photos."""
    return dict(name=name, definitions=cfg.DEFINITIONS, labels=[dict(number=p['number'], photo_date=x['photo_date'], release=x['release'], stage=stage, sign_of_work='no' if stage == labels.BARE else None)
                                                                for p in LISTED if keep(p) for x in p['photos']])


def fake_rows(projects=9):
    """FAKE labelled photos: three projects for each visible stage."""
    out = []
    for n in range(projects):
        stage = cfg.VISIBLE[n % 3]; s = fake_site(n, stage)
        out += [dict(number=n, photo_date=x['photo_date'], stage=stage, **model.measure(s, x['photo_date'])) for x in s['photos']]
    return out


def said(work, *args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out): work(*args)
    return out.getvalue()


class ProjectList(unittest.TestCase):
    def test_split_and_pilot(self):
        self.assertEqual((len(LISTED), len({p['number'] for p in LISTED})), (30, 30))
        self.assertEqual(sum(p['split'] == 'test' for p in LISTED), 10); self.assertEqual({p['split'] for p in LISTED}, {'building', 'test'})
        self.assertEqual([p['split'] for p in LISTED if p['pilot']], ['building']*3)
        self.assertEqual([p['pilot'] for p in LISTED[:3]], [True]*3)

    def test_every_project_has_nine_dated_photos_and_is_still_known(self):
        known = sites.load(); shapes = sites.outlines()
        for p in LISTED:
            with self.subTest(p['number']):
                self.assertEqual(len({x['photo_date'] for x in p['photos'] if x['photo_date']}), 9); self.assertIn(p['number'], known); self.assertIn(p['number'], shapes)
                self.assertEqual({'number', 'area', 'split', 'pilot', 'photos'}, set(p))

    def test_circles_do_not_overlap(self):
        known = sites.load(); points = [known[p['number']]['point'] for p in LISTED]
        self.assertGreaterEqual(min(choose.metres(a, b) for i, a in enumerate(points) for b in points[:i]), choose.MIN_APART)

    def test_the_list_is_never_made_twice(self):
        with self.assertRaises(SystemExit): choose.main()


class Loading(unittest.TestCase):
    def test_gaps_are_left_out(self):
        taken = {'2020-01': dict(date='2020-01-09', scene='S1A_x'), '2020-03': dict(date='2020-03-09', scene='S1C_x')}
        self.assertEqual(sites.scenes(['2020-01', '2020-02', '2020-03'], [[1, 2], [3, 4], None], taken), [('2020-01-09', 'S1A', [1, 2])])

    def test_an_unknown_photo_date_stays_unknown(self):
        got = sites.photos([dict(date=None, release='2020-02-02', url='u'), dict(date='2011-01-01', release='2014-01-01', url='u')])
        self.assertEqual(got, [dict(photo_date=None, release='2020-02-02', url='u')])


class LabellingPage(unittest.TestCase):
    def data(self, unlocked): return label.page_data('rayyan', unlocked, LISTED, sites.load(), sites.outlines())

    def test_the_pilot_holds_27_photos_and_no_test_project(self):
        got = self.data(False)['projects']; test = {p['number'] for p in LISTED if p['split'] == 'test'}
        self.assertEqual((len(got), sum(len(p['photos']) for p in got)), (3, 27)); self.assertFalse(test & {p['number'] for p in got})
        self.assertEqual(len(self.data(True)['projects']), 30)

    def test_nothing_that_could_steer_a_labeller_is_sent(self):
        for p in self.data(True)['projects']:
            self.assertEqual(set(p), {'number', 'name', 'area', 'outline', 'radius', 'photos'}); self.assertEqual(set(p['photos'][0]), {'photo_date', 'release', 'url', 'centre'})

    def test_no_outline_means_a_circle(self):
        got = label.page_data('rayyan', False, LISTED, sites.load(), {})['projects'][0]
        self.assertIsNone(got['outline']); self.assertEqual(got['radius'], 30)

    def test_text_cannot_end_the_script(self):
        self.assertNotIn(b'</script><b>', label.page(dict(name='</script><b>')))


class LabelFiles(unittest.TestCase):
    def test_a_good_file(self): self.assertEqual(labels.problems(fake_labels(), LISTED, 'rayyan'), [])

    def test_mistakes_are_named(self):
        def broken(**change): f = fake_labels(); f['labels'][0].update(change); return ' '.join(labels.problems(f, LISTED, 'rayyan'))
        self.assertIn('not a stage', broken(stage='finished')); self.assertIn('Any sign of work?', broken(stage='cleared ground')); self.assertIn('Any sign of work?', broken(sign_of_work='yes'))
        self.assertIn('not in projects.json', broken(photo_date='2001-01-01')); self.assertIn('exactly these fields', broken(note='x'))
        twice = fake_labels(); twice['labels'].append(twice['labels'][0]); self.assertIn('labelled twice', ' '.join(labels.problems(twice, LISTED)))
        self.assertIn('belongs to', ' '.join(labels.problems(fake_labels('aayush'), LISTED, 'rayyan')))

    def test_old_definitions_are_refused(self):
        self.assertIn('definitions changed', ' '.join(labels.problems(dict(fake_labels(), definitions='old'), LISTED)))


class Comparing(unittest.TestCase):
    def pair(self):
        a, b = ({labels.key(r): r for r in copy.deepcopy(fake_labels(n)['labels'][:4])} for n in cfg.LABELLERS)
        first = next(iter(b)); b[first]['stage'] = 'unsure'; return a, b, first

    def test_agreement(self):
        self.assertEqual(compare.agreement([('a', 'a'), ('b', 'b')]), (1, 1)); self.assertEqual(compare.agreement([('a', 'a'), ('a', 'b'), ('b', 'a'), ('b', 'b')]), (.5, 0)); self.assertEqual(compare.agreement([('a', 'a')]), (1, None))

    def test_a_difference_is_never_settled_by_the_script(self):
        a, b, _ = self.pair(); rows = compare.differences(a, b, cfg.LABELLERS)
        self.assertEqual([r['settled'] for r in rows], [None]); self.assertIsNone(compare.agreed(a, b, rows))

    def test_a_settled_stage_is_used_until_a_label_changes(self):
        a, b, first = self.pair(); rows = compare.differences(a, b, cfg.LABELLERS); rows[0]['settled'] = 'structure rising'
        again = compare.differences(a, b, cfg.LABELLERS, rows); final = compare.agreed(a, b, again)
        self.assertEqual(len(final['labels']), 4); self.assertEqual(labels.problems(final, LISTED, 'agreed'), [])
        b[first]['stage'] = 'visually complete'; self.assertIsNone(compare.differences(a, b, cfg.LABELLERS, rows)[0]['settled'])

    def test_whole_run_with_fake_files(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); a, b = fake_labels(), fake_labels('aayush'); b['labels'][0]['stage'] = 'unsure'
            for f in (a, b): sites.write(d/f"labels-{f['name']}.json", f)
            with mock.patch.object(sites, 'HERE', d), mock.patch.object(compare.sys, 'argv', ['compare', *(str(d/f'labels-{n}.json') for n in cfg.LABELLERS)]):
                self.assertIn('1 left to settle', said(compare.main)); self.assertFalse((d/'labels-agreed.json').exists())
                rows = sites.read(d/'labels-differences.json'); rows[0]['settled'] = 'unsure'; sites.write(d/'labels-differences.json', rows)
                self.assertIn('270 photos', said(compare.main)); self.assertEqual(sites.read(d/'labels-agreed.json')['labels'][0]['stage'], 'unsure')


class Measuring(unittest.TestCase):
    def test_scenes_after_the_photo_are_never_used(self):
        s = fake_site(); before = model.measure(s, '2019-06-15')
        s['radar'] = [r if r[0] <= '2019-06-15' else (r[0], 'S1D', [99, 99]) for r in s['radar']]; s['optical'] = [r if r[0] <= '2019-06-15' else (r[0], 'S2C', [9, 9, 9]) for r in s['optical']]
        self.assertEqual(model.measure(s, '2019-06-15'), before)

    def test_the_model_gets_signals_only(self):
        got = model.measure(fake_site(), '2019-06-15'); self.assertEqual(len(model.inputs(got, False)), 5); self.assertEqual(len(model.inputs(got, True)), len(model.NAMES))
        other = fake_site(name='X', area='Y', status='FINISHED', start='2001-01-01'); self.assertEqual(model.measure(other, '2019-06-15'), got)

    def test_gaps_give_null_and_are_not_filled(self):
        s = fake_site(); s['optical'] = [r for r in s['optical'] if not '2019-01' <= r[0] <= '2019-07']
        self.assertIsNone(model.measure(s, '2019-06-15')['levels']); self.assertIsNone(model.measure(fake_site(), None)['levels'])
        self.assertEqual(model.answer(None, model.inputs(model.measure(s, '2019-06-15'), False)), (None, None))

    def test_change_needs_a_full_first_year(self):
        s = fake_site(); s['radar'] = s['radar'][22:]; got = model.measure(s, '2019-06-15')
        self.assertIsNotNone(got['levels']); self.assertIsNone(got['changes']); self.assertIsNone(model.inputs(got, True))

    def test_a_new_satellite_is_marked(self):
        self.assertFalse(model.measure(fake_site(), '2019-06-15')['mixed_satellites']); self.assertTrue(model.measure(fake_site(craft='S1C'), '2019-06-15')['mixed_satellites'])

    def test_construction_in_the_first_year_is_flagged(self):
        flat = fake_site(); self.assertIsNone(model.start_warning(flat))
        early = dict(flat, radar=[(d, c, [v[0]+8, v[1]+8] if i >= 6 else v) for i, (d, c, v) in enumerate(flat['radar'])]); self.assertEqual(model.start_warning(early), 'radar already changing')
        built = dict(flat, radar=[(d, c, [-1, -8]) for d, c, _ in flat['radar']]); self.assertEqual(model.start_warning(built), 'radar already strong')


class Learning(unittest.TestCase):
    def test_easy_fake_stages_are_learned(self):
        rows = fake_rows()
        for use in (False, True):
            with self.subTest(use): self.assertEqual([a for _, a, _ in evaluate.leave_one_out(rows, use)], [r['stage'] for r, _, _ in evaluate.leave_one_out(rows, use)])

    def test_a_weak_choice_is_unsure(self):
        made = dict(names=cfg.VISIBLE, mean=0, scale=1, w=model.np.zeros((6, 3))); self.assertEqual(model.answer(made, [0]*5), ('unsure', .33))

    def test_the_project_being_tested_is_never_trained_on(self):
        rows, seen = fake_rows(), []
        with mock.patch.object(model, 'fit', side_effect=lambda r, u: seen.append({x['number'] for x in r})), mock.patch.object(model, 'answer', return_value=(None, None)): evaluate.leave_one_out(rows, False)
        self.assertEqual([set(range(9))-s for s in seen], [{n} for n in range(9)])

    def test_report_counts_unsure_null_and_small_stages(self):
        rows = fake_rows(3); answers = ['unsure', None, 'structure rising', 'structure rising', 'cleared ground', 'visually complete']
        text = said(evaluate.report, 'FAKE', [(r, a, 'cleared ground') for r, a in zip(rows, answers)]+[(dict(rows[0], stage='unsure'), None, 'cleared ground')])
        self.assertIn('Model right:         3 of 6 photos (50%) from 3 projects', text); self.assertIn('Said unsure: 1. No answer (null), too little data: 1. Photos people called unsure, not scored: 1', text); self.assertIn('Too few examples to judge', text)


class Locked(unittest.TestCase):
    def run_with(self, work, agreed, *argv, choice=False):
        with tempfile.TemporaryDirectory() as d:
            sites.write(Path(d)/'labels-agreed.json', agreed)
            with mock.patch.object(sites, 'HERE', Path(d)), mock.patch.object(make, 'FILE', Path(d)/'out.json'), mock.patch.object(cfg, 'USE_CHANGE_FROM_START', choice), mock.patch('sys.argv', ['x', *argv]):
                text = said(work); return text, sites.read(make.FILE) if make.FILE.exists() else None

    def agreed(self):
        """FAKE agreed labels: the stage only depends on the position in the list."""
        f = fake_labels('agreed')
        for i, r in enumerate(f['labels']): r['stage'] = cfg.VISIBLE[i % 3]
        return f

    def test_test_projects_stay_out_without_final(self):
        test = {p['number'] for p in LISTED if p['split'] == 'test'}
        got = model.examples({labels.key(r): r for r in self.agreed()['labels']}, sites.load(), LISTED, 'building'); self.assertFalse(test & {r['number'] for r in got})
        text, _ = self.run_with(evaluate.main, self.agreed()); self.assertIn('locked and not used', text); self.assertNotIn('FINAL TEST', text); self.assertIn('180 photos', text)
        self.assertFalse([n for n in test if re.search(rf'^  {n}:', text, re.M)])
        text, out = self.run_with(make.main, self.agreed()); self.assertFalse(test & {r['number'] for r in out['projects']}); self.assertIn('locked test project (10)', text)

    def test_final_uses_only_the_test_projects(self):
        text, _ = self.run_with(evaluate.main, self.agreed(), '--final'); self.assertIn('FINAL TEST', text); self.assertIn('90 photos', text); self.assertNotIn('180 photos', text)

    def test_final_and_make_stop_until_the_method_is_chosen(self):
        for work, argv in ((evaluate.main, ['--final']), (make.main, [])):
            with self.assertRaises(SystemExit) as e: self.run_with(work, self.agreed(), *argv, choice=None)
            self.assertIn('USE_CHANGE_FROM_START', str(e.exception))

    def test_make_stops_when_labels_are_missing(self):
        with self.assertRaises(SystemExit) as e: self.run_with(make.main, fake_labels('agreed', keep=lambda p: p['pilot']))
        self.assertIn('153 photos', str(e.exception))


class Handover(unittest.TestCase):
    def test_every_covered_project_has_its_last_two_dates(self):
        s = fake_site(); late = dict(s, radar=[], number=2)
        out = make.records([s, late], dict(names=cfg.VISIBLE, mean=0, scale=1, w=model.np.zeros((6, 3))), False)
        self.assertEqual([(r['number'], r['photo_date']) for r in out], [(1, '2019-06-15'), (1, '2019-12-15'), (2, '2019-06-15'), (2, '2019-12-15')])
        self.assertEqual(set(out[0]), {'number', 'stage', 'photo_date', 'confidence'}); self.assertEqual((out[2]['stage'], out[2]['confidence']), (None, None))

    def test_outlines_are_not_needed_and_skips_have_reasons(self):
        here = {1: fake_site(1), 2: fake_site(2, point=None), 3: fake_site(3, radar=[], optical=[]), 4: fake_site(4, photos=[]), 5: fake_site(5)}
        keep, skipped = make.covered(here, {5: {}, 9: {}}, {5})
        self.assertEqual([s['number'] for s in keep], [1]); self.assertEqual({n: w.split()[0] for n, w in skipped.items()}, {2: 'no', 3: 'no', 4: 'no', 5: 'locked', 9: 'has'})
        self.assertEqual(skipped[2], 'no confirmed location')

    def test_real_projects_are_all_covered_or_explained(self):
        known = sites.load(); keep, skipped = make.covered(known, sites.outlines()); self.assertEqual(len(keep)+len(skipped), len(known))
        self.assertTrue(set(sites.outlines()) <= {s['number'] for s in keep}); self.assertTrue(all(len(s['photos']) >= 2 for s in keep))

    def test_example_file(self):
        got = sites.read(make.EXAMPLE); known = sites.load()
        self.assertEqual(set(got), {'made_on', 'made_by', 'projects'}); self.assertEqual(len({r['number'] for r in got['projects']}), 5)
        for r in got['projects']:
            self.assertEqual(list(r), ['number', 'stage', 'photo_date', 'confidence']); self.assertIsNone(r['stage']); self.assertIsNone(r['confidence']); self.assertIn(r['photo_date'], [x['photo_date'] for x in known[r['number']]['photos']])


class ProjectPage(unittest.TestCase):
    CODE = (Path(__file__).with_name('page.js')).read_text(encoding='utf-8')

    def test_names_and_definitions_match_settings(self):
        self.assertEqual(dict(re.findall(r"^  '([^']+)': '([^']+)',$", self.CODE, re.M)), cfg.STAGES)

    @unittest.skipUnless(shutil.which('node'), 'needs Node')
    def test_what_the_page_says(self):
        def show(*rows):
            code = f"""const box={{}},tools={{esc:t=>String(t).replace(/</g,'&lt;'),day:d=>'DAY '+d}};const milestone={{show:(n,f)=>f(box,{json.dumps(rows)},{{}},tools)}};{self.CODE};console.log(box.innerHTML)"""
            r = subprocess.run(['node', '-'], input=code, capture_output=True, text=True, encoding='utf-8'); self.assertEqual(r.returncode, 0, r.stderr); return r.stdout
        row = lambda stage, date, score: dict(number=1, stage=stage, photo_date=date, confidence=score)   # FAKE records
        text = show(row('structure rising', '2025-01-01', .6), row('cleared ground', '2025-11-23', .71))
        for part in ('<b>Cleared ground</b>', 'open ground, no structure visible', 'provisional', 'DAY 2025-11-23', '0.71', 'circle around the project point, not the outline', 'Structure rising'): self.assertIn(part, text)
        self.assertIn('Unsure', show(row('unsure', '2025-11-23', .4)))
        empty = show(row(None, None, None)); self.assertIn('Not enough data', empty); self.assertIn('Photo date unknown', empty); self.assertNotIn('null', empty); self.assertNotIn('NaN', empty)


if __name__ == '__main__': unittest.main()
