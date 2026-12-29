"""Worth checking: status and end date changes between saved DLD records, and planned end dates that have passed."""
import collections, datetime, json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
SOURCE = 'Dubai Land Department (DLD) project records'
FIELDS = {'due': 'end date', 'status': 'status'}   # the only changes used, in the order they are listed for one date
STATUS = {'FINISHED': 'Finished', 'ACTIVE': 'Under construction', 'NOT_STARTED': 'Not started', 'PENDING': 'Pending',   # the names the site already uses
          'CONDITIONAL_ACTIVATING': 'Conditional activation', 'FRIEZED': 'Frozen', 'CANCELLED': 'Cancelled'}
USUAL = {('PENDING', 'NOT_STARTED'), ('PENDING', 'ACTIVE'), ('NOT_STARTED', 'ACTIVE'), ('ACTIVE', 'FINISHED')}
LARGE_MOVE = 365   # days, later or earlier. The team's choice, not a DLD rule. page.js uses the same limit


def status_name(code):
    """The status in plain English. A code we have not seen before is only tidied, not explained."""
    return STATUS.get(code) or (code.replace('_', ' ').capitalize() if code else None)


def days_moved(old, new):
    """Days from the old end date to the new one: more than 0 is later, less than 0 is earlier. None when a date is blank."""
    if not old or not new: return None
    return (datetime.date.fromisoformat(new)-datetime.date.fromisoformat(old)).days


def alert(number, change, start):
    """One alert, or None for a field we do not use. start is the project's current start date, blank when unknown."""
    previous, date, field, old, new = change
    if field not in FIELDS: return None
    old, new, moved = old or None, new or None, None
    if field == 'due':
        moved = days_moved(old, new)
        check = moved is None or abs(moved) >= LARGE_MOVE or bool(start and new <= start)
    else:
        check = (old, new) not in USUAL
        old, new = status_name(old), status_name(new)
    return dict(number=int(number), change=FIELDS[field], old=old, new=new, days_moved=moved, date=date, previous_date=previous, source=SOURCE, needs_checking=check)


def alerts(registry):
    """Every alert, by project number and then newest first."""
    starts = {r[0]: r[6] for r in registry['rows']}   # columns 0 and 6 are number and start, as in features/example/make.py
    order = list(FIELDS.values())
    out = [a for n, changes in registry['changes'].items() for c in changes if (a := alert(n, c, starts.get(int(n))))]
    out.sort(key=lambda a: order.index(a['change']))
    out.sort(key=lambda a: a['date'], reverse=True)
    out.sort(key=lambda a: a['number'])
    return out


def passed(registry):
    """One record for each project whose end date is before the date of its own DLD record, while DLD still lists it as under construction."""
    out = []
    for r in registry['rows']:
        number, status, due, taken = r[0], r[4], r[7], r[18]   # columns, as in features/example/make.py
        if status == 'ACTIVE' and due and taken and due < taken:
            out.append(dict(number=number, change='end date passed', old=None, new=due, days_moved=None, date=taken, previous_date=None, source=SOURCE, needs_checking=False))
    return sorted(out, key=lambda a: a['number'])


def kind(a):
    """The alert type, for the counts."""
    if a['change'] == 'end date passed': return 'end date passed'
    if a['change'] == 'status': return 'status changed'
    if a['days_moved'] is None: return 'end date, was or is blank'
    return 'end date later' if a['days_moved'] > 0 else 'end date earlier'


def main():
    registry = json.loads((PROJECT/'Data'/'dubai-registry.json').read_text(encoding='utf-8'))
    out = alerts(registry)+passed(registry)
    file = PROJECT/'Data'/'feature-alerts.json'
    file.write_text(json.dumps(dict(made_on=datetime.date.today().isoformat(), made_by='features/alerts', projects=out), indent=1, ensure_ascii=False), encoding='utf-8')
    print(f"Saved {file.name}: {len(out)} records for {len({a['number'] for a in out})} projects")
    for name, n in sorted(collections.Counter(map(kind, out)).items()): print(f'  {name}: {n}')
    print(f"  needs_checking: {sum(a['needs_checking'] for a in out)}")


if __name__ == '__main__': main()
