# Construction stages

Who's responsible

- Construction stage detection: Rayyan
- Stage labels: Rayyan
- Model and testing: Rayyan

Suggests the visible construction stage of a project on the date of each satellite photo. 30 projects are labelled. A small model learns from 20 of them, and the other 10 test it.

Each photo was labelled in three passes against the stage definitions. The labels have not been independently checked.

**Status: tested and shown as provisional.** The final test was run once, on 27 December 2026. The model, labels, settings and split have not been changed since. On 28 December 2026 `Data/feature-stages.json` was rebuilt with corrected photo dates. The final test was not run again.

## Stages

| Stage | Meaning |
|---|---|
| `cleared ground` | open ground, no structure visible |
| `structure rising` | foundations or an unfinished building visible |
| `visually complete` | finished roof and outside, no visible work |
| `unsure` | blurred, hidden or between stages |

`cleared ground` includes untouched sand and excavation. It does not mean work has started. These are visible stages only, not official progress.

Names, definitions and all thresholds are in `settings.py`. `page.js` repeats the names and definitions, and a test checks that they match.

## Labels

| File | Holds |
|---|---|
| `labels-building.json` | 180 labels for the 20 building projects |
| `labels-test.json` | 90 labels for the 10 test projects. Do not open it before the final test |

Check that a file is valid. The messages never show a stage:

```sh
python -X utf8 features/stages/labels.py features/stages/labels-building.json
```

### The labelling page

```sh
python -X utf8 features/stages/label.py            # 3 pilot projects, 27 photos
python -X utf8 features/stages/label.py --unlock   # all 30 projects, 270 photos
```

It opens at http://127.0.0.1:4862 on your own computer and needs no extra libraries. It starts empty and never shows the saved labels. **Save my file** downloads `labels-new.json`, which Git ignores. If a stage name or definition changes, the page asks for the affected photos again.

## Photo dates

Five photos of the 30 chosen projects had a different capture date at the plot than in the area files:

| Project | Release | Was | Now |
|---|---|---|---|
| 2044, 2154, 2608, 2669 | 2026-01-29 | 2025-04-08 | 2025-02-20 |
| 3109 | 2022-10-12 | 2021-04-20 | 2021-07-05 |

These dates are now fixed in the shared area files, along with the dates of 160 other photos used here. The photo links elsewhere on the website show the corrected dates too.

`date-corrections.json` is now empty. If a date is wrong again, add an entry with `number`, `release`, `was` and `photo_date`, and remove it once the area files are right. A test fails when a correction is no longer needed.

## Test the model

These need `pip install -r requirements.txt`.

```sh
python -X utf8 features/stages/check_signals.py   # needs no labels
python -X utf8 features/stages/evaluate.py        # the 20 building projects
python -X utf8 features/stages/make.py --final    # writes Data/feature-stages.json
```

`USE_CHANGE_FROM_START` in `settings.py` was set to `False` from the building results, before the final test. The two versions did about equally well across the stages, so the simpler one is used.

`evaluate.py --final` scores the 10 test projects. It has been run once. Do not tune anything from its result. The saved `Data/feature-stages.json` was made with `make.py --final`, so it includes the test projects. The model still learns only from the 20 building projects.

### Results on the 20 building projects

Each project was left out in turn. 175 photos are scored, because 5 are labelled `unsure`. Scores say how often the model matches our labels, not real-world accuracy.

| | Without change from start | With change from start | Always the most common stage |
|---|---|---|---|
| All photos | 124 of 175 (71%) | 123 of 175 (70%) | 107 of 175 (61%) |
| Average over the three stages | 55% | 56% | 33% |
| `cleared ground` | 94 of 107 (88%) | 93 of 107 (87%) | 107 of 107 (100%) |
| `structure rising` | 3 of 26 (12%) | 7 of 26 (27%) | 0 of 26 (0%) |
| `visually complete` | 27 of 42 (64%) | 23 of 42 (55%) | 0 of 42 (0%) |
| Answered `unsure` | 19 | 9 | 0 |
| Too little satellite data | 0 | 0 | 0 |

The model misses most `structure rising` photos in both versions.

### Final result on the 10 test projects

The model had never seen these projects. 87 photos are scored, because 3 are labelled `unsure`. The building column repeats the chosen version from above.

