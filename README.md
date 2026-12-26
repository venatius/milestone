# Milestone

Milestone gives off-plan buyers in Dubai a second opinion on construction progress. For each project it puts the Dubai Land Department (DLD) record next to dated satellite evidence. It is a CSIT321 capstone project by Team Origin, University of Wollongong in Dubai.

## What the site has now

- **A map of Dubai** that you can drag and zoom, with every placed project coloured by its DLD status.
- **A page for all 3,502 projects** in our DLD files, with what changed between exports.
- **Nine areas with satellite data:** Al Furjan, Arjan, Business Bay, Dubai Creek Harbour, Jaddaf Waterfront, Jumeirah Garden City, Jumeirah Village Triangle, Majan and Palm Deira. Projects with a checked position get monthly radar and optical charts.
- **Area timelines** with one Sentinel-2 image a month since 2016, where cloud allows.
- **A data pipeline** that takes a new DLD file, updates every area, and stops if a check fails.

Positions are points, not plot boundaries. 125 projects also have an outline, from OpenStreetMap or traced from dated satellite photos. It is not a legal boundary either. Projects whose position is not proven are listed without a pin. Progress is what DLD reports, not a satellite estimate. There is no construction-stage model or completion forecast yet.

## Open the site

You need Python 3.11 or later. Nothing else has to be installed.

```sh
git clone https://github.com/venatius/milestone.git
cd milestone
python -X utf8 Demo/build_site.py --no-photos
python -X utf8 serve.py
```

Then open [the local site](http://127.0.0.1:4861/demo.html). The map photos load from Esri, so the map needs internet.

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
| `Demo/` | The site template, the builder, the pipeline and the tests |
| `features/` | One folder for each team feature. Start from `features/example/` |
| `Data/` | Project records, positions and monthly satellite measurements. `researched-positions.json` also holds points still waiting for a check |
| `Images/Satellite/` | Monthly Sentinel-2 image sheets for each area |
| `october-demo/` | The earlier eight-project demo and the proof-of-concept slides, unchanged. Run its scripts from inside that folder |

[Project Data Automation](PROJECT-DATA-AUTOMATION.md) explains each pipeline step, its checks and its test results.

## Run the tests

```sh
pip install -r requirements.txt
python -X utf8 Demo/test_pipeline.py
python -X utf8 Demo/test_update_page.py
python -X utf8 Demo/test_features.py
```

Without the team's database, 13 of the pipeline tests are skipped.

## Working on this project

Never commit or push to `main`. Work on your own branch and open a pull request. It is merged only after the tests pass and a teammate approves it. The [team work guide](TEAM-WORK-GUIDE.md) has the steps and who owns what.

## Prototype

The [Figma prototype](https://www.figma.com/design/E0cxJWhPE9fMSRJM2v79kf/MileStone.?node-id=0-1&t=GwvbJY4YeoBomKh0-1) covers browsing, map and amenities, the Village timeline, project comparison and updates.

## Data sources

- Registry: [Dubai Land Department open data](https://dubailand.gov.ae/en/open-data/real-estate-data/)
- Radar and optical: contains modified Copernicus Sentinel data, read through [Microsoft Planetary Computer](https://planetarycomputer.microsoft.com/catalog)
- Sharp photos and map: Esri World Imagery Wayback, from Vantor (formerly Maxar and DigitalGlobe). See the [export terms](https://www.esri.com/arcgis-blog/products/arcgis-living-atlas/imagery/wayback-export)
- Position checks: © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), Overture Maps and public property pages

This repository does not grant rights to third-party data.

The prototype was developed by Team Origin with AI coding assistance. The team is responsible for checking data and interpretations.
