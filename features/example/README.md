# Example feature

This shows how a feature gets onto the project page. It is only an example and never appears on the normal site.

## See it work

Run these from the main project folder:

```sh
python -X utf8 features/example/make.py
python -X utf8 Demo/build_site.py --no-photos --example
python -X utf8 serve.py
```

`make.py` prints five project numbers. On the site, open **DLD data**, search for one of them and open it. The **Example feature** section is near the bottom of the page.

To take the example off again, build without `--example`.

## Make your own

1. Copy the three files `make.py`, `page.js` and `test_example.py` into your own folder, for example `features/stages/`. Rename the test to match, and write your own README.
2. In `make.py`, save to `PROJECT/'Data'/'feature-stages.json'` and change `made_by`.
3. In `page.js`, change `'example'` to your feature's name.
4. For `developers` only: in `make.py`, change `projects=[...]` to `developers=[dict(name=..., project_numbers=[...])]`, and show those fields in `page.js`.
5. Run your `make.py`, build the site and open one of your projects.

The names are `outlines`, `stages`, `forecast`, `developers`, `alerts` and `3d`. The folder for `3d` is `features/view-3d/`.

You do not need to change the website. The builder finds your two files. If only one is there, it says which one is missing and leaves your section out.

## Rules the builder checks

- `made_on` is a date like `2027-01-20`.
- The file has a `projects` list, and each record has a real DLD project `number`. The developers file has a `developers` list, and each record has a `project_numbers` list.
- Numbers have no quotes. An unknown value is `null`.
- A project can have several records, for example one for each photo.

Use `tools.esc()` around any text from a file or website before you show it.
