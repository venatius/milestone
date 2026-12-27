"""The stage model: what it measures, how it learns and how it answers. Needs numpy.

It sees only radar and optical values, measured in a circle around the project point. It never gets the photo date, year or
order, DLD data, the project number or the area. The photo date is used once, to drop satellite scenes taken after the photo.
"""
import datetime
from statistics import median

import numpy as np

import settings as cfg

LEVELS = ['VV radar', 'VH radar', 'vegetation', 'bare soil', 'brightness']
NAMES = LEVELS+[f'{n}, change from start' for n in LEVELS]


def days(a, b): return (datetime.date.fromisoformat(b)-datetime.date.fromisoformat(a)).days


def middle(rows): return [median(column) for column in zip(*(r[2] for r in rows))]


def recent(rows, photo_date, least):
    """The last few scenes on or before the photo date, or None when there are too few close to it."""
    near = [r for r in rows if 0 <= days(r[0], photo_date) <= cfg.RECENT_DAYS][-cfg.RECENT_SCENES:]
    return near if len(near) >= least else None


def measure(site, photo_date):
    """dict(levels, changes, mixed_satellites). levels or changes is None when the signals before this photo are too few."""
    out = dict(levels=None, changes=None, mixed_satellites=False)
    if not photo_date: return out
    radar, optical = recent(site['radar'], photo_date, cfg.MIN_RECENT_RADAR), recent(site['optical'], photo_date, cfg.MIN_RECENT_OPTICAL)
    if not radar or not optical: return out
    out['levels'] = middle(radar)+middle(optical)
    first_radar, first_optical = site['radar'][:cfg.START_SCENES], site['optical'][:cfg.START_SCENES]
    out['mixed_satellites'] = not {r[1] for r in radar} <= {r[1] for r in first_radar}
    # The first year must be complete and must end before the recent scenes begin.
    if all(len(first) == cfg.START_SCENES and first[-1][0] < now[0][0] for first, now in ((first_radar, radar), (first_optical, optical))):
        out['changes'] = [now-then for now, then in zip(out['levels'], middle(first_radar)+middle(first_optical))]
    return out


def start_warning(site):
    """Why a site's first 12 radar scenes may not show it before construction, or None. A clue from radar only, not proof."""
    first = [r[2] for r in site['radar'][:cfg.START_SCENES]]
    if len(first) < cfg.START_SCENES: return 'too few scenes'
    half = len(first)//2
    if any(abs(median(v[i] for v in first[:half])-median(v[i] for v in first[half:])) >= cfg.START_CHANGED_DB for i in (0, 1)): return 'radar already changing'
    return 'radar already strong' if median(v[0] for v in first) >= cfg.START_STRONG_DB else None


def inputs(measured, use_change):
    """The numbers the model gets for one photo, or None."""
    if measured['levels'] is None or use_change and measured['changes'] is None: return None
    return measured['levels']+(measured['changes'] if use_change else [])


def train(rows, stages):
    """Logistic regression over the visible stages. Same rows in, same model out."""
    x, names = np.array(rows, float), [s for s in cfg.VISIBLE if s in stages]
    if len(names) < 2: raise SystemExit('The model needs labels for at least two visible stages')
    mean, scale = x.mean(0), x.std(0); scale[scale == 0] = 1
    x = np.c_[(x-mean)/scale, np.ones(len(x))]; y = np.array([[s == n for n in names] for s in stages], float)
    w, keep_small = np.zeros((x.shape[1], len(names))), np.r_[np.ones(x.shape[1]-1), 0][:, None]*cfg.PULL_TO_ZERO
    step = 1/(np.linalg.norm(x, 2)**2/2+cfg.PULL_TO_ZERO)   # small enough that every step improves the fit
    for _ in range(20000):
        slope = x.T@(chances(x@w)-y)+keep_small*w; w -= step*slope
        if np.abs(slope).max() < 1e-6: break
    return dict(names=names, mean=mean, scale=scale, w=w)


def chances(score):
    e = np.exp(score-score.max(-1, keepdims=True)); return e/e.sum(-1, keepdims=True)


def answer(model, row):
    """(stage, confidence). (None, None) when there is too little data. Confidence is the model's own score for its best stage."""
    if row is None: return None, None
    p = chances(np.r_[(np.array(row)-model['mean'])/model['scale'], 1]@model['w']); best = int(p.argmax())
    return (model['names'][best] if p[best] >= cfg.UNSURE_BELOW else 'unsure'), round(float(p[best]), 2)


def examples(agreed, all_sites, listed, split):
    """One row for each agreed label in one side of the split: its true stage and its measurements. A photo with no date is left out."""
    side = {p['number'] for p in listed if p['split'] == split}
    return [dict(number=k[0], photo_date=k[1], stage=r['stage'], **measure(all_sites[k[0]], k[1])) for k, r in sorted(agreed.items(), key=str) if k[0] in side and k[1]]


def fit(rows, use_change):
    """Train on the rows that show a visible stage and have enough data."""
    ready = [(x, r['stage']) for r in rows if r['stage'] in cfg.VISIBLE and (x := inputs(r, use_change)) is not None]
    if not ready: raise SystemExit('No label has enough satellite data before its photo')
    return train(*zip(*ready))
