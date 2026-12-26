import copy, datetime, html, json, re, shutil, subprocess, unittest
from pathlib import Path
from make import HERE, PROJECT, alert, alerts, passed, status_name

JUNE, NOV, DEC = '2026-06-15', '2026-11-01', '2026-12-23'


def due(old, new, start='2024-01-01'): return alert('7', [JUNE, NOV, 'due', old, new], start)
def status(old, new): return alert('7', [JUNE, NOV, 'status', old, new], '2024-01-01')


def line(number, status, end, taken, start='2024-01-01'):
    """One row of Data/dubai-registry.json. Only the columns the alerts use are filled in."""
    r = [None]*19; r[0], r[4], r[6], r[7], r[18] = number, status, start, end, taken
    return r


def registry():
    def row(number, start): return line(number, 'ACTIVE', '2027-01-31', DEC, start)
    return dict(rows=[row(9, '2024-01-01'), row(7, '2024-01-01')], changes={
        '9': [[JUNE, NOV, 'percent', 1, 2], [JUNE, NOV, 'start', '2023-01-01', '2024-01-01'], [JUNE, NOV, 'completed', '', '2026-10-01'], [JUNE, NOV, 'new project', None, 'ACTIVE']],
        '7': [[JUNE, NOV, 'status', 'PENDING', 'NOT_STARTED'], [JUNE, NOV, 'due', '2026-12-31', '2027-01-31'], [NOV, DEC, 'status', 'NOT_STARTED', 'ACTIVE']]})


class Alerts(unittest.TestCase):
    def test_a_later_date(self):
        self.assertEqual(due('2026-12-31', '2027-01-31'), dict(number=7, change='end date', old='2026-12-31', new='2027-01-31', days_moved=31, date=NOV, previous_date=JUNE,
                                                              source='Dubai Land Department (DLD) project records', needs_checking=False))

    def test_an_earlier_date(self):
        a = due('2027-01-31', '2026-12-31'); self.assertEqual((a['days_moved'], a['needs_checking']), (-31, False))

    def test_a_blank_date_is_null_and_not_guessed(self):
        for old, new in (('', '2027-01-31'), ('2027-01-31', ''), (None, '2027-01-31'), ('2027-01-31', None)):
            with self.subTest(old=old, new=new):
                a = due(old, new); self.assertEqual((a['old'], a['new'], a['days_moved'], a['needs_checking']), (old or None, new or None, None, True))

    def test_a_year_or_more_is_very_large(self):
        for new, days, check in (('2026-12-31', 364, False), ('2027-01-01', 365, True)):
            with self.subTest(days=days):
                a = due('2026-01-01', new); self.assertEqual((a['days_moved'], a['needs_checking']), (days, check))
                a = due(new, '2026-01-01'); self.assertEqual((a['days_moved'], a['needs_checking']), (-days, check))

    def test_an_end_date_not_after_the_start_date_is_marked(self):
        for start, check in (('2027-01-30', False), ('2027-01-31', True), ('2027-02-01', True), ('', False), (None, False)):
            with self.subTest(start=start): self.assertIs(due('2026-12-31', '2027-01-31', start)['needs_checking'], check)

    def test_a_usual_status_change_is_in_plain_english(self):
        a = status('NOT_STARTED', 'ACTIVE')
        self.assertEqual((a['change'], a['old'], a['new'], a['days_moved'], a['needs_checking']), ('status', 'Not started', 'Under construction', None, False))
        self.assertFalse(status('PENDING', 'NOT_STARTED')['needs_checking'])

    def test_an_unusual_status_change_is_marked(self):
        for old, new in (('ACTIVE', 'FRIEZED'), ('PENDING', 'FINISHED'), ('FINISHED', 'ACTIVE'), ('ACTIVE', 'CANCELLED'), ('ACTIVE', 'NEW_CODE'), ('ACTIVE', '')):
            with self.subTest(old=old, new=new): self.assertTrue(status(old, new)['needs_checking'])
        self.assertEqual((status_name('FRIEZED'), status_name('NEW_CODE'), status_name('')), ('Frozen', 'New code', None))

    def test_several_changes_are_newest_first(self):
        self.assertEqual([(a['number'], a['date'], a['change']) for a in alerts(registry())], [(7, DEC, 'status'), (7, NOV, 'end date'), (7, NOV, 'status')])

    def test_other_fields_are_ignored(self):
        self.assertNotIn(9, [a['number'] for a in alerts(registry())])
        for field in ('percent', 'start', 'completed', 'new project'):
            with self.subTest(field): self.assertIsNone(alert('7', [JUNE, NOV, field, '1', '2'], ''))

    def test_running_twice_gives_the_same_result(self):
        r = registry(); before = copy.deepcopy(r)
        self.assertEqual(alerts(r), alerts(r)); self.assertEqual(passed(r), passed(r)); self.assertEqual(r, before)

    def test_a_passed_end_date_has_one_record(self):
        rows = [line(5, 'ACTIVE', '2026-10-31', NOV), line(4, 'ACTIVE', '2026-12-22', DEC), line(3, 'ACTIVE', NOV, NOV), line(2, 'ACTIVE', '2026-11-02', NOV), line(1, 'ACTIVE', '', NOV),
                line(6, 'ACTIVE', None, NOV), line(7, 'ACTIVE', '2020-01-01', None), *(line(n, s, '2020-01-01', NOV) for n, s in enumerate(('FINISHED', 'NOT_STARTED', 'PENDING', 'FRIEZED', 'CANCELLED'), 10))]
        out = passed(dict(rows=rows))
        self.assertEqual([a['number'] for a in out], [4, 5])
        self.assertEqual(out[1], dict(number=5, change='end date passed', old=None, new='2026-10-31', days_moved=None, date=NOV, previous_date=None,
                                      source='Dubai Land Department (DLD) project records', needs_checking=False))


