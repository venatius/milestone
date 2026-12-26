# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Milestone is a CSIT321 capstone project (Team Origin). It shows Dubai Land Department (DLD) records beside dated satellite evidence for Dubai off-plan projects. It is a shared, public team repository. Treat positions and interpretations as claims the team must check.

## Commands

Python 3.11+. `pip install -r requirements.txt` covers the pipeline and tests.

```sh
python -X utf8 Demo/build_site.py --no-photos     # Data/ + Demo/site-template.html -> demo.html and demo-dubai.js (both gitignored)
python -X utf8 serve.py                           # http://127.0.0.1:4861/demo.html and /update
python -X utf8 Demo/test_pipeline.py              # 13 tests are skipped without the team's database
python -X utf8 Demo/test_update_page.py
python -X utf8 Demo/run_pipeline.py --no-publish  # needs a DLD export, the database and the photo files from the team
```

## Architecture

- **`Demo/site-template.html`** holds all the page code. `Demo/build_site.py` puts one JSON payload into its single `@@DATA@@` placeholder. A change to the payload needs matching changes in both files. `demo-dubai.js` holds the registry-only projects.
- **`--no-photos`** sets `photos: false` in the payload. The page then links to Esri instead of showing photo files. Without the flag, the builder stops if a photo is missing. Any new use of a photo must handle both cases (`PHOTOS` in the template).
- **`Demo/run_pipeline.py`** runs seven steps: intake, locate, satellite, measure, photos, build, publish. Read `PROJECT-DATA-AUTOMATION.md` before changing it, and run both test files after.
- **`Data/community-<area>.json`** is written by the pipeline, one file per area. `Data/pipeline-communities.json` lists the areas. Do not edit the community files by hand.
- **`Data/researched-positions.json`** holds points found on public pages, each with its sources. A person must still look at each point on a dated photo before it is published. Never approve positions on someone's behalf.
- **`serve.py`** listens on this computer only and serves a fixed list of files. The `/update` page has no login, so never put it online.
- **`october-demo/`** is the earlier eight-project demo. It is kept as it was: run its scripts from inside that folder.

## Never commit

- Esri or Google Earth images. Only the `ms-s2-*.jpg` Sentinel-2 sheets are allowed.
- Raw DLD exports. One includes escrow account numbers.
- Databases, keys, private notes or course files.

`.gitignore` blocks most of these, but a browser upload to GitHub bypasses it.

## Conventions

- Match the style of the file you edit and do not reformat it.
- Never invent coordinates, dates, measurements, stages or accuracy. Show a gap as a gap.
- Never bypass the DLD "I am not a robot" check.
- Never call a developer a fraud. Show dated facts.
- Third-party data keeps its own terms, and the repo grants no rights to it.
