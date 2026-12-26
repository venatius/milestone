# Worth checking

Shows when a project's status or planned end date changed in the Dubai Land Department (DLD) records, or when the planned end date has passed. The project page leads with one main change, shown as before and latest, and lists any others below it.

It reads `changes` and `rows` in `Data/dubai-registry.json` and writes `Data/feature-alerts.json`. Changes to progress, start date and completion date, and new projects, are left out.

## Run it

From the main project folder:

```sh
python -X utf8 features/alerts/make.py
python -X utf8 features/alerts/test_alerts.py
python -X utf8 Demo/build_site.py --no-photos
python -X utf8 serve.py
```

The page tests need [Node](https://nodejs.org) and are skipped without it.

On the site, open **DLD data**, search for a project number, such as 3441, and open it. Run `make.py` again each time Elan adds new DLD data.

## What each record holds

| Field | Meaning |
|---|---|
| `number` | DLD project number |
| `change` | `status`, `end date` or `end date passed` |
| `old`, `new` | The values before and after. A blank value is `null` |
| `days_moved` | Days the end date moved. Below zero is earlier. `null` for a status change or a blank date |
| `date` | The saved DLD record where we first saw the change, **not the day it happened** |
| `previous_date` | The saved DLD record before that one |
| `source` | Where the values come from |
| `needs_checking` | `true` when the change is unusual (see below) |

An `end date passed` record is a current fact, not a change. `new` is the end date, `date` is the project's own DLD record date, and `old`, `days_moved` and `previous_date` are `null`. A project has at most one, listed after all the changes.

## What the page shows

The headline is the first of these that fits:

1. The end date moved by 30 days or more. The latest such move is used.
2. The planned end date has passed: it is before the date of the project's own DLD record, and DLD still lists the project as under construction. We use the record date, not today's date. `make.py` decides this, and `page.js` only reads the record.
3. A blank end date was filled in, or an end date was removed.
4. The status changed.
5. Any smaller change.

All other changes go in **Other changes**, one line each, newest first. If the end date moved by 30 days or more and has also passed, one line under the main change says so.

A page that leads with a passed end date also shows the progress DLD last reported, and says that DLD's date may be out of date. If the end date is more than 2 years before the DLD record date, it says that instead. It adds "Ask the developer for the current one", unless an unusual change on the page already says who to ask.

The length of a move is rounded to months, and the exact days are in small text. Before and latest sit side by side when they fit in the alert box, and under each other when they do not. The text follows the browser's text size. A date never splits across two lines: it shrinks if the box is too narrow for it.

## When a change is marked as unusual

The page shows "Unusual change", the reason, and "Ask DLD or the developer to confirm."

- **The old or new end date is blank.**
- **The end date moved 365 days or more**, later or earlier. We chose a full year because it is easy to understand. It is not a DLD rule. The limit is in both `make.py` and `page.js`, so change both.
- **The new end date is on or before the project's current start date.**
- **The status change is uncommon.** The usual ones are Pending to Not started, Pending to Under construction, Not started to Under construction, and Under construction to Finished.

## Limits

- We only see changes between saved records. If a value changed and changed back in between, we miss it.
- An alert says what changed in the record. It does not say why, and it is not a judgement of the developer.
- The "no visible change" alert is not here yet. It needs the construction stages file.
