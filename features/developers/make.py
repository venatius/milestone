"""Developer record: the projects we could match to each developer, using the name on each project's public page and not the DLD name."""
import collections, datetime, importlib.util, json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
SOURCE_SITE = 'https://famproperties.com/'   # the only place the public developer names come from

spec = importlib.util.spec_from_file_location('alerts_make', HERE.parent/'alerts'/'make.py')   # both files are called make.py
alerts = importlib.util.module_from_spec(spec); spec.loader.exec_module(alerts)


def name_source(project):
    """The public page that names the developer, or None."""
    return next((url for _, url in project['links'] if url.startswith(SOURCE_SITE)), None)


def same_company(groups):
    """Public name: the name to show. Each group needs a source and the person who approved it."""
    shown = {}
    for g in groups:
        if len(g.get('names') or []) < 2 or not all(g.get(k) for k in ('show', 'source', 'approved_by', 'approved_on')):
            raise SystemExit(f'same-company.json: a group needs two or more names, show, source, approved_by and approved_on: {g}')
        for n in g['names']:
            if n in shown: raise SystemExit(f'same-company.json: {n} is in two groups')
            shown[n] = g['show']
    return shown


def first_seen(registry):
    """Function giving the date of the first saved DLD record that has a project."""
    new = {int(n): c[1] for n, changes in registry['changes'].items() for c in changes if c[2] == 'new project'}
    oldest = min((c[0] for changes in registry['changes'].values() for c in changes), default=None)
    return lambda n: new.get(n, oldest)


def moved(changes, compared):
    """Days from the first end date to the last one. 0 when it did not move. None with one DLD record, or when a blank date leaves nothing to compare."""
    if not compared: return None
    dates = sorted((a for a in changes if a['change'] == 'end date'), key=lambda a: a['date'])
    full = [a for a in dates if a['days_moved'] is not None]
    if full: return alerts.days_moved(full[0]['old'], full[-1]['new'])
    return None if dates else 0


def developers(projects, registry, alert_records, left_out=(), groups=()):
    """Every developer we could match, by name, and how many projects were left out for each reason."""
    if alert_records != alerts.alerts(registry)+alerts.passed(registry):
        raise SystemExit('Data/feature-alerts.json does not match Data/dubai-registry.json. Run features/alerts/make.py first')
    rows, seen, shown = {r[0]: r for r in registry['rows']}, first_seen(registry), same_company(groups)
    by = collections.defaultdict(list)
    for a in alert_records: by[a['number']].append(a)
    out, why = collections.defaultdict(list), collections.Counter()
    for p in sorted(projects, key=lambda p: p['number']):
        n, source = p['number'], name_source(p)
        reason = 'no public developer name' if not p.get('developer') else 'no source for the name' if not source else 'left-out.json' if n in left_out else None
        if reason: why[reason] += 1; continue
        r = rows[n]   # columns: 4 status, 7 end date, 13 DLD developer, 18 date of the DLD record
        compared = bool(seen(n) and seen(n) < r[18])
        out[shown.get(p['developer'], p['developer'])].append(dict(
            number=n, page=p['id'], name=p['name'], status=alerts.status_name(r[4]), end_date=r[7] or None, end_date_passed=any(a['change'] == 'end date passed' for a in by[n]),
            days_moved=moved(by[n], compared), history_from=seen(n) if compared else None, registered_under=registry['developer'][r[13]] or None, record_date=r[18], name_source=source))
    return [record(name, out[name]) for name in sorted(out, key=lambda x: (x.lower(), x))], why


def record(name, projects):
    count = lambda test: sum(map(test, projects))
    history = [p for p in projects if p['history_from']]
    finished, active = count(lambda p: p['status'] == 'Finished'), count(lambda p: p['status'] == 'Under construction')
    return dict(name=name, dld_names=sorted({p['registered_under'] for p in projects if p['registered_under']}), project_numbers=[p['number'] for p in projects],
                matched=len(projects), finished=finished, under_construction=active, other_status=len(projects)-finished-active,
                end_date_passed=count(lambda p: p['end_date_passed']), with_history=len(history),
                moved_later=count(lambda p: (p['days_moved'] or 0) > 0) if history else None, moved_earlier=count(lambda p: (p['days_moved'] or 0) < 0) if history else None,
                history_from=min((p['history_from'] for p in history), default=None), history_to=max((p['record_date'] for p in history), default=None), news=[], projects=projects)


def read(path): return json.loads(path.read_text(encoding='utf-8'))


def load():
    """The inputs of developers(), from the files in the repo."""
    data = PROJECT/'Data'
    return dict(projects=[p for f in sorted(data.glob('community-*.json')) for p in read(f)['projects']], registry=read(data/'dubai-registry.json'),
                alert_records=read(data/'feature-alerts.json')['projects'], left_out={p['number'] for p in read(HERE/'left-out.json')['projects']}, groups=read(HERE/'same-company.json')['groups'])


def main():
    inputs = load(); out, why = developers(**inputs)
    file = PROJECT/'Data'/'feature-developers.json'
    file.write_text(json.dumps(dict(made_on=datetime.date.today().isoformat(), made_by='features/developers', developers=out), indent=1, ensure_ascii=False), encoding='utf-8')
    total = lambda k: sum(d[k] or 0 for d in out)
    print(f"Saved {file.name}: {total('matched')} projects under {len(out)} developer names")
    for k in ('finished', 'under_construction', 'other_status', 'end_date_passed', 'moved_later', 'moved_earlier', 'with_history'): print(f'  {k}: {total(k)}')
    print(f"  names with one project: {sum(d['matched'] == 1 for d in out)}")
    print(f"Left out: {len(inputs['registry']['rows'])-total('matched')} of {len(inputs['registry']['rows'])} projects")
    print(f"  outside our nine areas: {len(inputs['registry']['rows'])-len(inputs['projects'])}")
    for name, n in sorted(why.items()): print(f'  {name}: {n}')


if __name__ == '__main__': main()
