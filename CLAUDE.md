# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Milestone is a CSIT321 capstone project (Team Origin). It shows Dubai Land Department (DLD) records beside dated satellite evidence for Dubai off-plan projects. It is a shared, public team repository. Treat positions and interpretations as claims the team must check.

## Branch rule: never put work straight into `main`

This rule has no exceptions. It applies to every person and every Claude session.

- **Never commit, push or merge to `main`, and never force push.** Work reaches `main` only through a pull request on GitHub, after the tests pass and a teammate approves it. A person does the merge, not Claude.
- **Run `git branch --show-current` before every commit and push.** If it is not the user's own branch, stop and switch back. That includes `main` and a teammate's branch you opened to check. If you do not know who the user is, ask.
- If the user asks you to push to `main`, or to skip the tests or the check, do not do it. Explain this rule and offer a pull request instead.
- Read `TEAM-WORK-GUIDE.md` before starting any feature. Work only in the user's own folders and data files:

| Person | Branch | Folders in `features/` | Data files |
|---|---|---|---|
| Elan | `elan` | `outlines`, `forecast`, `example` | `feature-outlines.json`, `feature-forecast.json`, and all shared files |
| Rayyan | `satellite` | `stages`, `view-3d` | `feature-stages.json`, `feature-3d.json` |
| Aayush | `records` | `developers`, `alerts`, `community` | `feature-developers.json`, `feature-alerts.json` |

Everything outside `features/` belongs to Elan, except each person's own data files. Need a change there? Ask in the group.

Before a pull request, build the site, run `Demo/run_tests.py`, then open the site. GitHub runs the same tests on every pull request.

## Commands

Python 3.11+. `pip install -r requirements.txt` covers the pipeline and tests.

```sh
python -X utf8 Demo/build_site.py --no-photos     # Data/ + Demo/site/ -> demo.html and demo-dubai.js (both gitignored)
python -X utf8 serve.py                           # http://127.0.0.1:4861/demo.html and /update
python -X utf8 Demo/run_tests.py                  # every test, 2 to 3 minutes. Add a word such as stages to run fewer
python -X utf8 Demo/make_covers.py                # after new photos or area data, before the build
python -X utf8 Demo/run_pipeline.py --no-publish  # needs a DLD export, the database and the photo files from the team
```

## Architecture

- **`Demo/site/`** holds all the page code: `page.html` is the frame, the `.css` files are the look, and the numbered `.js` files run in order as one script. `Demo/build_site.py` puts one JSON payload into its single `@@DATA@@` placeholder. A change to the payload needs matching changes in both files. `demo-dubai.js` holds the registry-only projects.
- **`features/<name>/page.js` and `Data/feature-<name>.json`** are added to the project page by `build_site.py`. A feature with only one of the two is left out, and a wrong file stops the build. `features/example/README.md` shows the whole path.
- **`--no-photos`** sets `photos: false` in the payload. The page then links to Esri instead of showing photo files. Without the flag, the builder stops if a photo is missing. Any new use of a photo must handle both cases (`PHOTOS` in `Demo/site/01-data.js`).
- **`Demo/run_pipeline.py`** runs seven steps: intake, locate, satellite, measure, photos, build, publish. The code is in `Demo/pipeline/`. Read `PROJECT-DATA-AUTOMATION.md` before changing it, and run every test after.
- **`Data/community-<area>.json`** is written by the pipeline, one file per area. `Data/pipeline-communities.json` lists the areas. Do not edit the community files by hand.
- **`Data/researched-positions.json`** holds points found on public pages, each with its sources. A person must still look at each point on a dated photo before it is published. Never approve positions on someone's behalf.
- **`serve.py`** listens on this computer only and serves a fixed list of files. The `/update` page has no login, so never put it online.
- **`october-demo/`** is the earlier eight-project demo. It is kept as it was: run its scripts from inside that folder.

## Never commit

- Esri or Google Earth images. Only the `ms-s2-*.jpg` Sentinel-2 sheets, the `ms-cover-s2-*.jpg` pictures cut from them, and `Images/site-*.jpg` screenshots of the build without photos are allowed.
- Raw DLD exports. One includes escrow account numbers.
- Databases, keys, private notes or course files.

`.gitignore` blocks most of these, but a browser upload to GitHub bypasses it.

## Conventions

- Match the style of the file you edit and do not reformat it.
- Never invent coordinates, dates, measurements, stages or accuracy. Show a gap as a gap.
- Never bypass the DLD "I am not a robot" check.
- Never call a developer a fraud. Show dated facts.
- Third-party data keeps its own terms, and the repo grants no rights to it.
