# Project outlines

The shape of each project on the ground, so a project is more than one point. The stage model and the 3D view use these shapes.

The first 10 come from OpenStreetMap, where volunteers drew them and gave them the project's name. Five projects are finished and five are under construction. Each shape was compared with a satellite photo before it was added. If you see one that looks wrong, tell Elan. More are added in batches.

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

Projects: 1370, 1699, 3511, 2472, 2991, 1492, 2188, 2621, 2815 and 3041.

Tell Elan which are right and which are wrong. Elan records it, for example:

```sh
python -X utf8 features/outlines/make.py --checked Rayyan 1370 1699
```

## Limits

- An outline is what someone drew on a public map. It is not a legal plot boundary.
- Some follow the building and some follow the whole site, so do not compare their areas.
- Do not match by link alone. For example, the shape linked to Al Furjan Package 4 is one house, not the project.

Shapes © OpenStreetMap contributors, under the [Open Database Licence](https://www.openstreetmap.org/copyright).
