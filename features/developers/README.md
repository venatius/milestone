# Developer record

Shows what else a project's developer has built, from the projects we could match: how many are finished or under construction, how many planned end dates have passed, and how many moved.

It writes `Data/feature-developers.json` from `Data/community-*.json`, `Data/dubai-registry.json` and `Data/feature-alerts.json`.

## Why we do not group by DLD name

In the full Dubai Land Department (DLD) file, the developer is usually the master developer or land owner. For example, 79 Al Furjan projects with a public developer name share one DLD name but have 36 different public names. So we use the name on each project's public page (fam Properties), and leave the DLD name in each project's own "DLD record" section, as "Developer on record".

The 23 December 2026 DLD file has a different developer field, in English, that often names the project's own company. It covers only 409 projects, all starting in 2026, so we do not use it for matching yet.

## Run it

From the main project folder:

```sh
python -X utf8 features/alerts/make.py
python -X utf8 features/developers/make.py
python -X utf8 features/developers/test_developers.py
python -X utf8 Demo/build_site.py --no-photos
python -X utf8 serve.py
```

The page tests need [Node](https://nodejs.org) and are skipped without it. On the site, open **DLD data**, search for a project number, such as 1513, and open it.

After every DLD update, run both files again, in this order:

1. `features/alerts/make.py`
2. `features/developers/make.py`

The second one reads the alerts file, and stops if it is out of date.

## Which projects are left out

A project is left out, and gets no section, when:

- it has no public developer name. This includes every project outside our nine areas
- its name has no link to a public page
- it is in `left-out.json`, because its public name and DLD company differ and we have no source that links them.

## What the page shows

- The developer's name, how many projects we matched, and what that covers: only projects in our nine areas whose public page names this developer, not the developer's full record. With one matched project, that text and one sentence replace the rest.
- **Finished**, **Under construction**, and how many of those are past their planned end date. The third number is hidden at 0.
- A bar with one piece for each project. A project past its planned end date gets its own colour, so the amber pieces and the dark pieces together make "Under construction".
- One line for other statuses, whether any project under construction is past its planned end date, and moved end dates.
- The project list, closed at first. A project past its planned end date shows "Was planned for Aug 2026". Every other project, finished or not, shows "Planned for Dec 2027".
- A small note with the dates of the DLD records we used, and where the developer's name comes from.

### When a planned end date counts as passed

Both must be true:

- DLD lists the project as under construction
- its planned end date is before the date of its own DLD record.

We do **not** compare it with today, because DLD may have marked the project as finished after our record. The alerts use the same rule. The count changes only when new DLD data is added and both `make.py` files are run again.

For example, Binghatti Hillcrest (4105) is planned for 31 December 2026 and its DLD record is from 1 November 2026, so it is not counted as passed. It will count once we have a DLD record from 1 January 2027 or later that still lists it as under construction.

## Joining two names

Similar names stay separate. To join them, add a group to `same-company.json` with a source that proves they are the same company:

```json
{"names": ["Name A", "Name B"], "show": "Name A", "source": "https://...", "approved_by": "Aayush", "approved_on": "2027-01-20"}
```

## What each record holds

| Field | Meaning |
|---|---|
| `name` | The developer's public name |
| `dld_names` | DLD names its projects are registered under. **Not** other names of the developer |
| `project_numbers`, `matched` | The projects we could match, and how many |
| `finished`, `under_construction`, `other_status` | These add up to `matched` |
| `end_date_passed` | Projects with an "end date passed" alert |
| `with_history` | Projects in two or more saved DLD records |
| `moved_later`, `moved_earlier` | Projects whose end date moved. `null` when no project has history |
| `history_from`, `history_to` | The first and last DLD records compared. `null` when no project has history |
| `news` | Empty for now |
| `projects` | One record for each project, with its source link |

In `projects`, `days_moved` counts from the first end date to the last. It is `null` with only one DLD record, or when the end date was blank before or after.

## Limits

- We looked in nine areas only, so a developer may have many more projects.
- Our saved DLD records start in June 2026, and most stop on 1 November 2026. We cannot see earlier changes.
- There is no score. In most finished projects the DLD completion date is the same as the end date, so it proves nothing.
- Public names can be wrong or out of date.
