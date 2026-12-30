# Milestone

Milestone gives off-plan buyers in Dubai a second opinion on construction progress. For each project it puts the Dubai Land Department (DLD) record next to dated satellite evidence. It is a CSIT321 capstone project by Team Origin, University of Wollongong in Dubai.

![The start page: search for a project, with a Sentinel-2 image of Business Bay behind it](Images/site-start.jpg)

## Why it exists

Off-plan buyers pay before a home is built, and mostly rely on what the developer tells them. The public record helps, but it is hard to read and can be out of date. In our DLD files, **247 of the 1,468 projects listed as active were already past their own planned end date**. That does not prove a delay, but it is worth a question. Milestone shows the record, the dated evidence and the questions to ask, and says what it cannot tell.

## What the site has now

- **A map of Dubai** that you can drag and zoom, with every placed project coloured by its DLD status.
- **A page for all 3,502 projects** in our DLD files. It starts with the short answer, what changed between exports, and what to ask next.
- **Alerts and developer records** made only from dated DLD changes.
- **A provisional construction stage** for placed projects. See how well it does below.
- **Compare and watchlist**, saved only in your own browser.
- **Nine areas with satellite data:** Al Furjan, Arjan, Business Bay, Dubai Creek Harbour, Jaddaf Waterfront, Jumeirah Garden City, Jumeirah Village Triangle, Majan and Palm Deira. Projects with a checked position get monthly radar and optical charts.
- **Area timelines** with one Sentinel-2 image a month since early 2016, where cloud allows.
- **A data pipeline** that takes a new DLD file, updates every area, and stops if a check fails.

Positions are points, not plot boundaries. 342 projects also have an outline, from OpenStreetMap or traced from dated satellite photos. It is not a legal boundary either. Projects we could not place are listed without a pin. 18 pins are approximate, and their pages say so. Progress is what DLD reports, not a satellite estimate. There is no completion forecast yet.

![A project page: what DLD says, the end date, what changed, and what satellites can add](Images/site-project.jpg)

![Further down the same page: monthly radar and colour readings, with the DLD dates marked](Images/site-charts.jpg)

## How well it works

| Part | Result | What it means |
|---|---|---|
| Positions | 441 of the 747 projects in the nine areas are on the map | The other 306 are listed without a pin. We do not guess |
| Automatic positions, tested on Al Furjan | Middle error 5 m, largest 50 m, for 45 approved points | The rules were tuned there, so a person still looks at every new point |
| Construction stage | 71 of 87 test photos matched our own labels (82%). Always answering "cleared ground" gets 67% | It found only 3 of 16 photos where a structure was still rising, so it is shown as provisional |
| Forecast | Not built | Nothing on the site predicts a date |

The stage test used 10 projects the model had not seen. The labels have not been checked by a second person yet. Details: [stages](features/stages/README.md) and [positions](PROJECT-DATA-AUTOMATION.md#test-results).

## How it fits together

```mermaid
flowchart LR
  DLD[DLD project files] --> I[Intake and checks]
  I --> P[Positions, looked at by a person]
  S[Sentinel-1 radar and Sentinel-2 colour] --> M[Monthly readings at each position]
  P --> M
  I --> D[(Data/*.json)]
  M --> D
  D --> F[Features: outlines, stages, alerts, developers]
  D --> B[build_site.py]
  F --> B
  B --> W[demo.html]
```

The site is plain HTML, CSS and JavaScript with no framework and no server database. A bad input file stops the pipeline and leaves the old site in place.

## Open the site

You need Python 3.11 or later. Nothing else has to be installed.

```sh
git clone https://github.com/venatius/milestone.git
cd milestone
python -X utf8 Demo/build_site.py --no-photos
python -X utf8 serve.py
```

On a Mac or Linux, use `python3` if `python` is not found. Then open [the local site](http://127.0.0.1:4861/demo.html). The map photos load from Esri, so the map needs internet.

## What is left out, and why

| Not in this repo | Why | Effect |
|---|---|---|
| Esri and Google Earth photos | Their terms do not let us share the files | Project pages link to each dated photo on Esri's own site |
| Raw DLD exports | Large, and one includes escrow account numbers | The project records taken from them are in `Data/` |
| The project database | Built from the raw exports | A full pipeline run needs these files from the team |

**Never commit these.** `.gitignore` blocks them, but a browser upload to GitHub can get around it, so use `git` instead.

## Where things are

| Folder | What it holds |
|---|---|
| `Demo/site/` | The page code: `page.html`, two CSS files, and JavaScript files that run in number order |
| `Demo/pipeline/` | The pipeline, one file per step. `Demo/run_pipeline.py` starts it |
| `Demo/` | The builder, the local update page, the fetch scripts and the tests |
| `features/` | One folder for each team feature. Start from `features/example/` |
| `Data/` | Project records, positions and monthly satellite measurements. `researched-positions.json` also holds points still waiting for a check |
| `Images/Satellite/` | Monthly Sentinel-2 image sheets for each area, and small pictures cut from them by `Demo/make_covers.py` |
| `october-demo/` | The earlier eight-project demo and the proof-of-concept slides, unchanged. Run its scripts from inside that folder |

[Project Data Automation](PROJECT-DATA-AUTOMATION.md) explains each pipeline step, its checks and its test results.

## Run the tests

```sh
pip install -r requirements.txt
python -X utf8 Demo/run_tests.py
```

This runs every test file, four at a time, in about two to four minutes. Tests of the page code need [Node](https://nodejs.org/) and are skipped without it. Some pipeline tests are skipped without the team's database. GitHub runs the same tests on every pull request, on Windows and Linux.

## Working on this project

Never commit or push to `main`. Work on your own branch and open a pull request. It is merged only after the tests pass and a teammate approves it. The [team work guide](TEAM-WORK-GUIDE.md) has the steps and who owns what.

## Prototype

The [Figma prototype](https://www.figma.com/design/E0cxJWhPE9fMSRJM2v79kf/MileStone.?node-id=0-1&t=GwvbJY4YeoBomKh0-1) covers browsing, map and amenities, the Village timeline, project comparison and updates.

## Data sources

- Registry: [Dubai Land Department open data](https://dubailand.gov.ae/en/open-data/real-estate-data/)
- Radar and optical: contains modified Copernicus Sentinel data, read through [Microsoft Planetary Computer](https://planetarycomputer.microsoft.com/catalog)
- Sharp photos and map: Esri World Imagery Wayback, from Vantor (formerly Maxar and DigitalGlobe). See the [export terms](https://www.esri.com/arcgis-blog/products/arcgis-living-atlas/imagery/wayback-export)
- Position checks: © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), Overture Maps and public property pages

This repository does not grant rights to third-party data. No licence has been chosen for our own code yet, so please ask the team before reusing it.

## Use of AI

The prototype was developed by Team Origin with AI coding assistance. The team is responsible for checking data and interpretations.
