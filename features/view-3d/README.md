# 3D view

Shows each project as a simple block on its project page: the outline raised to DLD's planned floors. The look of the block follows the suggested construction stage.

It is not the real design or a measured height.

## What is covered

342 projects: every project with an outline. 339 show a block and 3 show only the flat outline.

| Latest stage | Projects | How the block looks |
|---|---|---|
| `visually complete` | 217 | solid |
| `structure rising` | 35 | see-through, "Part built, height not known" |
| `cleared ground` | 53 | flat outline with a dashed planned shape |
| `unsure` | 37 | dashed planned shape, "Stage not clear" |

Only the flat outline is shown for:

- **1534 and 1774**, a community and a group of townhouses. One block would be wrong for many homes.
- **2209**, because DLD gives no floor count.

A project without an outline has no 3D view. A circle is never drawn as a building.

## Run it

From the main project folder. It needs no extra libraries.

```sh
python -X utf8 features/view-3d/make.py
python -X utf8 Demo/build_site.py --no-photos
python -X utf8 serve.py
```

Open http://127.0.0.1:4861/demo.html, search a number in **DLD data** and look for **3D view**. Turn it by dragging or with the two buttons.

Run `make.py` again when the outlines, the stages or the DLD data change. A test fails when the saved file is out of date.

## Output

`Data/feature-3d.json` has one record for each project. This example has made-up values:

```json
{"number": 1234, "planned_floors": 12, "outline_used": {"method": "OpenStreetMap", "source": "https://...", "source_date": "2026-02-08"},
 "stage": "structure rising", "photo_date": "2025-11-23", "confidence": 0.6, "estimated_part_built": null}
```

- `planned_floors` is DLD's number, or `null` when it is missing or is not a plain number above 0.
- `outline_used` says where the outline came from. The shape itself stays in `Data/feature-outlines.json`, and `page.js` reads it from the page's data, as the map does.
- `stage`, `photo_date` and `confidence` come from the project's latest photo in `Data/feature-stages.json`.
- `estimated_part_built` is 0 for `cleared ground`, 1 for `visually complete` and `null` for anything else. We cannot measure how many floors are up, so it is never a number in between.

## Limits

- **3.5 m for each floor is our assumption.** It is `METRES_PER_FLOOR` in `page.js`, and the page says so.
- **The block goes straight up.** Real towers often stand on a wider base or get narrower, and one outline can hold several buildings.
- **Some outlines follow the whole site,** so the block can look wider than the building.
- **DLD's floor count looks wrong for some projects.** 449, 467, 516, 630, 1371, 1810 and 1814 have 1 or 2 floors, and 2461 has 3, but their own DLD descriptions mention far more. The view uses DLD's number as it is, so these blocks look too low.
- **The stage can be wrong.** It comes from a model that often misses buildings still going up. The page warns when DLD says finished but the stage is earlier, or DLD says active but the stage is `visually complete`.
- No teammate has signed off the outlines yet.

Outlines marked OpenStreetMap are © OpenStreetMap contributors, under the [Open Database Licence](https://www.openstreetmap.org/copyright). The page keeps the credit and links to the source.

## Tests

```sh
cd features/view-3d
python -X utf8 test_view_3d.py
cd ../..
```

The page tests need Node and are skipped without it.
