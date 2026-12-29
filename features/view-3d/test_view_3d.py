"""Tests for the 3D view. The saved file is checked against the real outlines, stages and DLD floors. Drawings are checked with FAKE projects."""
import json, re, shutil, subprocess, unittest
from pathlib import Path

import make

DATA = make.PROJECT/'Data'
SAVED = make.read(make.FILE); ROWS = {r['number']: r for r in SAVED['projects']}
OUTLINES = {o['number']: o for o in make.read(DATA/'feature-outlines.json')['projects']}
AREA_FILES = {p['number']: p for f in DATA.glob('community-*.json') for p in make.read(f)['projects']}


class SavedFile(unittest.TestCase):
    def test_one_record_for_every_outline(self):
        self.assertEqual(len(SAVED['projects']), len(ROWS)); self.assertEqual(set(ROWS), set(OUTLINES))
        for n, r in ROWS.items(): self.assertEqual(r['outline_used'], {k: OUTLINES[n][k] for k in ('method', 'source', 'source_date')}); self.assertNotIn('shape', json.dumps(r))

    def test_floors_match_dld(self):
        for n, r in ROWS.items():
            with self.subTest(n):
                if AREA_FILES[n]['floors'] is None: self.assertIsNone(r['planned_floors'])
                else: self.assertIs(type(r['planned_floors']), int); self.assertEqual(str(r['planned_floors']), AREA_FILES[n]['floors'])

    def test_the_latest_stage_is_used(self):
        stages = sorted(make.read(DATA/'feature-stages.json')['projects'], key=lambda r: r['photo_date']); last = {r['number']: r for r in stages}
        for n, r in ROWS.items(): self.assertEqual({k: r[k] for k in ('stage', 'photo_date', 'confidence')}, {k: last.get(n, {}).get(k) for k in ('stage', 'photo_date', 'confidence')}, n)

    def test_part_built_is_never_a_guess(self):
        for r in ROWS.values(): self.assertEqual(r['estimated_part_built'], {'cleared ground': 0, 'visually complete': 1}.get(r['stage']), r['number'])

    def test_a_fresh_run_gives_the_same_file(self):
        fresh = make.build(); self.assertEqual(set(fresh), {'made_on', 'made_by', 'projects'}); self.assertEqual({**fresh, 'made_on': SAVED['made_on']}, SAVED)


class Rules(unittest.TestCase):
    def test_floors_that_are_not_a_plain_number_stay_null(self):
        self.assertEqual([make.planned_floors(x) for x in ('12', 1)], [12, 1]); self.assertEqual({make.planned_floors(x) for x in (None, '', '0', '-3', '12.5', 'G+4', '²', '٣')}, {None})

    def test_gaps_stay_null(self):
        shape = lambda n: dict(number=n, method='traced', source='u', source_date='2025-01-01', shape=[])
        stage = lambda n, name, date: dict(number=n, stage=name, photo_date=date, confidence=.6)
        got = make.records([shape(2), shape(1), shape(3)], [stage(1, 'visually complete', '2025-02-01'), stage(1, 'structure rising', '2024-01-01'), stage(2, 'cleared ground', '2024-01-01'), stage(2, 'unsure', '2025-01-01'), stage(9, 'unsure', '2025-01-01')], {1: '5', 2: None})
        self.assertEqual([(r['number'], r['planned_floors'], r['stage'], r['estimated_part_built'], r['photo_date']) for r in got], [(1, 5, 'visually complete', 1, '2025-02-01'), (2, None, 'unsure', None, '2025-01-01'), (3, None, None, None, None)])


NODE = """const D = {features: [{name: 'outlines', records: OUTLINES}]}, parts = {}, part = () => ({setPointerCapture() {}});
const box = {innerHTML: '', querySelector: q => parts[q] ??= part(), querySelectorAll: () => parts.buttons ??= ['-1', '1'].map(turn => ({dataset: {turn}}))};
const tools = {esc: t => String(t ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;'), day: d => 'DAY ' + d, num: String};
const milestone = {show: (name, draw) => draw(box, [RECORD], PROJECT, tools)};
CODE
THEN"""