NODE = shutil.which('node')
DRAW = r"""
const [code, cases] = JSON.parse(require('fs').readFileSync(0, 'utf8'));
let draw; const milestone = {show: (name, f) => { if (name === 'alerts') draw = f; }};
const pair = {classList: {remove() {}, toggle() {}}};   // the layout needs a browser, so only the words are tested here
const document = {fonts: {ready: Promise.resolve()}};
class ResizeObserver { observe() {} }
eval(code);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const tools = {esc, num: n => Number(n).toLocaleString('en-US'), day: d => d};
console.log(JSON.stringify(cases.map(([records, project]) => { const box = {querySelector: () => pair}; draw(box, records, project, tools); return box.innerHTML; })));
"""


def draw(cases):
    """What page.js puts on the page for each (records, project)."""
    code = (HERE/'page.js').read_text(encoding='utf-8')
    r = subprocess.run([NODE, '-e', DRAW], input=json.dumps([code, cases]), capture_output=True, text=True, encoding='utf-8')
    if r.returncode: raise AssertionError(r.stderr)
    return json.loads(r.stdout)


def words(page):
    """The words a visitor reads, without the styles, the arrow or the text for screen readers."""
    page = re.sub(r'<span class="wc-date">(.*?)</span>', r'\1', page)
    page = re.sub(r'<style>.*?</style>|<span class="wc-read">.*?</span>', '', page, flags=re.S)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', page))).strip()


def show(records, **project): return words(draw([(records, project)])[0])
STILL = 'DLD still listed the project as under construction on 1 November 2026.'
NORMAL, OLD = "DLD's date may be out of date.", "This date is more than 2 years old, so DLD's record may not be up to date."
ASK = 'Ask the developer for the current one.'
def move(old, new, dates=(JUNE, NOV), start=''): return alert('7', [*dates, 'due', old, new], start)
def late(end, taken=NOV): return passed(dict(rows=[line(7, 'ACTIVE', end, taken)]))[0]
def change(old, new, dates=(JUNE, NOV)): return alert('7', [*dates, 'status', old, new], '')


