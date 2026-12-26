"""Tests for how the team's features reach the website, and a check of every feature that is there now. Needs no database."""
import contextlib, io, json, re, shutil, subprocess, tempfile, unittest
from pathlib import Path
import build_site as site

GOOD = dict(made_on='2027-01-20', projects=[dict(number=1, stage='unsure'), dict(number=1, stage=None)])


class Features(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, self.dir)

    def add(self, name='stages', folder=None, data=GOOD, page="milestone.show('stages',()=>{})"):
        (self.dir/'Data').mkdir(exist_ok=True); f = self.dir/'features'/(folder or name); f.mkdir(parents=True, exist_ok=True)
        if data is not None: (self.dir/'Data'/f'feature-{name}.json').write_text(data if isinstance(data, str) else json.dumps(data), encoding='utf-8')
        if page is not None: (f/'page.js').write_text(page, encoding='utf-8')

    def read(self):
        self.said = io.StringIO()
        with contextlib.redirect_stdout(self.said): return site.features(self.dir, {1, 2})

    def stops(self, word, **change):
        self.add(**change)
        with self.assertRaises(SystemExit) as e: self.read()
        self.assertIn(word, str(e.exception))

    def test_nothing_ready_shows_nothing(self): self.assertEqual(self.read(), ([], ''))

    def test_a_ready_feature_is_added(self):
        self.add(); data, scripts = self.read()
        self.assertEqual([(f['name'], len(f['records'])) for f in data], [('stages', 2)]); self.assertIn('data-feature="stages"', scripts)

    def test_developers_and_3d_use_their_own_layout(self):
        self.add('developers', data=dict(made_on='2027-01-20', developers=[dict(name='A', project_numbers=[1, 2])])); self.add('3d', folder='view-3d')
        self.assertEqual([f['name'] for f in self.read()[0]], ['developers', '3d'])

    def test_half_a_feature_is_left_out_and_named(self):
        self.add(page=None); self.assertEqual(self.read()[0], []); self.assertIn('features/stages/page.js is missing', self.said.getvalue())

    def test_unknown_project_stops(self): self.stops('99', data=dict(made_on='2027-01-20', projects=[dict(number=99)]))
    def test_number_in_quotes_stops(self): self.stops('without quotes', data=dict(made_on='2027-01-20', projects=[dict(number='1')]))
    def test_missing_date_stops(self): self.stops('made_on', data=dict(projects=[]))
    def test_date_in_another_style_stops(self): self.stops('made_on', data=dict(made_on='20270120', projects=[]))
    def test_missing_list_stops(self): self.stops('"projects" list', data=dict(made_on='2027-01-20'))
    def test_broken_json_stops(self): self.stops('not valid JSON', data='{')
    def test_nan_stops(self): self.stops('Use null', data='{"made_on":"2027-01-20","projects":[{"number":1,"x":NaN}]}')
    def test_code_that_would_end_the_script_stops(self): self.stops('</script', page='x="</script>"')


class Now(unittest.TestCase):
    def test_every_feature_here_now_is_valid(self):
        rows = json.loads((site.PROJECT/'Data'/'dubai-registry.json').read_text(encoding='utf-8'))['rows']
        data, scripts = site.features(site.PROJECT, {r[0] for r in rows}, example=True)
        node = shutil.which('node')
        for f, code in zip(data, re.findall(r'<script[^>]*>(.*?)</script>', scripts, re.S)):
            with self.subTest(f['name']):
                self.assertRegex(code, r"milestone\.show\(\s*['\"]"+re.escape(f['name'])+r"['\"]")
                if node:
                    r = subprocess.run([node, '--check', '-'], input=code, capture_output=True, text=True, encoding='utf-8'); self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == '__main__': unittest.main()
