# Milestone: how we split the work

Written 26 December 2026 for Elan, Rayyan and Aayush. Read it with the project guide, which explains each feature.

**This is a proposal.** Tell the group if you want to swap anything before you start.

## 1. The short version

1. **The base is ready.** You can start your first task now (section 5).
2. **Each person owns their own features, folder and branch.** Nobody edits another person's files.
3. **Each feature, except the community prototype, hands over one data file and one page file.** Elan connects them to the website as part of the base, so the parts fit together without mixing code.
4. **Never commit or push to `main`.** You commit and push to your own branch only. Your work gets into `main` one way: a pull request that has been tested, and that a teammate has checked and approved.

## The `main` rule

`main` is the version that always works. This rule has no exceptions, for Elan too, and for any AI tool you use.

| Step | Where | When |
|---|---|---|
| Commit and push | Your own branch | As often as you like, even when it is not finished |
| Test | Your laptop | Before you ask for a check |
| Pull request into `main` | GitHub | When the part works |
| Check and approve | A teammate, on their own laptop | Before it is merged |
| Merge | GitHub, by the owner of the work | Only after the tests pass **and** a teammate approves |

If one check is missing, it does not go into `main`. Small fixes follow the same steps.

Elan tested and merged the base alone on 26 December 2026, before the team started. From now on, every change needs a teammate's approval.

## 2. Who builds what

| Person | Branch | Features |
|---|---|---|
| **Elan** | `elan` | 1 Map every project, 2 Automatic updates, 3 Real project outlines, then 5 Completion forecast |
| **Rayyan** | `satellite` | 4 Construction stage detection, then 7 3D view |
| **Aayush** | `records` | 6 Developer record and news, "Worth checking" alerts, then 8 Community |
| **Everyone** | | 9 Final website (Elan puts it together), labelling photos, user tests, rehearsal |

Rayyan and Aayush are matched to the branches they made on 25 December. Swap if that is wrong.

**What the base gives you now:**
- One DLD file updates every area, and bad files are stopped.
- New locations are checked by a person before they are published.
- Projects we cannot place are listed as held, not guessed.
- 342 projects have an outline: 78 of the 105 on the map in Al Furjan, 40 of the 42 on the map in Arjan, 124 of the 133 on the map in Business Bay and 100 of the 161 on the map in the other six areas. Every area has some. The rest need a clearer photo or a confirmed location first.
- The website has a place for each feature on the project page and loads its two files. Try the example in `features/example/`.
- The project data format will not change without telling the group.
- It is all in `main` on GitHub.

**How outlines and stages run at the same time**
1. Rayyan starts now with Al Furjan and Arjan, where 118 projects have an outline. Business Bay is ready next, with 124.
2. Elan adds outlines in batches, one area at a time, and tells the group when a batch is in `main`.
3. Rayyan brings in the new `main` and carries on with the new projects. The stage code must read whatever is in `Data/feature-outlines.json`, not a fixed list of projects.
4. A project without an outline uses the circle around its point for now. Some have no outline because the site is still empty sand or the location is only approximate. 306 projects in our nine areas have no confirmed location, and we do not guess.

## 3. Your folder and your file

This is what stops overlap. Make your folder when you start.

| Feature | Owner | Works only in | Hands over |
|---|---|---|---|
| 3 Outlines | Elan | `features/outlines/` | `Data/feature-outlines.json` |
| 4 Stages | Rayyan | `features/stages/` | `Data/feature-stages.json` |
| 5 Forecast | Elan | `features/forecast/` | `Data/feature-forecast.json` |
| 6 Developers and news | Aayush | `features/developers/` | `Data/feature-developers.json` |
| Alerts | Aayush | `features/alerts/` | `Data/feature-alerts.json` |
| 7 3D view | Rayyan | `features/view-3d/` | `Data/feature-3d.json` |
| 8 Community | Aayush | `features/community/` | A small prototype with test users only |

**Shared files belong to Elan:** everything outside `features/`, except your own `Data/feature-...json` file. Need a change there, or a new Python library? Ask in the group and Elan makes it.

**Every folder needs:** a short README (what it does and how to run it), the code, at least one test, and `page.js`, which shows your results in your place on the website. Copy `features/example/` to start. Its README explains each step.

**Three places where features touch.** Use the other person's file and do not rebuild it:
- The forecast uses the developer history from Aayush's file.
- The "no visible change" alert uses Rayyan's file. It compares the last two photo dates and shows both, because sharp photos arrive only once or twice a year. Aayush starts with DLD alerts only.
- The 3D view uses Elan's outlines and Rayyan's own stages.

**Weekly DLD updates:** only Elan runs them and changes the project data, and tells the group when new data is in `main`. Then each owner reruns their feature and updates their file.

### What a handover file looks like

Every project record uses the **DLD project number**. The developers file has a `developers` list instead, and each developer lists its project numbers. Never match by name, because names repeat and change. This example has made-up values:

```json
{
  "made_on": "2027-01-20",
  "made_by": "features/stages",
  "projects": [
    {"number": 1234, "stage": "structure rising", "photo_date": "2025-10-05", "confidence": 0.7}
  ]
}
```

| File | Each record holds |
|---|---|
| Outlines | number, shape, who drew it, who checked it |
| Stages | number, stage, photo date, confidence. One record for each project and photo |
| Forecast | number, earliest date, most likely date, latest date |
| Developers | developer name, DLD names grouped under it, project numbers, finished, active, end dates that moved, news links with dates |
| Alerts | number, what changed, old value, new value, date, source |
| 3D | number, planned floors, outline used, estimated part built |

