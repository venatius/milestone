"""The private "Update data" page: runs Demo/run_pipeline.py from the browser instead of a terminal.

serve.py passes /update and /api/update/... here. It works only on this computer (127.0.0.1).
It adds no update logic of its own: the page and the command run the same pipeline and the same checks.
"""
import datetime as dt
import json
import re
import shutil
import sqlite3
import subprocess
import sys
import threading
from contextlib import closing
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

HERE = Path(__file__).resolve().parent
LIMIT = 40_000_000   # bytes. A full DLD export is about 3 MB
STEPS = {'2': 'Find the project locations', '3': 'Get new satellite data', '4': 'Measure change for the charts', '5': 'Get dated photos'}


class Refused(Exception):
    """The request cannot be done. The text is shown to the person."""


class Updater:
    def __init__(self, project=HERE.parent, cache=None, script=None):
        self.project, self.data = Path(project), Path(project)/'Data'
        self.cache = Path(cache or Path.home()/'.milestone-cache')
        self.script = Path(script or HERE/'run_pipeline.py')
        self.lock = threading.Lock()
        self.staged = None   # a checked file that waits for a run
        self.run = None

    # ---------------------------------------------------------------- the DLD file

    def rows(self, sql, *values):
        path = self.data/'milestone.db'
        if not path.exists():
            return []
        with closing(sqlite3.connect(path, timeout=10)) as db:
            db.row_factory = sqlite3.Row
            return [dict(r) for r in db.execute(sql, values)]

    def loaded(self, taken, size):
        """True when this date is saved with at least as many records read straight from DLD."""
        return bool(self.rows('select 1 from snapshots where taken=?', taken)) and self.rows('select count(*) n from projects where taken=? and (seen is null or seen=taken)', taken)[0]['n'] >= size

    def take_file(self, name, body, modified=''):
        """Check a dropped file and keep it outside Data until the pipeline has accepted it."""
        if not body.strip():
            raise Refused('This file is empty.')
        from pipeline.common import real_date
        from pipeline.intake import read_dld
        today = dt.date.today().isoformat()
        named = re.search(r'20\d\d-\d\d-\d\d', name)
        day = named[0] if named else modified if re.fullmatch(r'20\d\d-\d\d-\d\d', modified) else today
        folder = self.cache/'uploads'
        folder.mkdir(parents=True, exist_ok=True)
        path = folder/f'projects-{day}.csv'
        with self.lock:
            if self.busy():
                raise Refused('An update is running. Wait until it finishes.')
            self.staged = None
            path.write_bytes(body)
            try:
                found, taken, missing, broken = read_dld(path)
            except (UnicodeDecodeError, ValueError, LookupError, TypeError, AttributeError) as why:
                raise Refused('This file could not be read as a DLD projects CSV.') from why
            except Exception as why:   # csv.Error
                raise Refused(f'This file could not be read as a CSV: {why}') from why
            if missing:
                raise Refused('This is not the DLD projects file. Missing columns: '+', '.join(missing))
            if not found:
                raise Refused('The file has no projects in it.')
            if not real_date(taken):
                raise Refused(f'The date in this file or its name is not a real day: {taken or "none"}.')
            if taken > today:
                raise Refused(f'The file is dated {taken}, which is in the future. Check its name.')
            if taken != day:   # the full export carries its own date
                path = path.replace(folder/f'projects-{taken}.csv')
            known = self.loaded(taken, len(found))
            newest = (self.rows('select max(taken) t from snapshots') or [{'t': None}])[0]['t']
            self.staged = dict(path=str(path), name=name[:120], taken=taken, projects=len(found), known=known, older=bool(newest and taken < newest),
                               partial=not any(r['project_id'] for r in found))
        return self.staged

    def keep_file(self, run):
        """Once the pipeline has saved the records, the file joins Data. A file it refused never does."""
        s = run['file']
        if not s or run['kept'] or not self.loaded(s['taken'], s['projects']):
            return
        source, goal = Path(s['path']), self.data/Path(s['path']).name
        if goal.exists() and goal.read_bytes() != source.read_bytes():
            goal = self.data/f"projects-{s['taken']}-{dt.datetime.now():%H%M%S}.csv"
        if not goal.exists():
            shutil.copy2(source, goal)
        run['kept'] = goal.name

    # ---------------------------------------------------------------- running the pipeline

    def busy(self):
        return bool(self.run and self.run['running'])

    def start(self, publish, reviewed=None):
        with self.lock:
            if self.busy():
                raise Refused('An update is already running.')
            args = [] if publish else ['--no-publish']
            if reviewed is not None:
                args += self.review_args(reviewed)
            use = self.staged if self.staged and not self.staged['known'] else None
            if use:
                args += ['--dld', use['path']]
            names = [c['name'] for c in json.loads((self.data/'pipeline-communities.json').read_text(encoding='utf-8'))]
            plan = [dict(n='1', name='Read and check the DLD file', group='')]
            plan += [dict(n=n, name=text, group=c) for c in names for n, text in STEPS.items()]
            plan += [dict(n='6', name='Build and check the new site', group=''), dict(n='7', name='Publish to the local site' if publish else 'Finish without publishing', group='')]
            for s in plan:
                s.update(state='waiting', checks=[], at=None, end=None)
            process = subprocess.Popen([sys.executable, '-X', 'utf8', '-u', str(self.script), '--cache', str(self.cache), *args], cwd=self.project, text=True, encoding='utf-8', errors='replace',
                                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            self.run = dict(running=True, publish=publish, started=dt.datetime.now().isoformat(timespec='seconds'), ended=None, steps=plan, result='', outcome='', report='', file=use, kept='')
            threading.Thread(target=self.follow, args=(process, self.run), daemon=True).start()

    def review_args(self, reviewed):
        """Every new location needs an answer from the person before anything is published."""
        fine, hold = ({int(n) for n in reviewed.get(k, [])} for k in ('fine', 'hold'))
        new = {p['number']: p for p in self.new_places()}
        if reviewed.get('look') != self.look():
            raise Refused('The locations changed after this page was loaded. Reload the page and look at the photos again.')
        if not new or fine | hold != set(new) or fine & hold:
            raise Refused('Choose "Looks right" or "Hold" for every new location first.')
        if any(not new[n]['photo'] for n in fine):
            raise Refused('A location without a photo can only be held.')
        return ['--looked', self.look()]+(['--hold', ','.join(map(str, sorted(hold)))] if hold else [])

    def follow(self, process, run):
        """Turn the pipeline's printed lines into the steps shown on the page. Lines from areas that run together start with the area's name."""
        now, last = {}, ''   # the step each area is on. '' is the program itself
        steps, areas = run['steps'], {s['group'] for s in run['steps']} - {''}
        def finish(s, second):
            if s and s['state'] == 'running':
                s.update(state='done', end=second)
        try:
            for line in process.stdout:
                line = line.rstrip()
                area, _, rest = line.partition(' | ')
                area, text = (area, rest) if area in areas else ('', line)
                step = re.match(r'(\d)\. [^:]+?(?:: (.+?))?   \[(\d+) s\]$', text)
                ended = re.match(r'Finished: (.+?)   \[(\d+) s\]$', text)
                check = re.match(r'   (PASS|WARN|STOP)  (.+)$', text)
                if step:
                    group = step[2] if step[2] in areas and step[1] in STEPS else ''
                    finish(now.get(area), int(step[3]))
                    now[area] = next((s for s in steps if s['n'] == step[1] and s['group'] == group), now.get(area))
                    now[area].update(state='running', at=int(step[3]))
                    if step[1] == '2':
                        self.keep_file(run)
                elif ended:
                    finish(now.get(area), int(ended[2]))
                elif check and now.get(area):
                    now[area]['checks'].append([check[1].lower(), check[2]])
                    if check[1] == 'STOP':
                        now[area].update(state='stopped')
                elif line.startswith('Report: '):
                    run['report'] = line[8:].replace('\\', '/')
                elif re.match(r'(Stopped|Published|Checked)\b', line):
                    run['result'] = line
                last = line.strip() or last
            process.stdout.close()
            code = process.wait()
            self.keep_file(run)
        except Exception as why:   # the page must never wait for ever
            code, last = 1, str(why)
            process.stdout.close()
            process.wait()
        run['result'] = run['result'] or f'The program ended early: {last}'
        new = code != 0 and 'Every new position has been looked at once' in run['result']
        run['outcome'] = 'review' if new else 'stopped' if code else 'published' if run['publish'] else 'checked'
        total = int((dt.datetime.now()-dt.datetime.fromisoformat(run['started'])).total_seconds())
        for s in steps:
            if s['state'] == 'running':
                s.update(state='stopped' if code else 'done', end=total)
            elif s['state'] == 'stopped':
                s['end'] = s['end'] or total
                if new:
                    s['state'] = 'waits'
        if run['kept']:
            self.staged = None
        run['ended'] = dt.datetime.now().isoformat(timespec='seconds')
        run['running'] = False

    # ---------------------------------------------------------------- what the page shows

    def look(self):
        """The code of the photo sheets that are on the page now."""
        from pipeline.checks import sheet_code, shown_places
        slugs = [c['slug'] for c in json.loads((self.data/'pipeline-communities.json').read_text(encoding='utf-8'))]
        return sheet_code({k: v for s in slugs for k, v in shown_places(self.cache/'waiting', s).items()})

    def new_places(self):
        """Automatic locations that no person has looked at yet, with their newest close-up photo."""
        from locate_projects import metres
        path = self.cache/'waiting'/'look-notes.json'   # a first look at the photos. It never answers for the person
        notes = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
        out = []
        for com in json.loads((self.data/'pipeline-communities.json').read_text(encoding='utf-8')):
            wait = {r['number']: dict(r, spot=(r['lon'], r['lat'])) for r in self.rows('''select x.number, x.lon, x.lat, p.name_en, p.name_ar from positions x join projects p on p.number=x.number
                        and p.taken=(select max(taken) from snapshots) where x.level<>'review' and x.looked is null and coalesce(nullif(p.master,''), p.area)=? order by x.number''', com['master'])}
            path = self.cache/'waiting'/f"community-{com['slug']}.json"   # new areas are not in Data until they are published
            if not wait:
                continue
            saved = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'projects': [], 'photos': {'sites': {}}}
            made = {p['number']: p for p in saved['projects'] if p['point'] and metres(p['point'], (wait.get(p['number']) or {}).get('spot') or (0, 0)) < 15}   # a photo of an old point is not shown
            for n, r in wait.items():
                p = made.get(n)
                sheet = saved['photos']['sites'].get(p['id']) if p else None
                photo = None
                if sheet and sheet.get('close') and (path.parent/'images'/sheet['close']['file']).is_file():
                    count = len(sheet['dates'])
                    photo = dict(file='/update/waiting/'+sheet['close']['file'], columns=sheet['columns'], count=count, index=count-1, date=sheet['dates'][-1]['date'],
                                 ring=round((240 if p['kind'] == 'Community' else 60)/sheet['close']['span']*100, 1))
                out.append(dict(number=n, name=p['name'] if p else r['name_en'] or r['name_ar'], community=com['name'], photo=photo, note=notes.get(str(n)) if photo else None,
                                facts=dict(status=p['status'], percent=p['percent'], start=p['start']) if p else None))
        return out

    def state(self):
        busy = self.busy()
        latest = self.rows('select taken, rows from snapshots order by taken desc limit 1')
        info = dict(run=self.run, file=self.staged, latest=None, changes=None, places=[], last=None)
        if latest:
            taken = latest[0]['taken']
            previous = self.rows('select max(taken) t from snapshots where taken<?', taken)[0]['t']
            full = self.rows('select max(taken) t from snapshots s where not exists (select 1 from projects p where p.taken=s.taken and p.seen<>s.taken)')[0]['t']
            info['latest'] = dict(taken=taken, projects=latest[0]['rows'], previous=previous, full=full)
            info['changes'] = dict(counts=self.rows('select field, count(*) n from changes where taken=? group by field order by n desc', taken),
                                   rows=[] if busy else self.rows('''select c.number, c.field, c.old, c.new, coalesce(nullif(p.name_en,''), p.name_ar) name, coalesce(nullif(p.master,''), p.area) master from changes c
                                       join projects p on p.number=c.number and p.taken=c.taken where c.taken=? and c.field in ('new project','status','due','percent')
                                       order by case c.field when 'new project' then 0 when 'status' then 1 when 'due' then 2 else 3 end, c.number''', taken))
            home = {c['master']: c['prefix'] for c in json.loads((self.data/'pipeline-communities.json').read_text(encoding='utf-8'))}
            for r in info['changes']['rows']:
                r['page'] = f"{home.get(r['master'], 'd')}-{r['number']}"
            info['last'] = (self.rows('select finished, result, community from runs order by started desc limit 1') or [None])[0]
        if not busy:
            info['places'] = self.new_places()
            info['look'] = self.look() if info['places'] else ''
        return info