@unittest.skipUnless(NODE, 'needs Node to run page.js')
class Page(unittest.TestCase):
    def test_a_moved_end_date(self):
        self.assertEqual(show([move('2027-05-05', '2027-12-31')]),
                         "Planned end date moved 8 months later Before 5 May 2027 Latest 31 December 2027 240 days later. Seen between DLD's June and November 2026 records.")
        self.assertIn('moved 8 months earlier', show([move('2027-12-31', '2027-05-05')]))

    def test_a_status_change(self):
        self.assertEqual(show([change('NOT_STARTED', 'ACTIVE')]), "Status changed Before Not started Latest Under construction Seen between DLD's June and November 2026 records.")

    def test_a_blank_end_date(self):
        self.assertIn('Planned end date added Before Blank Latest 1 December 2025', show([move('', '2025-12-01')]))
        self.assertIn('Planned end date removed Before 1 December 2025 Latest Blank', show([move('2025-12-01', '')]))

    def test_how_long_a_move_is(self):
        for new, said in (('2026-01-02', '1 day'), ('2026-03-01', '59 days'), ('2026-03-02', '2 months'), ('2027-01-01', '1 year'), ('2027-02-01', '1 year 1 month'), ('2028-12-13', '2 years 11 months')):
            with self.subTest(new=new): self.assertTrue(show([move('2026-01-01', new)]).startswith(f'Planned end date moved {said} later Before'))

    def test_which_change_is_the_main_one(self):
        status, big, small = change('PENDING', 'NOT_STARTED', (NOV, DEC)), move('2027-01-01', '2027-01-31'), move('2027-01-01', '2027-01-30')
        for records, first in (([status, big], 'Planned end date moved 30 days'), ([status, small], 'Status changed'), ([small], 'Planned end date moved 29 days'),
                               ([status, move('', '2027-01-01')], 'Planned end date added'),
                               ([big, move('2027-01-31', '2027-04-30', (NOV, DEC))], 'Planned end date moved 3 months')):
            with self.subTest(first): self.assertTrue(show(records).startswith(first))

    def test_other_changes_are_newest_first(self):
        said = show([change('PENDING', 'NOT_STARTED'), move('2027-05-05', '2027-12-31'), change('NOT_STARTED', 'ACTIVE', (NOV, DEC))])
        self.assertTrue(said.endswith('Other changes Status: Not started → Under construction November to December 2026 Status: Pending → Not started June to November 2026'))
        self.assertNotIn('Other changes', show([move('2027-05-05', '2027-12-31')]))

    def test_latest_is_only_said_of_the_latest_value(self):
        said = show([move('2027-01-01', '2027-06-30'), move('2027-06-30', '2027-07-05', (NOV, DEC))])
        self.assertIn('After 30 June 2027', said); self.assertNotIn('Latest', said)

    def test_two_records_from_one_month_or_two_years(self):
        self.assertIn("DLD's 3 December 2026 and 23 December 2026 records", show([change('PENDING', 'ACTIVE', ('2026-12-03', DEC))]))
        self.assertIn("DLD's December 2026 and January 2027 records", show([change('PENDING', 'ACTIVE', (DEC, '2027-01-08'))]))

    def test_unusual_changes_give_the_reason(self):
        for record, start, why in ((move('2026-01-01', '2027-01-01'), '', 'The date moved by a year or more.'), (move('', '2027-01-01'), '', 'The earlier end date was blank.'),
                                   (move('2027-01-01', ''), '', 'The latest end date is blank.'), (change('ACTIVE', 'FRIEZED'), '', 'This status change is uncommon.'),
                                   (move('2027-01-31', '2027-01-01', start='2027-01-01'), '2027-01-01', 'The end date is not after the start date.')):
            with self.subTest(why):
                said = f'Unusual change. {why} Ask DLD or the developer to confirm.'
                self.assertIn(said, show([record], start=start))
                self.assertIn(said, show([record, move('2027-01-01', '2027-06-30', (NOV, DEC))], start=start))   # also when it is not the main change
        self.assertNotIn('Unusual', show([change('PENDING', 'ACTIVE')]))

    def test_an_end_date_that_has_passed(self):
        said = f'Planned end date has passed Planned end date 31 October 2026 {STILL} DLD last reported 93.3% progress. {NORMAL} {ASK}'
        self.assertEqual(show([late('2026-10-31')], percent=93.29), said)
        self.assertEqual(show([change('PENDING', 'ACTIVE'), late('2026-10-31')], percent=93.29), f'{said} Other changes Status: Pending → Under construction June to November 2026')
        self.assertIn('reported 0% progress', show([late('2026-10-31')], percent=0)); self.assertNotIn('progress', show([late('2026-10-31')], percent=None))

    def test_only_the_record_says_a_date_has_passed(self):
        self.assertNotIn('has passed', show([change('PENDING', 'ACTIVE')], status='ACTIVE', due='2020-01-01', snap=NOV))

    def test_more_than_two_years(self):
        for end, taken, line_shown in (('2024-10-31', NOV, OLD), (NOV.replace('2026', '2024'), NOV, NORMAL), ('2024-11-02', NOV, NORMAL), ('2024-02-29', '2026-02-28', NORMAL), ('2024-02-29', '2026-03-01', OLD)):
            with self.subTest(end=end, taken=taken):
                said = show([late(end, taken)]); self.assertIn(f'{line_shown} {ASK}', said); self.assertEqual((NORMAL in said)+(OLD in said), 1)

    def test_who_to_ask_is_said_once(self):
        for records in ([late('2026-10-01'), move('', '2026-10-01')], [late('2026-10-01'), change('CONDITIONAL_ACTIVATING', 'ACTIVE')], [late('2024-01-01'), move('', '2024-01-01')]):
            said = show(records); self.assertNotIn(ASK, said); self.assertEqual(said.count('Ask '), 1); self.assertEqual((NORMAL in said)+(OLD in said), 1)

    def test_dates_stay_on_one_line(self):
        for records in ([late('2026-10-01'), move('', '2026-10-01'), move('2026-09-20', '2026-10-01', ('2026-12-03', DEC))], [move('2026-01-31', '2026-06-30'), late('2026-06-30')]):
            page = re.sub(r'<style>.*?</style>', '', draw([(records, {})])[0], flags=re.S); date = r'\d{1,2} [A-Z][a-z]+ \d{4}'
            self.assertEqual(len(re.findall(date, page)), len(re.findall(f'<span class="wc-date">{date}</span>', page)))

    def test_a_moved_end_date_that_has_also_passed_keeps_the_line(self):
        big = move('2026-01-31', '2026-06-30')
        for records, due, line in (([big], '2026-06-30', 'This planned end date has passed.'), ([big, change('PENDING', 'ACTIVE')], '2026-06-30', 'This planned end date has passed.'),
                                   ([big, move('2026-06-30', '2026-07-05', (NOV, DEC))], '2026-07-05', 'The planned end date, 5 July 2026, has passed.')):
            with self.subTest(due=due, n=len(records)):
                said = show([late(due), *records], percent=50)
                self.assertTrue(said.startswith('Planned end date moved 5 months later')); self.assertIn(f'{line} {STILL}', said)
                self.assertEqual(said.count('has passed'), 1); self.assertNotIn('progress', said); self.assertNotIn(NORMAL, said)

    def test_the_order_of_the_headlines(self):
        over = late('2026-10-01')
        big, blank, status, small = move('2026-08-01', '2026-10-01'), move('', '2026-10-01', (NOV, DEC)), change('PENDING', 'ACTIVE', (NOV, DEC)), move('2026-09-20', '2026-10-01')
        for records, first in (([over, small, status, blank, big], 'Planned end date moved 2 months'), ([over, small, status, blank], 'Planned end date has passed'),
                                        ([over, small], 'Planned end date has passed'), ([small, status, blank], 'Planned end date added'),
                                        ([small, status], 'Status changed'), ([small], 'Planned end date moved 11 days')):
            with self.subTest(first, n=len(records)): self.assertTrue(show(records).startswith(first))

    def test_text_is_made_safe(self):
        bad = dict(change('PENDING', 'ACTIVE'), old='<img src=x>', new='<b>x')
        for records in ([bad], [bad, move('2027-01-01', '2027-06-30')]):
            page = draw([(records, {})])[0]; self.assertNotIn('<img', page); self.assertNotIn('<b>x', page)


