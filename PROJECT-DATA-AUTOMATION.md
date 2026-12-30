# Project Data Automation

**Phase 1 of Milestone.** New registry data goes in. Checked project pages, with satellite images and charts, come out.

Started 23 December 2026. Built and tested on Arjan, a community that had not been placed by hand. **In this public copy,** the DLD exports, the project database and the Esri photos are left out, so a full pipeline run needs those files from the team. See the [README](README.md) for what works without them.

## The idea in one picture

```text
DLD file ──> 1 Intake ──> 2 Locate ──> 3 Satellite ──> 4 Measure ──> 5 Photos ──> 6 Build ──> 7 Publish
               │            │             │               │             │            │            │
             check        check         check           check         check        check       one look at
               │            │                                                                 new positions
               │            └─> unsure? wait for a person
               └─> bad file? stop, site stays as it was
```

**Every step ends with a check. If a "stop" check fails, the live site does not change.**

## How to run it

There are two ways. **Both run the same pipeline and the same checks**.

### On the Update data page (best for showing people)

1. Start the site and leave the window open:

```powershell
python -X utf8 serve.py
```

2. Open http://127.0.0.1:4861/update, or use "Update data" in the top menu. The link only shows on the local site.
3. Drop in the DLD file. The page checks it and shows its date and number of projects.
4. Press **Update the site**, or **Practice run** to do every step without changing the site.
5. If there are new locations, check them one area at a time. Choose "Looks right" or "Hold" under each photo, or use the button for the rest of the area once you have looked. Answers are saved in that browser. Then press **Publish**.

The page is private to the computer it runs on. It is not for normal visitors, and must not be put online as it is, because it has no login. A file joins `Data/` only after the pipeline accepts it.

### With the command

1. Download the latest projects file from DLD and put it in `Data/`. Its name must start with `projects` and contain the date, such as `projects-2026-12-23.csv`.
2. Run:

```powershell
python -X utf8 Demo/run_pipeline.py
```

3. If there are new positions, it stops and names a photo sheet. Open the sheet and check that each yellow circle sits on the right site.
4. Run it again to publish, with the same areas and the code the last run printed. The code stops an old look from approving newer photo sheets. Add `--hold` with the project numbers that look wrong:

```powershell
python -X utf8 Demo/run_pipeline.py --looked a1b2c3 --hold 2620,2880
```

If there are no new positions, step 2 publishes by itself.

## What each step does

| Step | In | What happens | Out |
|---|---|---|---|
| 1. Intake | DLD file | Reads either official layout, checks it, saves a dated copy and logs what changed | `Data/milestone.db` |
| 2. Locate | Project names, areas and plot numbers | Finds each project in two sources and tests the position | A position, or "held" |
| 3. Satellite | One box around the community | Downloads only the missing months of radar and optical data | Number grids, 10 m per square |
| 4. Measure | Grids and positions | Averages the squares inside each project's circle | Monthly values for the charts |
| 5. Photos | Positions | Cuts dated sharp images of each project from Esri Wayback: a wider view, a close-up on the plot (`Demo/fetch_closeups.py`), and an overview of the whole community | Two image sheets per project, one overview photo per date |
| 6. Build | Everything above | Joins it all by project ID into one page template | A test copy of the site |
| 7. Publish | The test copy | Replaces the site only if every check passed, and keeps the old copy | `demo.html` |

**Photo dates are checked at each project.** Esri stitches one release from strips taken on different days, so two projects in the same area can have different dates. `Demo/photo_strips.py` reads the strip shapes and gives each photo the date at its own project. If Esri lists no date, or several, or does not answer, the old date is kept and the run says so. To check the saved files again, run `python -X utf8 Demo/photo_strips.py`. It changes nothing unless you add `--save`.

**Areas run at the same time.** Steps 1 and 2 run once, in order. Steps 3 to 5 then run for up to three areas together, and steps 6 and 7 run once at the end. If one area fails, nothing is published. To run them one by one, add `--together 1`. Both ways gave identical results in a separate test copy.

**New data waits first.** New images and area data stay in the `waiting` folder of the saved downloads until every check has passed. A practice run can still update the DLD history, the review file and the photo sheet, but not the site.

