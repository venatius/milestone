"""Checks the project page, the charts and the compare page by running the built page code in Node. Skipped when Node is not installed."""
import json, re, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
NODE = shutil.which('node')
SCAN = '''(() => {
  // Draws every project page once and returns the ids of the pages that break each rule.
  const bad = { holes: [], overdue: [], oldNote: [], maker: [], held: [], menu: [], alerts: [], forecast: [] }, has = (f) => new Set(f ? f.records.map((r) => r.number) : []);
  const warned = has(D.features.find((f) => f.name === 'alerts'));
  for (const p of P) {
    const t = page(p.id), go = [...t.matchAll(/class="chip" data-go="(\\w+)"/g)].map((m) => m[1]), parts = [...t.matchAll(/data-part="(\\w+)"/g)].map((m) => m[1]);
    const hole = t.match(/undefined|NaN|\\bnull\\b|Invalid Date|\\[object/);
    const rules = {
      holes: !hole,
      overdue: t.includes('was still listed as') === !!late(p),
      oldNote: !/passed before the \\d+ snapshot|marks this project finished/.test(t),
      maker: p.developer || !p.developerRecord || t.includes('Registered developer: '),
      held: p.frames || (t.split('No photos yet').length === 2 && !/See the site|Radar<\\/h2>/.test(t)),
      forecast: !/\\b(delayed|on track|at risk|behind schedule|will finish)\\b/i.test(glance(p, changesOf(p)) + readings()),
      menu: go.length <= 5 && go.every((g) => parts.includes(g)) && parts.every((x) => go.includes(x)),
      alerts: (parts[1] === 'al') === warned.has(p.number) && go.includes('al') === warned.has(p.number),
    };
    for (const k in rules) if (!rules[k]) bad[k].push(p.id + (k === 'holes' ? ': ' + t.slice(hole.index - 80, hole.index + 40) : ''));
  }
  return { total: P.length, late: P.filter(late).length, bad };
})()'''


class Styles(unittest.TestCase):
    def test_shared_classes_are_only_restyled_inside_the_project_page(self):
        """01-base.css owns its classes. A rule in 02-project.css has to start from a class that is only defined here, so that no two parts of the site use one name for different things."""
        def selectors(name):
            css = re.sub(r'/\*.*?\*/|@media[^{]*\{', '', (HERE/'site'/name).read_text(encoding='utf-8'), flags=re.S)
            return [s.strip() for group in re.findall(r'([^{}]+)\{[^{}]*\}', css) for s in group.split(',')]
        first = lambda s: (re.findall(r'\.([a-z][\w-]*)', s) or [None])[0]
        shared = {c for s in selectors('01-base.css') for c in re.findall(r'\.([a-z][\w-]*)', s)}
        self.assertIn('tile', shared); self.assertEqual([s for s in selectors('02-project.css') if first(s) in shared], [])