@unittest.skipUnless(NODE, 'needs Node to run page.js')
class RealData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        registry = json.loads((PROJECT/'Data'/'dubai-registry.json').read_text(encoding='utf-8'))
        cls.by = {}
        cls.passed = passed(registry)
        for a in alerts(registry)+cls.passed: cls.by.setdefault(a['number'], []).append(a)
        cls.rows = {r[0]: dict(status=r[4], percent=r[5], start=r[6], due=r[7], snap=r[18]) for r in registry['rows']}
        cls.said = dict(zip(cls.by, map(words, draw([(a, cls.rows[n]) for n, a in cls.by.items()]))))

    def test_every_page_reads_properly(self):
        for n, said in self.said.items():
            with self.subTest(n):
                self.assertNotRegex(said, r'(?i)null|undefined|NaN|Invalid|registry|export|handover|late\b|delay|stall|Unusual change\. Ask')
                self.assertEqual(said.count('Unusual change.'), sum(a['needs_checking'] for a in self.by[n]))

    def test_a_passed_end_date_is_stored_and_said_once(self):
        want = [n for n, p in sorted(self.rows.items()) if p['status'] == 'ACTIVE' and p['due'] and p['due'] < p['snap']]
        self.assertEqual([a['number'] for a in self.passed], want)   # so no project has two
        for n, said in self.said.items():
            with self.subTest(n):
                self.assertEqual(said.count('has passed'), int(n in want)); self.assertLessEqual(said.count(ASK), 1)
                if n not in want: continue
                d = datetime.date.fromisoformat(self.rows[n]['due']); date = f'{d.day} {d:%B %Y}'   # the date is always on the page
                self.assertRegex(said, f'Latest {date}|^Planned end date has passed Planned end date {date} |The planned end date, {date}, has passed')

    def test_project_2951(self):
        record, project = alert('2951', [JUNE, NOV, 'due', '', '2025-12-01'], '2024-01-01'), dict(percent=84.94, start='2024-01-01')   # fixed values, so new DLD data does not break this
        self.assertEqual(show([record, late('2025-12-01')], **project), f'Planned end date has passed Planned end date 1 December 2025 {STILL} DLD last reported 84.9% progress. {NORMAL} '
                         'Other changes Planned end date added: Blank → 1 December 2025 June to November 2026 Unusual change. The earlier end date was blank. Ask DLD or the developer to confirm.')


if __name__ == '__main__': unittest.main()