| | Building projects | Test projects | Always the most common stage, on the test projects |
|---|---|---|---|
| All photos | 124 of 175 (71%) | 71 of 87 (82%) | 58 of 87 (67%) |
| Average over the three stages | 55% | 67% | 33% |
| `cleared ground` | 94 of 107 (88%) | 57 of 58 (98%) | 58 of 58 (100%) |
| `structure rising` | 3 of 26 (12%) | 3 of 16 (19%) | 0 of 16 (0%) |
| `visually complete` | 27 of 42 (64%) | 11 of 13 (85%) | 0 of 13 (0%) |
| Answered `unsure` | 19 | 7 | 0 |
| Too little satellite data | 0 | 0 | 0 |

This says how often the model matches our labels, not real-world accuracy. **It is weak evidence:** there are only 10 test projects, and only 3 of them have a `visually complete` photo. The higher score than on the building projects may be down to which projects were picked.

- The model often misses buildings that are still going up. It found 3 of 16 `structure rising` photos, and called 6 of them `visually complete`.
- When it said `visually complete`, it matched our label 11 of 17 times.
- On photos involving a new radar satellite, it matched 4 of 9. That is too few to show why.

## How the model works

- **Input:** the middle value of the last 3 radar and optical scenes from the 4 months up to the photo date: VV and VH radar, vegetation, bare soil and brightness. It is tested with and without how far each has moved since the site's first 12 valid scenes.
- **Not used:** the photo date, year or order, DLD data, the project number and the area.
- **Method:** logistic regression. It gives each visible stage a score, and the scores add up to 1.
- **Answer:** the best stage, `unsure` when its score is below 0.5, or `null` when there is too little data. Gaps are never filled in.
- **Confidence:** the score of the best stage. It is not a proven chance of being right.
- **Compared with:** always picking the most common stage. Every score says how often the model matches our labels. It is not real-world accuracy.

## The 30 projects

`projects.json` was fixed on 27 December 2026, before labelling. It holds 20 projects from Al Furjan and 10 from Arjan: 20 for building and 10 for the test. A fixed hash picked them, with 15 active and 15 finished. All photos of a project stay on one side, and the signal circles do not overlap. `choose.py` will not run again while the file exists.

## Output

`Data/feature-stages.json` has one record for each project and photo:

```json
{"number": 1234, "stage": null, "photo_date": "2025-10-05", "confidence": null}
```

`stage` is one of the four names above or `null`. `confidence` is a number from 0 to 1, or `null` when `stage` is `null`. `example-stages.json` has 5 real projects in this format, with no stages in it. Every covered project includes its last two usable photo dates, for the "no visible change" alert.

`make.py` covers every project with a location, with or without an outline, and lists what it skipped and why.

## Known problems

These are in the `Data/feature-stages.json` made on 28 December 2026. It was rebuilt with corrected photo dates, and the final test was not run again:

- **49 projects that DLD lists as active show `visually complete`** as their latest stage. Some may be right, but the model also gives this answer for buildings that are still going up. The project page opens with "The model and DLD disagree". It also says so when DLD reports 0% progress and the model sees a structure.
- **40 of the 441 projects go from `visually complete` back to `cleared ground`** on a later photo. At least one of those stages may be wrong, and the project page says so.
- **21 projects that DLD lists as finished show an earlier stage** as their latest one: 10 `cleared ground` and 11 `structure rising`. For 17 of them the page says that the suggested stage may be wrong. For the other 4 it says that the latest photo is from before the completion date.
- **Most `structure rising` photos are missed:** the model found 3 of 16 in the final test.
- **For the alerts:** do not treat a backwards change as real. It is more likely a mistake by the model than a change on the site.

## Limits

- **Signals come from a circle around the project point, not the outline.** The circle is usually 30 m in radius, so it can include a neighbour or miss part of the site.
- Radar starts in February 2017, so photos before 2019 are not used.
- The first 12 scenes may already include construction. `check_signals.py` and `evaluate.py` flag this from radar alone. It is a clue, not proof.
- Late 2025 photos involve a new radar satellite, Sentinel-1C. Results for those photos are shown separately.
- 15 Al Furjan projects have only an approximate location. They are included, and the project page says "approximate location".
- No teammate has signed off the outlines yet.
- 10 test projects give only a rough result.
- Most projects in `Data/feature-stages.json` were never labelled, so nobody has compared their stages with a photo.

## Tests

```sh
cd features/stages
python -X utf8 test_stages.py
cd ../..
```

All labels and signals in the tests are fake. One test needs Node and is skipped without it.