@unittest.skipUnless(shutil.which('node'), 'needs Node')
class ProjectPage(unittest.TestCase):
    CODE = Path(__file__).with_name('page.js').read_text(encoding='utf-8')
    SQUARE = [[55, 25], [55, 25.001], [55.001, 25.001], [55.001, 25], [55, 25]]

    def node(self, then='console.log(box.innerHTML)', stage='visually complete', floors=10, status='FINISHED', kind='Apartments', name='FAKE', method='OpenStreetMap', shape=SQUARE):
        record = dict(number=1, planned_floors=floors, outline_used=dict(method=method, source='https://example.com/"x', source_date='2025-11-23'), stage=stage, photo_date=stage and '2025-11-23')
        code = NODE
        for key, value in dict(OUTLINES=json.dumps([dict(number=1, shape=shape)] if shape else []), RECORD=json.dumps(record), PROJECT=json.dumps(dict(name=name, status=status, kind=kind)), CODE=self.CODE, THEN=then).items(): code = code.replace(key, value, 1)
        r = subprocess.run(['node', '-'], input=code, capture_output=True, text=True, encoding='utf-8'); self.assertEqual(r.returncode, 0, r.stderr); return r.stdout

    def test_each_stage_has_its_own_look(self):
        for stage, solid, dashed, glass, words in (('visually complete', 1, 0, 0, 'Solid block'), ('structure rising', 0, 0, 1, 'Part built, height not known'), ('cleared ground', 0, 1, 0, 'Cleared ground. The dashed'), ('unsure', 0, 1, 0, 'Stage not clear'), (None, 0, 1, 0, 'Stage not clear')):
            with self.subTest(stage): text = self.node(stage=stage); self.assertEqual([x in text for x in ('hsl(', 'stroke-dasharray', 'fill-opacity')], [bool(solid), bool(dashed), bool(glass)]); self.assertIn(words, text); self.assertNotIn('null', text); self.assertNotIn('NaN', text); self.assertNotIn('undefined', text)

    def test_dashed_uprights_are_drawn_once(self):
        text = self.node(stage='cleared ground'); self.assertEqual((text.count('<polyline'), text.count('<polygon')), (4, 2))   # 4 corners, the ground and the top

    def test_villas_and_missing_floors_are_flat(self):
        for change, why in ((dict(kind='Community'), 'many homes'), (dict(kind='Villas and townhouses'), 'many homes'), (dict(floors=None), 'no usable floor count')):
            with self.subTest(why): text = self.node(**change); self.assertIn(why, text); self.assertEqual(text.count('<polygon'), 1); self.assertNotIn('3.5 m', text)

    def test_warnings(self):
        for status, stage, words in (('FINISHED', 'cleared ground', 'as finished, so'), ('FINISHED', 'structure rising', 'as finished, so'), ('ACTIVE', 'visually complete', 'as active, so'), ('FINISHED', 'visually complete', None), ('ACTIVE', 'cleared ground', None), ('NOT_STARTED', 'visually complete', None), ('FINISHED', 'unsure', None)):
            with self.subTest((status, stage)): text = self.node(status=status, stage=stage); self.assertEqual('may be wrong' in text, words is not None); self.assertIn(words or '', text)

    def test_the_notes_are_there_and_text_is_safe(self):
        text = self.node(name='<img src=x>"')
        for part in ('provisional', 'DAY 2025-11-23', 'not the real design or a measured height', '3.5 m for each floor', 'wider than the building', '© OpenStreetMap contributors', 'role="img"', 'about 35 metres high', '>N</text>', '<button type="button"'): self.assertIn(part, text)
        self.assertNotIn('<img', text); self.assertIn('https://example.com/&quot;x', text); self.assertNotIn('OpenStreetMap', self.node(method='traced')); self.assertIn('not available', self.node(shape=None))

    def test_dragging_and_buttons_turn_it(self):
        got = json.loads(self.node("""const b = parts['[data-block]'], n = parts['[data-north]'], seen = [], look = () => seen.push(b.innerHTML + n.innerHTML);
parts.buttons[1].onclick(); look(); parts.buttons[0].onclick(); look(); parts.buttons[1].onclick(); look();
b.onpointermove({clientX: 50}); look(); b.onpointerdown({clientX: 0, pointerId: 1}); b.onpointermove({clientX: 50}); look(); b.onpointerup(); b.onpointermove({clientX: 90}); look(); console.log(JSON.stringify(seen))"""))
        self.assertNotEqual(got[0], got[1]); self.assertEqual(got[0], got[2]); self.assertEqual(got[2], got[3]); self.assertNotEqual(got[3], got[4]); self.assertEqual(got[4], got[5])

    def test_sizes_are_in_metres(self):
        real = [dict(shape=o['shape'], area_m2=o['area_m2']) for o in OUTLINES.values()]
        worst = float(self.node(f"const real = {json.dumps(real)}; console.log(Math.max(...real.map(o => {{ const p = metres(o.shape), a = p.reduce((s, q, i) => {{ const w = p[(i + 1) % p.length]; return s + q[0] * w[1] - w[0] * q[1]; }}, 0) / 2; return Math.abs(a / o.area_m2 - 1); }})))"))
        self.assertLess(worst, .01)

    def test_near_walls_are_drawn_over_far_ones(self):
        """Every real outline, all the way round: where two walls overlap on screen, the nearer one comes later."""
        wrong = self.node(f"""const real = {json.dumps([o['shape'] for o in OUTLINES.values()])}; let wrong = 0, pairs = 0;
const y = ([a, b], x) => a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]);
for (const s of real) for (let d = 0; d < 360; d += 30) {{ const t = d * Math.PI / 180, w = wallsInOrder(metres(s).map(([p, q]) => [p * Math.cos(t) - q * Math.sin(t), p * Math.sin(t) + q * Math.cos(t)]));
  for (let i = 0; i < w.length; i++) for (let j = i + 1; j < w.length; j++) {{ const l = Math.max(w[i][0][0], w[j][0][0]), r = Math.min(w[i][1][0], w[j][1][0]); if (r - l > .01) {{ pairs++; if (y(w[j], (l + r) / 2) > y(w[i], (l + r) / 2) + .01) wrong++; }} }} }}
console.log(wrong, pairs > 1000)""")
        self.assertEqual(wrong.split(), ['0', 'true'])


if __name__ == '__main__': unittest.main()
