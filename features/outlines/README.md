# Project outlines

The shape of each project on the ground, so a project is more than one point. The stage model and the 3D view use these shapes.

246 projects have one: 78 of the 105 on the map in Al Furjan, 40 of the 42 on the map in Arjan, 124 of the 133 on the map in Business Bay and 4 in other areas. More are added in batches, one area at a time.

- **189 come from OpenStreetMap**, where volunteers drew them. `make.py` lists them.
- **57 were traced by the team** from dated satellite photos on Esri's Wayback site, because nobody had mapped them. They are in `traced.json`. `certain` is false for the few where some edges were hard to see.

Every shape was compared with the photo of 23 November 2025 before it was added. If one looks wrong, tell Elan.

These have no outline yet:

- **Al Furjan, still empty sand:** 3516, 3611, 3755, 3766, 3824, 4196, 4316.
- **Al Furjan, approximate location only:** 1283, 1959, 2257, 2273, 2337, 2338, 2362, 2570, 2667, 3508, 3779, 3844, 3845, 3873, 4356.
- **Al Furjan, edges not clear:** 1661, 1686, 2261 and 2262 (villa phases), and 1917 (the public shape covers only part of the building).
- **Arjan:** 4208 is still empty sand. The point for 2115 sits on a school, so its location needs fixing first.
- **Business Bay, location or match not proven:** 72, 287 and 2568. The points for 621 and 1309 (The Sterling) look shifted onto the building next door.
- **Business Bay, no shape of their own:** 1726 and 1746 (Aykon City) share one shape. The shape for 3585 does not match the site. 4489 is still empty sand.

## Run it

```sh
pip install -r requirements.txt
python -X utf8 features/outlines/make.py
cd features/outlines
python -X utf8 test_outlines.py
cd ../..
```

## How to check the outlines

Build and open the site as the main README shows. Then, for each project:

1. Search its number in **DLD data** and open it.
2. In **Project outline**, choose **See it on the map**.
3. Check that the yellow line goes around the right building or site, and the whole of it.

Tall buildings lean in satellite photos, so the roof can sit outside the line. Compare the line with the bottom of the building.

Tell Elan which are right and which are wrong. Elan records it, for example:

```sh
python -X utf8 features/outlines/make.py --checked Rayyan 1370 1699
```

## Limits

- An outline is drawn from a photo or copied from a public map. It is not a legal plot boundary.
- Some follow the building and some follow the whole site, so do not compare their areas.
- Do not match by link alone. For example, the shape linked to Al Furjan Package 4 is one house, not the project.

Shapes marked OpenStreetMap are © OpenStreetMap contributors, under the [Open Database Licence](https://www.openstreetmap.org/copyright).