# ---------------------------------------------------------------- web requests

UPDATER = Updater()


def reply(handler, code, body, kind='application/json; charset=utf-8'):
    raw = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode('utf-8')
    handler.send_response(code)
    handler.send_header('Content-Type', kind)
    handler.send_header('Content-Length', str(len(raw)))
    handler.send_header('X-Frame-Options', 'DENY')
    handler.end_headers()
    if handler.command != 'HEAD':
        handler.wfile.write(raw)


def local(handler, change=False):
    """Only this computer's own page may ask. Another website open in the same browser must not start a run."""
    host = handler.headers.get('Host', '')
    if host not in {f'{name}:{handler.server.server_port}' for name in ('127.0.0.1', 'localhost')}:
        return False
    return not change or (handler.headers.get('Origin') == f'http://{host}' and handler.headers.get('X-Milestone') == 'update')


def get(handler, name):
    """Answer a page or state request. Returns False when the address is not ours."""
    picture = re.fullmatch(r'update/waiting/(ms-[a-z0-9-]+\.jpg)', name)
    if name not in ('update', 'api/update/state') and not picture:
        return False
    if not local(handler):
        reply(handler, 403, {'error': 'This page works only on this computer.'})
    elif picture:
        path = UPDATER.cache/'waiting'/'images'/picture[1]
        reply(handler, 200, path.read_bytes(), 'image/jpeg') if path.is_file() else reply(handler, 404, {'error': 'Not found.'})
    elif name == 'update':
        style = '<style>'+''.join(f.read_text(encoding='utf-8') for f in sorted((HERE/'site').glob('*.css')))+'</style>'   # same look as the site
        reply(handler, 200, (HERE/'update-page.html').read_text(encoding='utf-8').replace('@@STYLE@@', style).encode('utf-8'), 'text/html; charset=utf-8')
    else:
        reply(handler, 200, UPDATER.state())
    return True