**If you do not know a value, write `null`.** Never guess it.

Share a small example file with 5 projects in your first week. Then others can build with it before your feature is finished.

## 4. What needs what

| Feature | Needs | Can start now? |
|---|---|---|
| 4 Stages | The base. More outlines make it better | Yes, with circles where there is no outline yet |
| 5 Forecast | The base. Developer history and stages make it better | Yes, with DLD data only |
| 6 Developers and news | The base | Yes |
| Alerts | The base's change history | Yes |
| 7 3D | Outlines and planned floors. Stages show the built part | Later |
| 8 Community | A working project page | Later |

## 5. First tasks and when they count as done

**Rayyan, stages**
1. Agree the stage names with the group: cleared ground, structure rising, visually complete, or unsure.
2. Label the dated photos of 30 projects in Al Furjan and Arjan first, a mix of finished and active ones. Then add projects from other areas when their outlines are ready. Only the 441 projects on the map in the nine areas have photo links. The project page links to each photo on Esri's site.
3. Aayush labels the same photos without seeing the answers. Each person saves their own file, `labels-rayyan.json` and `labels-aayush.json`, in the stages folder. Then compare. This is the one time someone adds a file to another person's folder.
4. Build a simple model, then test it on projects it has not seen.

*Done when:* the file covers the test projects and we can say how often the model is right.

**Aayush, developers and alerts**
1. Group the developer names. DLD has 369 names. 112 are in Arabic, and those cover most projects. 239 names have only one project, and some may belong to the same company. Group two names only with a source that proves it.
2. Count finished and active projects, and end dates that moved, for each developer. **Do not show an "on time" score from completion dates.** In 1,119 of 1,613 finished projects, the completion date is exactly the same as the end date, so it proves nothing. Use the `due` changes in `Data/dubai-registry.json` instead. They start in June 2026 and show later end dates for only 71 projects, so write `null` where there is no history.
3. Make alerts from the change history in `Data/dubai-registry.json`, such as "end date moved 9 months".
4. Choose one news source and check that its terms allow our use.
5. Later, if there is time: news sentiment and price trends.

*Done when:* each number can be traced to a DLD record or link. Show dated facts only, and never call a developer a fraud.

**Elan, outlines and forecast**
1. Add outlines in batches, one area at a time. Compare each shape with a dated photo.
2. Forecast with DLD data only, tested on projects the model has not seen.
3. Add developer history, stages and weather one at a time. Keep each only if it lowers the error.

*Done when:* it gives a date range and a measured error. The score to beat is 13.5 months.

## 6. How to work in GitHub

You only do the setup once. `<your branch>` means `satellite` or `records`. Elan follows the same steps on `elan`, including for data updates.

**Set up**

```sh
git clone https://github.com/venatius/milestone.git
cd milestone
git switch <your branch>
git merge --no-edit origin/main
```

Then follow the README to open the site.

**Every time you start work**

```sh
git switch <your branch>
git branch --show-current
git pull
git fetch origin
git merge --no-edit origin/main
```

The second line must show your own branch, never `main`. The last two bring in everyone's finished work.

**Every time you finish a small piece**

```sh
git branch --show-current
git add features/<your folder>
git commit -m "Say what you changed"
git push
```

Also add your `Data/feature-...json` file when it changes. Do not use `git add .`, because it can pick up files you did not mean to share.

**When a part is ready for everyone**

1. Run your own test and the tests in the README. All must pass. Build the site and open your section.
2. On GitHub, open a **pull request** from your branch into `main`. Write what it does and how to check it.
3. A teammate runs it on their laptop and approves it on GitHub. You cannot approve your own work.
4. The owner merges it. Choose **Create a merge commit**. Keep your branch, because you will use it again.
5. Tell the group, so everyone brings in the new `main`.

**How to check a teammate's work**

```
git fetch origin
git switch <their branch>
git pull
```

Run the tests, build the site and open their section. Then go straight back with `git switch <your branch>`. Do not commit while you are on their branch.

**If Git says "conflict":** stop and send a screenshot to the group. Do not force push, and do not delete someone's lines to make it go away.

## 7. Each week

- **Start of the week:** each person writes what they will finish, in one line.
- **During the week:** push your work at least twice, so nothing lives only on your laptop.
- **End of the week:** open your pull request, check someone else's, and look at the site together.
- **Stuck for more than a day?** Tell the group.

**Who checks whom:** Rayyan checks Elan, Aayush checks Rayyan, Elan checks Aayush.

## 8. Never put these on GitHub

The repo is public.

- Esri or Google Earth photos
- Raw DLD files, because one has escrow account numbers
- Passwords, keys, personal details or private notes

Do not upload files through the GitHub website, because that skips our safety filter. CSV files and photos are blocked on purpose, so save your results as JSON. Do not start a file name with `weekly-`, because those are blocked too.

**Claude Code** reads the repo's `CLAUDE.md` by itself when you open the `milestone` folder, and that file has the `main` rule. For any other AI tool, or to be sure, paste this first:

> Read CLAUDE.md and TEAM-WORK-GUIDE.md. I am <your name> and my branch is <your branch>. Work only in my feature folders and my own data file. Check the branch before every commit. Never commit, push or merge to main.

Check its work yourself. The rule is still yours to follow.

## 9. Before you start

- [ ] You have read this guide and the project guide
- [ ] You agree with your features, or have asked to swap
- [ ] The site opens on your laptop
- [ ] You are on your own branch, and you know never to push to `main`
- [ ] You know your folder and your handover file
