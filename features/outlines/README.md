# Project outlines

The shape of each project on the ground, so a project is more than one point. The stage model and the 3D view use these shapes.

342 projects have one:

| Area | With an outline | On the map |
|---|---|---|
| Al Furjan | 78 | 105 |
| Arjan | 40 | 42 |
| Business Bay | 124 | 133 |
| Dubai Creek Harbour | 15 | 23 |
| Jaddaf Waterfront | 10 | 13 |
| Jumeirah Garden City | 9 | 19 |
| Jumeirah Village Triangle | 32 | 46 |
| Majan | 10 | 14 |
| Palm Deira | 24 | 46 |

- **221 come from OpenStreetMap**, where volunteers drew them. `make.py` lists them.
- **121 were traced for the team** from dated satellite photos on Esri's Wayback site, because nobody had mapped them. They are in `traced.json`. `certain` is false for the 29 where some edges were hard to see, so check those first.

Every shape was compared with a satellite photo before it was added: 5 October 2025 for Dubai Creek Harbour, Jaddaf Waterfront and Majan, and 23 November 2025 for the rest. If one looks wrong, tell Elan.

These have no outline yet:

- **Al Furjan, still empty sand:** 3516, 3611, 3755, 3766, 3824, 4196, 4316.
- **Al Furjan, approximate location only:** 1283, 1959, 2257, 2273, 2337, 2338, 2362, 2570, 2667, 3508, 3779, 3844, 3845, 3873, 4356.
- **Al Furjan, edges not clear:** 1661, 1686, 2261 and 2262 (villa phases), and 1917 (the public shape covers only part of the building).
- **Arjan:** 4208 is still empty sand. The point for 2115 sits on a school, so its location needs fixing first.
- **Business Bay, location or match not proven:** 72, 287 and 2568. The points for 621 and 1309 (The Sterling) look shifted onto the building next door.
- **Business Bay, no shape of their own:** 1726 and 1746 (Aykon City) share one shape. The shape for 3585 does not match the site. 4489 is still empty sand.
- **Dubai Creek Harbour:** 2111, 2135, 2193 and 2551 are groups of blocks with no clear line between them. 2174, 2191 and 2614 have edges or a match that is not proven. 4098 is still empty sand.
- **Jaddaf Waterfront:** 3527 and 4378, not clear which site. 4434, no plot edge yet.
- **Jumeirah Garden City, not clear which building or plot:** 3046, 3059, 3075, 3250, 3644, 3720, 4114 and 4331. The points for 3553 and 3596 sit in the same plot.
- **Jumeirah Village Triangle:** 807, 2212, 2636, 2774, 3015 and 3094, the base is hidden by a leaning tower or a shadow. 3183, 3298 and 3443 (Luminar Towers) have no visible line between them. 1722 and 2255 have public shapes that cover only part of the building. 3482, 3639 and 4018, not clear which plot.
- **Majan:** 2852, the base is hidden. 3013, the point is between two buildings. 4104 and 4399 are still empty sand.
- **Palm Deira, no plot edge yet or not clear which plot:** 3322, 3830, 3874, 3885, 3887, 4011, 4014, 4061, 4066, 4127, 4157, 4189, 4194, 4224, 4251, 4276, 4388 and 4453.
- **Palm Deira, site edges not clear:** 3042, 3811, 4026 and 4059.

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
