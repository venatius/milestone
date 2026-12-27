# Construction stages

Suggests the visible construction stage of a project on the date of each satellite photo. People label 30 projects, a small model learns from 20 of them, and the other 10 test it.

**Status: ready for the pilot labels.** There are no labels, no trained model and no accuracy result yet.

## Stages

| Stage | Meaning |
|---|---|
| `cleared ground` | open ground, no structure visible |
| `structure rising` | foundations or an unfinished building visible |
| `visually complete` | finished roof and outside, no visible work |
| `unsure` | blurred, hidden or between stages |

`cleared ground` includes untouched sand and excavation. It does not mean work has started. These are visible stages only, not official progress.

Names, definitions and all thresholds are in `settings.py`. `page.js` repeats the names and definitions, and a test checks that they match.

## Label

You need Python 3.11 or later, an internet connection for Esri's site, and no extra libraries. Run from the main project folder:

```sh
python -X utf8 features/stages/label.py rayyan
```

Use your own name: `rayyan` or `aayush`. The page opens at http://127.0.0.1:4862 and works only on your computer.

1. Open the photo on Esri and compare it with the outline.
2. Choose a stage. For cleared ground, also answer "Any sign of work?".
3. Choose **Save my file** at the end of each session. It downloads `labels-<name>.json`.

The page first shows 3 pilot projects (27 photos). Stop there. After Rayyan unlocks the rest, add `--unlock` to the same command to see all 30 projects (270 photos). Always use the same browser, because your answers are kept in it.

If a stage name or definition changes, the page asks for the affected photos again.

### Aayush: label without touching the satellite or records branch

This makes a separate folder that is not on any branch:

```sh
cd milestone
git fetch origin
git worktree add --detach ../milestone-labels origin/satellite
cd ../milestone-labels
python -X utf8 features/stages/label.py aayush
```

To bring in a newer version later, run `git fetch origin` and `git switch --detach origin/satellite` inside `milestone-labels`.

Send `labels-aayush.json` to Rayyan privately, not through GitHub. Do not look at each other's files until both of you have finished.

## Compare

Put both files in `features/stages/`. Git ignores them there. Rayyan adds them to Git later, once both people have finished.

```sh
python -X utf8 features/stages/labels.py features/stages/labels-rayyan.json
python -X utf8 features/stages/compare.py features/stages/labels-rayyan.json features/stages/labels-aayush.json
```

The first command checks one file. The second shows the agreement and lists every difference in `labels-differences.json`. Agree each one together and write the stage in `settled`, then run it again. It writes `labels-agreed.json` only when nothing is left to settle.

## Test the model

These need `pip install -r requirements.txt` and `labels-agreed.json`.

```sh
python -X utf8 features/stages/check_signals.py   # needs no labels
python -X utf8 features/stages/evaluate.py        # the 20 building projects
python -X utf8 features/stages/make.py            # writes Data/feature-stages.json
```

After reading the results on the building projects, set `USE_CHANGE_FROM_START` in `settings.py`. `make.py` and `--final` stop until it is set.

`evaluate.py --final` scores the 10 test projects. Only Rayyan asks for it, once, when nothing will change any more. `make.py` leaves the test projects out unless it also gets `--final`.

## How the model works

- **Input:** the middle value of the last 3 radar and optical scenes from the 4 months up to the photo date: VV and VH radar, vegetation, bare soil and brightness. It is tested with and without how far each has moved since the site's first 12 valid scenes.
- **Not used:** the photo date, year or order, DLD data, the project number and the area.
- **Method:** logistic regression. It gives each visible stage a score, and the scores add up to 1.
- **Answer:** the best stage, `unsure` when its score is below 0.5, or `null` when there is too little data. Gaps are never filled in.
- **Confidence:** the score of the best stage. It is not a proven chance of being right.
- **Compared with:** always picking the most common stage.

## The 30 projects

`projects.json` was fixed on 27 December 2026, before anyone labelled. It holds 20 projects from Al Furjan and 10 from Arjan: 20 for building and 10 for the test. A fixed hash picked them, with 15 active and 15 finished. All photos of a project stay on one side, and the signal circles do not overlap. `choose.py` will not run again while the file exists.

## Output

`Data/feature-stages.json` has one record for each project and photo:

```json
{"number": 1234, "stage": null, "photo_date": "2025-10-05", "confidence": null}
```

`stage` is one of the four names above or `null`. `confidence` is a number from 0 to 1, or `null` when `stage` is `null`. `example-stages.json` has 5 real projects in this format, with no stages in it. Every covered project includes its last two usable photo dates, for the "no visible change" alert.

`make.py` covers every project with a location, with or without an outline, and lists what it skipped and why.

## Limits

- **Signals come from a circle around the project point, not the outline.** The circle is usually 30 m in radius, so it can include a neighbour or miss part of the site.
- Radar starts in February 2017, so photos before 2019 are not used.
- The first 12 scenes may already include construction. `check_signals.py` and `evaluate.py` flag this from radar alone. It is a clue, not proof.
- Late 2025 photos involve a new radar satellite, Sentinel-1C. Results for those photos are shown separately.
- 15 Al Furjan projects have only an approximate location. They are included and listed.
- No teammate has signed off the outlines yet.
- 10 test projects can show only a rough accuracy.

## Tests

```sh
cd features/stages
python -X utf8 test_stages.py
cd ../..
```

All labels and signals in the tests are fake. One test needs Node and is skipped without it.