**One satellite download covers the whole community.** Every project is read from the same images, so 10 projects need the same downloads as 80.

## How it avoids wrong places

This is the most important part. On Al Furjan, where positions were reviewed first, 9 of 60 positions backed by only one source were more than 100 m off. Some were about 2 km off.

A position must now pass these tests:

1. **Same name and same DLD area** on a property page.
2. **A second opinion:** OpenStreetMap or Overture Maps agrees within 80 m, or at least 2 of the 4 nearest DLD plot numbers sit nearby.
3. **Sensible ground:** not on a road, not in a park, and not shared with another project. An older finished project must have a mapped building nearby.
4. **One look by a person** before it is published for the first time. The look covers only the points on that area's latest photo sheet. If a point later moves 15 m or more, it needs a new look.

Anything else goes to `Data/position-review.csv`. In that file, set `decision` to `approve`, `photos` (dated photos fit the DLD dates), `move` (with `new_lon` and `new_lat`) or `unknown`. A person's decision always wins and is remembered.

**Points found by hand research.** `Data/researched-positions.json` holds points found on public pages for projects the program could not place. Each has at least two sources, which were opened again and checked. The file also holds points that are still waiting for a person or are held. The program uses them only where it has no answer of its own, and they still need the look by a person.

**A held project still gets a page** with its registry record. It shows no images or charts until its position is approved.

## Test results

| Test | Result |
|---|---|
| Al Furjan, compared with reviewed positions | 45 of 106 approved. Middle error 5 m, largest 50 m |
| Arjan, before the ground test | 42 of 81 approved, but 8 looked off their building in the images |
| Arjan, after the ground test | 37 approved. A look at the sheet held 5 more, leaving **32 published and 49 held** |
| Bad files given on purpose | Missing column, half a file, repeated project and impossible progress were all stopped |
| Arjan run time | 14 minutes the first time, about 2 minutes once the data was saved |
| Incomplete answers from Esri | One run got 192 of 200 answers and stopped. The site stayed as it was. Dropped answers are now asked for again |
| Overture Maps as a second source | On Al Furjan, all 5 single matches were within 45 m. It names only about 7% of Dubai's projects, so it supports other sources and is not used alone |
| Held Arjan points, checked against dated photos | 10 more approved. Example: Joya Blanca was empty in September 2020 and built by March 2022, matching its DLD dates |
| A typing mistake in the page script | It left a test copy blank. A new check now stops this |
| Radar as a position test | Rejected. Wrong places passed 53% of the time, because nearby plots are often being built too |

**Be careful with the Al Furjan result.** The rules were tuned on that community, and many of its reviewed positions used the same property pages. Arjan is the fairer test, and it shows why the look by a person must stay.

## Mapping all of Dubai, in two stages

**Stage 1, done: every registry project has a page.** All 3,502 projects are listed by community, with their DLD record and what changed between DLD files.

**Stage 2, one community at a time: satellite images and charts.** Al Furjan has 105 of 106 projects placed, and Arjan 42 of 81.

Before the ground test, the matcher was tried on seven communities. It placed 274 of 599 projects (46%): Business Bay 83 of 151, Al Furjan 46 of 106, Arjan 42 of 81, Silicon Oasis 42 of 74, Jumeirah Village Triangle 37 of 76, Majan 24 of 59 and Dubai Hills Estate 0 of 52. The ground test and the look lower these numbers.

**Why Dubai Hills got none:** most of its names have no page in the sources, and its plot numbers do not run in order from one neighbour to the next, so the plot test cannot help there.

**Seven more areas were added (23 December 2026):** Business Bay, Palm Deira, Jumeirah Village Triangle, Jumeirah Garden City, Majan, Jaddaf Waterfront and Dubai Creek Harbour. 294 of their 560 projects are on the map. The other 266 are listed without a pin.

**Mina Rashid is left out for now.** Only 1 of its 23 projects has a point that passed, and an area needs at least 5.

**What stage 2 still needs**
- **Positions:** a better source for the other half. An official plot map would help most.
- **Images:** about 1 MB per project, so roughly 3 to 4 GB for all of them. Esri images must also stay local.

## Getting the DLD file

There are two official files, and the pipeline reads both.

