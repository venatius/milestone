# Worth checking

Shows when a project's status or planned end date changed in the Dubai Land Department (DLD) records, or when the planned end date has passed. The project page shows one card: the main alert, its key facts, a short explanation, any other changes, and a small note.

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

On the site, open **DLD data**, search for a project number, such as 3441, and open it.

After every DLD update, run both files again, in this order:

1. `features/alerts/make.py`
2. `features/developers/make.py`

The developer record reads the alerts file, so it must run second.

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

If DLD's latest status for the project is Finished, the card never leads with an end date change:

- If we saw the status change to Finished, the headline is "Now finished".
- If we did not, it is "Finished", without "Now", because we do not know when it changed. The key fact is the completion date in the DLD record, and it is left out when DLD gives none.
- The end date change goes in **Other changes**, with its "Unusual change" note and the advice.

For every other project, the headline is the first of these that fits:

1. The end date moved by 30 days or more. The latest such move is used.
2. The planned end date has passed: it is before the date of the project's own DLD record, and DLD still lists the project as under construction. We use the record date, not today's date. `make.py` decides this, and `page.js` only reads the record.
3. A blank end date was filled in, or an end date was removed.
4. The status changed. The headline gives the new status, such as "Now finished". It says "Status changed" instead if a later status change exists or the new status is blank.
5. Any smaller change.

Under the headline, from top to bottom:

- **Key facts.** A change shows the value before and the latest one. A passed end date shows the date, the progress DLD last reported and a bar of that progress. When DLD gives no progress, the figure and the bar are left out. A blank is never shown as 0%.
- **One short explanation** when there is something to add, and the "Unusual change" warning when it applies. If the end date moved by 30 days or more and has also passed, the explanation says so. An ordinary end date move says "DLD's records do not give a reason." A status change has no explanation.
- **One line of advice**, in bold, said once for the whole card. It is "Ask DLD or the developer to confirm." when any change on the card is unusual, or "Ask the developer for the current date." when the card leads with a passed end date. Other cards have no advice.
- **Other changes**, one row each, newest first: the change on the left, the months of the two DLD records on the right. A blank date that was filled in shows only the new date.
- **A small note** with the DLD record dates for the main alert, and "DLD dates may be out of date."

A page that leads with a passed end date says "This date is more than 2 years old" when it is more than 2 years before the DLD record date.

The length of a move is rounded to months from 60 days up. Before and latest are under each other on phones, and side by side on wider screens when they fit. The text follows the browser's text size, with the same sizes, dividers and colours as the developer record. A date never splits across two lines: it shrinks if the box is too narrow for it.

## When a change is marked as unusual

The page shows "Unusual change" and the reason, and the advice becomes "Ask DLD or the developer to confirm."

- **The old or new end date is blank.**
- **The end date moved 365 days or more**, later or earlier. We chose a full year because it is easy to understand. It is not a DLD rule. The limit is in both `make.py` and `page.js`, so change both.
- **The new end date is on or before the project's current start date.**
- **The status change is uncommon.** The usual ones are Pending to Not started, Pending to Under construction, Not started to Under construction, and Under construction to Finished.

## Limits

- We only see changes between saved records. If a value changed and changed back in between, we miss it.
- An alert says what changed in the record. It does not say why, and it is not a judgement of the developer.
- The "no visible change" alert is not here yet. It needs the construction stages file.