@unittest.skipUnless(NODE, 'Node is not installed')
class ProjectPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.plain, cls.photos = Path(cls.tmp.name)/'plain.html', Path(cls.tmp.name)/'photos.html'
        subprocess.run([sys.executable, '-X', 'utf8', str(HERE/'build_site.py'), '--no-photos', '--out', str(cls.plain)], check=True, capture_output=True)
        text = cls.plain.read_text(encoding='utf-8')
        assert text.count('"photos":false') == 1
        cls.photos.write_text(text.replace('"photos":false', '"photos":true'), encoding='utf-8')   # the same data with the photo viewer switched on

        cls.scan = {}
        for name, file in (('plain', cls.plain), ('photos', cls.photos)):
            r = subprocess.run([NODE, str(HERE/'site_stub.js'), str(file)], input=json.dumps([SCAN]), capture_output=True, text=True, encoding='utf-8')
            assert r.returncode == 0, r.stderr[-2000:]
            out = json.loads(r.stdout); assert not out['failed'], out['failed'][:3]
            cls.scan[name], = out['results']

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def ask(self, *code, file=None):
        r = subprocess.run([NODE, str(HERE/'site_stub.js'), str(file or self.photos)], input=json.dumps(code), capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        out = json.loads(r.stdout); self.assertEqual(out['failed'], [])
        return out['results']

    def test_every_project_page(self):
        for name, scan in self.scan.items():
            self.assertGreater(scan['total'], 3500); self.assertGreater(scan['late'], 0)
            for rule, pages in scan['bad'].items():
                with self.subTest(build=name, rule=rule): self.assertEqual(pages[:5], [])

    def test_end_date_wording(self):
        base = 'endDate({status: "ACTIVE", percent: 50, snap: "2026-11-01", due: "%s", completed: ""})'
        passed, ahead, same, none, done = self.ask(base % '2026-08-31', base % '2027-11-01', base % '2026-11-01', base % '',
                                                   'endDate({status: "FINISHED", snap: "2026-11-01", due: "2020-01-01", completed: "2020-01-31"})')
        self.assertEqual(passed, ['31 Aug 2026 has passed', 'Planned end date was 31 Aug 2026. The project was still listed as under construction on 1 Nov 2026, about 2 months later.'])
        self.assertEqual(ahead, ['1 Nov 2027', 'That was about 12 months after the DLD record of 1 Nov 2026.'])
        self.assertIn('same day', same[1]); self.assertEqual(none[0], 'No end date given'); self.assertIn('30 days earlier', done[1])

    def test_lengths_of_time(self):
        self.assertEqual(self.ask('[1, 59, 61, 365, 760, 1096].map(lasting)'), [['1 day', '59 days', 'about 2 months', 'about 12 months', 'about 2 years and 1 month', 'about 3 years']])

    def test_three_questions_that_fit_the_state(self):
        code = '''Object.fromEntries(['FINISHED', 'NOT_STARTED', 'PENDING'].map((s) => [s, questions(P.find((p) => p.status === s), []).map((q) => q[1]).join(' ')]))'''
        q, short, overdue = self.ask(code, 'P.filter((p) => p.number && questions(p, changesOf(p)).length !== 3).length', 'questions(P.find(late), []).map((q) => q[1]).join(" ")')
        self.assertIn('completion certificate', q['FINISHED']); self.assertIn('building permit', q['NOT_STARTED']); self.assertIn('listed as pending', q['PENDING'])
        self.assertIn('approved consultant', overdue); self.assertEqual(short, 0)

    def test_an_old_finished_building_gets_resale_questions(self):
        code = "questions({number: 1, status: 'FINISHED', completed: '%s', snap: '2026-11-01'}, []).map((q) => q[0] + ' ' + q[1]).join(' ')"
        old, new = self.ask(code % '2016-01-01', code % '2026-01-01')
        self.assertIn('Ask the seller', old); self.assertNotIn('completion certificate', old); self.assertIn('completion certificate', new)

    def test_active_without_progress_is_asked_whether_work_started(self):
        code = 'questions({number: 1, status: "ACTIVE", percent: %s, snap: "2026-11-01", due: "2028-01-01"}, []).map((q) => q[1]).join(" ")'
        none, zero, some = self.ask(code % 'null', code % '0', code % '30')
        self.assertIn('no progress figure. Has building work started', none); self.assertIn('0% progress. Has building work started', zero); self.assertNotIn('Has building work started', some)

    def test_radar_text_does_not_claim_construction(self):
        (old, moved), texts = self.ask('[OLD.length, OLD_MOVED]', '[...OLD.slice(0, 5).map((p) => page(p.id)), page("bb-3504")]')
        self.assertGreater(old, moved); self.assertGreater(moved, 0)
        for t in texts: self.assertNotIn('consistent with', t); self.assertIn(f'{moved} of {old} mapped projects', t)
        for t in texts[:-1]: self.assertNotIn('Building work can cause this', t)

    def test_newest_registry_change_leads(self):
        self.assertEqual(self.ask('Object.keys(DB.changes).every((n) => { const l = changesOf({number: +n}); return l.every((c) => c[1] <= l[0][1]); })'), [True])

    def test_small_progress_moves_do_not_read_the_same(self):
        self.assertEqual(self.ask('(({before, after}) => [before, after])(changed(["2026-06-15", "2026-11-01", "percent", "97.81", "97.84"]))'), [['97.81%', '97.84%']])

    def test_script_of_a_name_sets_its_language(self):
        latin, arabic = self.ask('native("A & B L.L.C")', 'native("\u0628\u0646\u0643")')
        self.assertEqual(latin, 'A &amp; B L.L.C'); self.assertIn('lang="ar" dir="rtl"', arabic)

    def test_order_of_the_page(self):
        text, = self.ask('page("bb-3504")')
        at = [text.index(f'id="{x}"') for x in ('ov', 'ph', 'ch', 'dl', 'ra', 'op', 'f-outlines', 'f-stages', 'so') if f'id="{x}"' in text]
        self.assertEqual(at, sorted(at)); self.assertGreaterEqual(len(at), 8)

    def test_axis_values_are_round_and_cover_the_data(self):
        code = '''[[-0.3, 0.2], [-21.3, -4.1], [0, 1], [5, 5], [0.012, 0.031], [0, 137]].map(([a, b]) => { const t = roundTicks(a, b); return [t[0] <= a && t.at(-1) >= b && t.length > 1 && t.length < 9, t.map((v) => fixed(v, decimals(t)))]; })'''
        for good, labels in self.ask(code)[0]:
            self.assertTrue(good, labels); self.assertEqual(len(set(labels)), len(labels)); self.assertFalse([x for x in labels if re.fullmatch('[-−]0(\\.0+)?', x)])

    def test_compare_labels_each_project_with_its_own_name(self):
        text, chosen, empty = self.ask('drawn(() => compare("d-2", "bb-3504"))', '[byId.get("d-2").name, byId.get("bb-3504").name].map(esc)', 'drawn(() => compare("bb-3504"))')
        self.assertEqual(re.findall(r'<h2><a href="#/project/[^"]+">(.*?)</a></h2>', text), chosen)
        self.assertEqual(re.findall(r'<th scope="col">(.*?)</th>', text)[:2], chosen); self.assertIn('Second project', empty)
        self.assertNotIn('Como Residences', text)


if __name__ == '__main__': unittest.main()