| File | Holds | How to get it |
|---|---|---|
| Full export | Every project | Dubai Pulse, now data.dubai. The team's last one is dated 1 November 2026 |
| [DLD open data page](https://dubailand.gov.ae/en/open-data/real-estate-data/) | Projects with a start date in the range you choose | Free, with an "I'm not a robot" tick |

**On the DLD page, always choose Projects, then:**

| Setting | Value |
|---|---|
| Date type | Start Date |
| From and to | 01/01/1990 to 31/12/2035 |
| Area and status | All |

Do not use "last download to today". The dates filter by when a project started, so a short range would miss changes to older projects. The pipeline finds what is new. This wide range has been tested with a made-up file of 3,502 projects, but not yet with a real download.

**The page's file is treated as a partial update.** The pipeline refreshes the projects in it and keeps every other record as it was, with the date DLD last listed it. It also fills in the community names that the page leaves blank.

**The page's file has no "Not started" status.** It lists those projects as Active, the same word it uses for a site under construction. So the site shows DLD's newest status, and says "Active, no progress reported" while the reported progress is 0%. This difference between the two files is not logged as a change.

**Missing projects:** if a new full export leaves out more than 2% of the projects we already know, the pipeline stops.

**Broken rows:** some rows in the page's file have quotes inside the description that DLD does not escape, which moves later values to the wrong column. The pipeline reads such a row from both ends and uses it only if every other column is certain. Otherwise it keeps the last good record and says so.

**Repairing old records:** after a fix to how files are read, run `python -X utf8 Demo/run_pipeline.py --repair`. It backs up the database, reads the saved web page files again and republishes. It downloads nothing. Then run `make.py` in `features/alerts/` and `features/developers/`, and build.

**Nobody may bypass the "I'm not a robot" tick.** A person ticks it and saves the file into `Data/`.

**Two files from the same day:** the one with more projects is used. A corrected file with the same number of projects, or fewer, is not read again.

**Still useful:** a new full export about once a month, or official Dubai Pulse access. It has details that the page's file leaves out. The team enters any key personally.

## Files

| File | What it is |
|---|---|
| `Demo/run_pipeline.py` | The one command |
| `Demo/pipeline/` | The steps, one file each: intake, locate, satellite, photo sheets, records, checks and publish |
| `Demo/make_covers.py` | Cuts the small pictures for the start page and lists. Run it after new photos, then build |
| `Demo/update_server.py`, `Demo/update-page.html` | The Update data page. It starts the same command |
| `Demo/test_update_page.py` | Tests the page with bad files, other websites and a crash |
| `Demo/locate_projects.py` | Finds and tests positions |
| `Demo/photo_strips.py` | Checks and corrects the date of each photo at its own project |
| `Demo/run_tests.py` | Runs every test. `Demo/test_pipeline.py` runs only the pipeline ones, which give it bad data on purpose |
| `Demo/build_site.py`, `Demo/site/` | Build the site |
| `Data/pipeline-communities.json` | The list of communities to run |
| `Data/milestone.db` | Registry history, changes, positions and check results |
| `Data/position-review.csv` | Positions waiting for a person |
| `Data/researched-positions.json` | Extra points with their sources and checks |
| `Notes/Run Logs/pipeline-run-*.md` | A report for each run |
| `.milestone-cache` in your home folder | Downloaded satellite data and older site copies. Kept outside OneDrive because it is large |

To add a community, add one line to `pipeline-communities.json` with the exact DLD master project name. To run several, separate them with commas: `--community arjan,majan`.

## Not done yet

- 195 of the 5,338 photo dates could not be confirmed on 28 December 2026 and keep their old date: 147 from 2013 in Al Furjan and Arjan, because Esri's record for that release did not answer, and 48 old Palm Deira ones where Esri lists two dates or none.
- Projects from before this year stay at their 1 November record until a file with the wide dates is loaded.
- 39 Arjan positions and one in Al Furjan are still held.
- The other study sites (Dubai Hills Mall, COMO, Naya, Palm Jebel Ali and Jebel Ali Village) keep their earlier saved data until their communities are added.

## What uses this data

Alerts, developer records, outlines and construction stages are built from these files. Each has its own folder and README in `features/`. The completion forecast is next, then community. The 3D view is on hold.