def post(handler):
    url = urlsplit(handler.path)
    try:
        size = int(handler.headers.get('Content-Length', ''))
    except ValueError:
        size = -1
    if not local(handler, change=True):
        handler.rfile.read(max(0, min(size, 1_000_000)))   # an unread body would cut the connection before the answer arrives
        handler.close_connection = True
        return reply(handler, 403, {'error': 'This page works only on this computer.'})
    if not 0 <= size <= LIMIT:
        handler.close_connection = True
        return reply(handler, 413, {'error': 'The file is too large to be the DLD projects file.'})
    body = handler.rfile.read(size)
    try:
        if url.path == '/api/update/file':
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            UPDATER.take_file(q.get('name', ''), body, q.get('modified', ''))
        elif url.path in ('/api/update/run', '/api/update/publish'):
            ask = json.loads(body or b'{}')
            if url.path.endswith('publish'):
                UPDATER.start(True, {'fine': ask['fine'], 'hold': ask['hold'], 'look': ask.get('look')})
            else:
                UPDATER.start(ask['publish'] is True)
        else:
            return reply(handler, 404, {'error': 'Not found.'})
        reply(handler, 200, UPDATER.state())
    except Refused as why:
        reply(handler, 409, {'error': str(why)})
    except ModuleNotFoundError as why:
        reply(handler, 500, {'error': f'A Python package is missing: {why.name}. Install it, then try again.'})
    except (ValueError, KeyError, TypeError, AttributeError):
        reply(handler, 400, {'error': 'The request could not be read.'})
