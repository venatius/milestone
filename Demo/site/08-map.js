/* The map: live Esri photo tiles over saved photos, so it still works offline. x and y run from 0 to 1 across the world (Web Mercator), Z is the zoom level. */
const WB = {
  img: 'https://wayback.maptiles.arcgis.com/arcgis/rest/services/World_Imagery/WMTS/1.0.0/default028mm/MapServer/tile/12718/',
  meta: 'https://metadata.maptiles.arcgis.com/arcgis/rest/services/World_Imagery_Metadata_2026_r12/MapServer/',
  ref: 'https://server.arcgisonline.com/ArcGIS/rest/services/Reference/',
};
const mx = (lon) => (lon + 180) / 360,
  my = (lat) => (1 - Math.asinh(Math.tan((lat * Math.PI) / 180)) / Math.PI) / 2;
let labelsOn = false;
function mapPage(sel) {
  const AR = D.communities
    .filter((c) => D.maps[c.box])
    .map((c) => {
      const [a, b, x, y] = D.maps[c.box].bbox,
        list = inCom(c);
      return {
        name: c.name,
        slug: slug(c.name),
        list,
        put: list.filter((p) => p.point),
        box: [a, b, x, y],
        map: D.maps[c.box],
        x0: mx(a),
        x1: mx(x),
        y0: my(y),
        y1: my(b),
      };
    })
    .sort((a, b) => a.name.localeCompare(b.name));
  const inA = new Set(AR.flatMap((a) => a.list)),
    SITES = P.filter((p) => p.point && !inA.has(p)),
    ALL = [...inA, ...SITES],
    PUT = ALL.filter((p) => p.point),
    areaOf = new Map(AR.flatMap((a) => a.list.map((p) => [p, a])));
  const f = {};
  let area = AR.find((a) => a.slug === sel) || areaOf.get(byId.get(sel)) || null,
    id = byId.has(sel) ? sel : null,
    cap = 80;
  app.innerHTML = `<h1 class="sr">Map</h1><div class="mapwrap"><div class="mtop"><select class="field" id="MA" aria-label="Area">${opts(
    AR.map((a) => [a.slug, a.name]),
    area?.slug,
    'All Dubai',
  )}</select><div class="mf" style="display:grid;gap:10px"></div></div><div class="mlist"></div>
<div class="map" tabindex="0" role="application" aria-label="Satellite map of Dubai. Drag to move, scroll or press plus and minus to zoom."><div class="tiles"></div><svg class="shapes" aria-hidden="true"></svg><div class="pins"></div>
<details class="key"${innerWidth > 1000 ? ' open' : ''}><summary>Key</summary><ul>${Object.keys(ST)
    .filter((s) => s !== 'NONE' && PUT.some((p) => state(p) === s))
    .map((s) => `<li><span class="st" style="--c:${ST[s][1]}">${ST[s][0]}</span></li>`)
    .join(
      '',
    )}<li><span class="st sq" style="--c:var(--soft)">Villas or community</span></li><li><span class="st ap">Approximate location</span></li>${(D.features || []).some((x) => x.name === 'outlines') ? '<li><span class="st ln">Outline, traced or © OpenStreetMap</span></li>' : ''}</ul></details>
<div class="mapui"><div><button aria-label="Zoom in">+</button><button aria-label="Zoom out">−</button></div><div><button class="word">All Dubai</button></div><div><button class="word" aria-pressed="${labelsOn}">Labels</button></div></div><div class="card pop" hidden></div><span class="off" role="status" hidden>${PHOTOS ? 'No internet, so you are seeing saved photos.' : 'The map photos need an internet connection.'}</span><span class="mcred"></span></div></div>`;
  const $ = (q) => app.querySelector(q),
    m = $('.map'),
    tiles = $('.tiles'),
    pins = $('.pins'),
    pop = $('.pop'),
    list = $('.mlist'),
    cred = $('.mcred'),
    MA = $('#MA');
  const RING = ((D.features || []).find((x) => x.name === 'outlines')?.records || []).map((r) => ({
      n: r.number,
      pts: r.shape.map(([x, y]) => [mx(x), my(y)]),
    })),
    shapes = $('.shapes');
  const LIM = { x0: mx(54.85), x1: mx(55.62), y0: my(25.4), y1: my(24.78) },
    MINZ = 9,
    MAXZ = 19.4,
    NEAR = 13.2,
    still = matchMedia('(prefers-reduced-motion:reduce)').matches;
  let cx = mx(55.2),
    cy = my(25.13),
    Z = 10,
    W = 0,
    H = 0,
    shown = [],
    raf = 0,
    settle = 0,
    ask = 0,
    stale = false,
    flown = false;
  const S = () => 256 * 2 ** Z,
    clamp = (v, a, b) => Math.max(a, Math.min(b, v)),
    at = (x, y) => [(x - cx) * S() + W / 2, (y - cy) * S() + H / 2];
  const fix = () => {
    Z = clamp(Z, MINZ, MAXZ);
    cx = clamp(cx, LIM.x0, LIM.x1);
    cy = clamp(cy, LIM.y0, LIM.y1);
  };
  /* photos */
  const saved_ = [['dubai', D.maps.dubai], ...AR.map((a) => [a.slug, a.map])]
    .filter((x) => x[1] && PHOTOS)
    .map(([k, v]) => {
      const e = new Image();
      e.alt = '';
      e.draggable = false;
      e.style.zIndex = k === 'dubai' ? 0 : 1;
      const [a, b, c, d] = v.bbox;
      return { e, src: IMG + v.file, all: k === 'dubai', x0: mx(a), x1: mx(c), y0: my(d), y1: my(b) };
    });
  const T = new Map(),
    bad = new Map(),
    LAY = [
      { k: 'p', u: (z, x, y) => WB.img + `${z}/${y}/${x}` },
      { k: 'r', ref: 1, u: (z, x, y) => WB.ref + `World_Transportation/MapServer/tile/${z}/${y}/${x}` },
      { k: 'n', ref: 1, u: (z, x, y) => WB.ref + `World_Boundaries_and_Places/MapServer/tile/${z}/${y}/${x}` },
    ];
  const lay = (e, x0, y0, x1, y1, g = 0) => {
    const [a, b] = at(x0, y0),
      [c, d] = at(x1, y1),
      l = Math.round(a),
      t = Math.round(b);
    e.style.left = l + 'px';
    e.style.top = t + 'px';
    e.style.width = Math.round(c) - l + g + 'px';
    e.style.height = Math.round(d) - t + g + 'px';
  };
  const level = (l) => {
    const z = Z + (!l.ref && devicePixelRatio > 1.4 ? 0.6 : 0);
    return clamp(Z < 11.8 ? Math.min(11, Math.round(z)) : Math.round(z), MINZ, 19);
  }; /* Esri's level 12 has a hard colour edge in the sea, so the wide view stays on 11 */
  const place = () => {
    for (const s of saved_) {
      const on =
        s.all ||
        (Z >= 12 && (s.x1 - cx) * S() > -W / 2 && (s.x0 - cx) * S() < W / 2 && (s.y1 - cy) * S() > -H / 2 && (s.y0 - cy) * S() < H / 2);
      if (on && !s.e.src) {
        s.e.src = s.src;
        tiles.append(s.e);
      }
      s.e.style.display = on ? '' : 'none';
      if (on) lay(s.e, s.x0, s.y0, s.x1, s.y1);
    }
    for (const t of T.values()) {
      const n = 2 ** t.z;
      lay(t.e, t.x / n, t.y / n, (t.x + 1) / n, (t.y + 1) / n, t.l.ref ? 0 : 1);
      if (t.l.ref) t.e.style.opacity = labelsOn && t.z === level(t.l) ? (t.l.k === 'r' ? 0.55 : 1) : 0;
    }
  };
  const load = () => {
    for (const l of LAY) {
      const z = level(l),
        n = 2 ** z,
        h = [W / 2 / S(), H / 2 / S()],
        want = new Set();
      if (!l.ref || (labelsOn && (l.k !== 'r' || (z >= 11 && z < 17))))
        for (let x = Math.floor((cx - h[0]) * n); x <= Math.floor((cx + h[0]) * n); x++)
          for (let y = Math.floor((cy - h[1]) * n); y <= Math.floor((cy + h[1]) * n); y++) {
            const k = l.k + z + '/' + x + '/' + y;
            want.add(k);
            if (T.has(k) || bad.get(k) > Date.now()) continue;
            const e = new Image(),
              t = { l, z, x, y, e, ok: false };
            e.alt = '';
            e.draggable = false;
            e.style.zIndex = (l.ref ? 40 : 2) + z;
            T.set(k, t);
            e.onload = () => {
              t.ok = true;
              bad.delete(k);
              if (old && !l.ref) {
                old = false;
                credit();
              }
              net();
              tidy();
            };
            e.onerror = () => {
              e.remove();
              T.delete(k);
              bad.set(k, Date.now() + 6000);
              net();
              clearTimeout(retry);
              retry = setTimeout(() => m.isConnected && !raf && load(), 6500);
              tidy();
            };
            e.src = l.u(z, x, y);
            tiles.append(e);
          }
      l.want = want;
    }
    place();
    tidy();
  };
  const net = () => {
    const o = $('.off'),
      w = [...(LAY[0].want || [])];
    if (!o || !w.length) return;
    const down = w.filter((k) => bad.has(k) && !T.get(k)?.ok).length;
    o.hidden = down <= w.length / 2;
  };
  let retry = 0,
    old = false;
  const tidy = () => {
    for (const l of LAY) {
      const w = l.want || new Set(),
        busy = [...w].some((k) => T.has(k) && !T.get(k).ok);
      for (const [k, t] of T)
        if (t.l === l && !w.has(k) && (!busy || !t.ok)) {
          if (!t.ok) {
            t.e.onload = t.e.onerror = null;
            t.e.removeAttribute('src');
          }
          t.e.remove();
          T.delete(k);
        }
    }
  };
  /* pins and area circles */
  const paint = () => {
    m.classList.toggle('far', Z < 14.6);
    m.classList.toggle('near', Z >= 16.5);
    pins.querySelectorAll('.pin').forEach((b) => {
      const p = byId.get(b.dataset.id),
        [x, y] = at(mx(p.point[0]), my(p.point[1])),
        on = (Z >= NEAR || !areaOf.has(p) || p.id === id) && x > -20 && y > -20 && x < W + 20 && y < H + 20;
      b.hidden = !on;
      if (on) b.style.transform = `translate(${x}px,${y}px)`;
    });
    shapes.innerHTML =
      Z < 14.6
        ? ''
        : RING.filter((r) => shown.some((p) => p.number === r.n))
            .map(
              (r) =>
                `<polygon points="${r.pts
                  .map((q) =>
                    at(...q)
                      .map((v) => v.toFixed(1))
                      .join(),
                  )
                  .join(' ')}"/>`,
            )
            .join('');
    pins.querySelectorAll('.bub').forEach((b) => b.remove());
    if (Z >= NEAR) return;
    let g = [];
    for (const a of AR) {
      const s = shown.filter((p) => areaOf.get(p) === a && p.point);
      if (!s.length) continue;
      const [x, y] = at((a.x0 + a.x1) / 2, (a.y0 + a.y1) / 2),
        o = g.find((o) => Math.hypot(o.x - x, o.y - y) < 44);
      if (o) {
        const n = o.s.length + s.length;
        o.x = (o.x * o.s.length + x * s.length) / n;
        o.y = (o.y * o.s.length + y * s.length) / n;
        o.s = o.s.concat(s);
        o.a.push(a);
      } else g.push({ x, y, s, a: [a] });
    }
    const boxes = g.map((o) => [o.x - 21, o.y - 21, o.x + 21, o.y + 21]);
    for (const o of g.sort((a, b) => b.s.length - a.s.length)) {
      const t = o.a.map((a) => a.name).join(' + '),
        w = t.length * 3.6 + 4,
        spots = [
          ['', o.x - w, o.y + 23, o.x + w, o.y + 40],
          ['up', o.x - w, o.y - 42, o.x + w, o.y - 24],
          ['right', o.x + 25, o.y - 9, o.x + 25 + 2 * w, o.y + 9],
          ['left', o.x - 25 - 2 * w, o.y - 9, o.x - 25, o.y + 9],
        ],
        spot = spots.find(
          ([, a, b, c, d]) => a > 2 && b > 2 && c < W - 2 && d < H - 24 && !boxes.some((q) => a < q[2] && c > q[0] && b < q[3] && d > q[1]),
        ),
        clash = !spot,
        r = spot?.slice(1);
      if (!clash) boxes.push(r);
      let c = 0;
      const ring = Object.keys(ST)
        .map((k) => {
          const n = o.s.filter((p) => state(p) === k).length;
          if (!n) return '';
          const a = c;
          c += (n / o.s.length) * 360;
          return `${ST[k][1]} ${a}deg ${c}deg`;
        })
        .filter(Boolean)
        .join(',');
      const b = document.createElement('button');
      b.className = 'bub ' + (clash ? 'mute' : spot[0]);
      b.style.cssText = `--ring:${ring};transform:translate(${o.x}px,${o.y}px)`;
      b.innerHTML = `<b>${o.s.length}</b><span>${esc(t)}</span>`;
      b.title = o.a.map((a) => a.name).join(', ');
      b.setAttribute('aria-label', `${b.title}: ${o.s.length} projects`);
      b.onclick = () => {
        if (moved) return;
        o.a.length > 1 ? fit(o.a) : choose(o.a[0]);
      };
      pins.append(b);
    }
  };
  const credit = () => {
    const n = ++ask;
    stale = false;
    const own = AR.find((a) => cx > a.x0 && cx < a.x1 && cy > a.y0 && cy < a.y1),
      say = (t) =>
        (cred.textContent =
          t + ' · Esri, Maxar / Vantor' + (labelsOn ? ' · Labels: Esri, HERE, Garmin, © OpenStreetMap contributors' : ''));
    if (Z < 12) return say('Photos from different dates');
    const z = level(LAY[0]),
      q = new URLSearchParams({
        f: 'json',
        where: '1=1',
        geometry: JSON.stringify({
          x: +(cx * 360 - 180).toFixed(5),
          y: +((Math.atan(Math.sinh(Math.PI * (1 - 2 * cy))) * 180) / Math.PI).toFixed(5),
          spatialReference: { wkid: 4326 },
        }),
        geometryType: 'esriGeometryPoint',
        inSR: 4326,
        spatialRel: 'esriSpatialRelIntersects',
        outFields: 'SRC_DATE,MinMapLevel,MaxMapLevel',
        returnGeometry: 'false',
      });
    fetch(WB.meta + (23 - z) + '/query?' + q, { signal: AbortSignal.timeout?.(8000), priority: 'high' })
      .then((r) => r.json())
      .then((j) => {
        if (n !== ask || !m.isConnected) return;
        const d = [
          ...new Set(
            j.features
              .map((x) => x.attributes)
              .filter((a) => a.MinMapLevel <= z && a.MaxMapLevel >= z && a.SRC_DATE)
              .map((a) => String(a.SRC_DATE)),
          ),
        ];
        say(d.length === 1 ? 'Photo at the centre: ' + day(d[0].replace(/(....)(..)(..)/, '$1-$2-$3')) : 'Photo date not listed here');
      })
      .catch(() => {
        if (n !== ask || !m.isConnected) return;
        old = true;
        say(own ? 'Saved photo: ' + day(own.map.date) : 'Photo date not available offline');
      });
  };
  const done = () => {
    load();
    clearTimeout(settle);
    settle = setTimeout(() => {
      if (!m.isConnected) return;
      credit();
      follow();
    }, 350);
  };
  const show = () => {
    fix();
    if (!stale) {
      stale = true;
      ask++;
      cred.textContent = 'Esri, Maxar / Vantor';
    }
    place();
    paint();
    const b = m.querySelectorAll('.mapui button');
    b[0].disabled = Z >= MAXZ;
    b[1].disabled = Z <= MINZ;
    if (!raf) done();
    else {
      clearTimeout(show.t);
      show.t = setTimeout(() => m.isConnected && load(), 120);
    }
  };
  const stop = () => {
    flown = !!raf;
    cancelAnimationFrame(raf);
    raf = 0;
    goal = null;
  };
  const aim = (bx) => {
    const w = bx[2] - bx[0],
      h = bx[3] - bx[1];
    return [(bx[0] + bx[2]) / 2, (bx[1] + bx[3]) / 2, clamp(Math.log2(Math.min((W - 70) / w, (H - 90) / h) / 256), MINZ, 17)];
  };
  const fly = (x, y, z) => {
    stop();
    if (still || document.hidden) {
      cx = x;
      cy = y;
      Z = z;
      return show();
    }
    const a = [cx, cy, Z],
      t0 = performance.now(),
      far = Math.hypot(x - cx, y - cy) * 256 * 2 ** Math.min(Z, z),
      ms = clamp(450 + far * 0.5, 450, 1100);
    const step = (t) => {
      if (!m.isConnected) return;
      const k = Math.min(1, (t - t0) / ms),
        e = k < 0.5 ? 4 * k ** 3 : 1 - (-2 * k + 2) ** 3 / 2;
      Z = a[2] + (z - a[2]) * e;
      const s = Math.abs(z - a[2]) < 0.01 ? e : (1 - 2 ** (-(z - a[2]) * e)) / (1 - 2 ** (a[2] - z));
      cx = a[0] + (x - a[0]) * s;
      cy = a[1] + (y - a[1]) * s;
      raf = k < 1 ? requestAnimationFrame(step) : 0;
      show();
    };
    raf = requestAnimationFrame(step);
  };
  const home = () => [mx(54.93), my(25.36), mx(55.42), my(24.93)];
  const fit = (as, now) => {
    const v = aim(
      as
        ? [
            Math.min(...as.map((a) => a.x0)),
            Math.min(...as.map((a) => a.y0)),
            Math.max(...as.map((a) => a.x1)),
            Math.max(...as.map((a) => a.y1)),
          ]
        : home(),
    );
    if (as?.length === 1) v[2] = Math.max(v[2], NEAR + 0.1);
    if (now) {
      [cx, cy, Z] = v;
      show();
    } else fly(...v);
  };
  let goal = null;
  const zoom = (d, px = W / 2, py = H / 2) => {
    const base = goal ? goal.z : Z;
    if (!goal) stop();
    goal = { z: clamp(base + d, MINZ, MAXZ), px, py };
    if (still || document.hidden) {
      turn(goal.z, px, py);
      goal = null;
      return show();
    }
    if (raf) return;
    const step = () => {
      if (!m.isConnected || !goal) return;
      const g = goal,
        r = g.z - Z,
        end = Math.abs(r) < 0.01;
      turn(end ? g.z : Z + r * 0.28, g.px, g.py);
      if (end) {
        goal = null;
        raf = 0;
      } else raf = requestAnimationFrame(step);
      show();
    };
    raf = requestAnimationFrame(step);
  };
  const turn = (z, px, py) => {
    const x = cx + (px - W / 2) / S(),
      y = cy + (py - H / 2) / S();
    Z = clamp(z, MINZ, MAXZ);
    cx = x - (px - W / 2) / S();
    cy = y - (py - H / 2) / S();
  };
  /* list and filters */
  const filtered = () => Object.values(f).some(Boolean),
    pool = () => (area ? area.list : ALL);
  const bar = () => {
    const p = pool(),
      n = (k, o) =>
        opts(
          f[k] && !o.some((x) => (Array.isArray(x) ? x[0] : x) === f[k])
            ? [...o, k === 'status' ? [f[k], label(f[k])[0]] : k === 'kind' ? [f[k], KN[f[k]]] : f[k]]
            : o,
          f[k],
          { status: 'Any status', kind: 'Any type', dev: 'Any developer', year: 'Any completion year' }[k],
        );
    $('.mf').innerHTML =
      `<input class="field" type="search" data-f="q" value="${esc(f.q)}" placeholder="Search projects or developers" aria-label="Search projects or developers"><div class="two"><select class="field" data-f="status" aria-label="Status">${n('status', statuses(p))}</select><select class="field" data-f="kind" aria-label="Type">${n(
        'kind',
        KINDS.filter((k) => p.some((x) => x.kind === k)).map((k) => [k, KN[k]]),
      )}</select></div><details${f.dev || f.year ? ' open' : ''}><summary>More filters</summary><div class="two"><select class="field" data-f="dev" aria-label="Developer">${n('dev', uniq(p.map((x) => x.developer)))}</select><select class="field" data-f="year" aria-label="Completion year">${n('year', uniq(p.map((x) => (x.completed || x.due || '').slice(0, 4))))}</select></div></details>`;
  };
  const row = (p) =>
    `<button class="mi" data-id="${p.id}" aria-pressed="${p.id === id}"><i style="--c:${st(p)[1]}"></i><b>${esc(p.name)}</b><span>${pct(p) || ''}</span><small>${esc(st(p)[0])}${area ? '' : ' · ' + esc(p.area)}${p.point ? '' : ' · Location not confirmed'}</small></button>`;
  const draw = () => {
    shown = search(ALL, f).list;
    if (id && !pop.hidden && !shown.some((p) => p.id === id)) {
      id = null;
      pop.hidden = true;
    }
    const r = search(area ? area.list : ALL, f).list,
      wait = r.filter((p) => !p.point).length;
    pins.innerHTML = shown
      .filter((p) => p.point)
      .map(
        (p) =>
          `<button class="pin ${/Comm|Villa/.test(p.kind) ? 'sq' : ''} ${p.match === 'good' ? '' : 'ap'}" tabindex="-1" data-id="${p.id}" style="--c:${st(p)[1]}" title="${esc(p.name)}" aria-label="${esc(p.name)}" aria-pressed="${p.id === id}"></button>`,
      )
      .join('');
    const head = (t) =>
      `<div class="mcount"><span aria-live="polite">${t}</span>${filtered() ? '<button class="link" data-clear>Clear filters</button>' : ''}</div>`;
    list.innerHTML =
      !area && !filtered()
        ? head(`${AR.length} areas`) +
          AR.map(
            (a) =>
              `<button class="mi area" data-area="${a.slug}"><b>${esc(a.name)}</b><span>${a.list.length} projects</span><small>${a.put.length} on the map</small></button>`,
          ).join('') +
          head('Other sites') +
          SITES.map(row).join('')
        : head(`${num(r.length)} project${r.length === 1 ? '' : 's'}${wait ? `, ${num(r.length - wait)} on the map` : ''}`) +
          (r.slice(0, cap).map(row).join('') || '<p class="empty">No projects match.</p>') +
          (r.length > cap ? '<p style="padding:14px;text-align:center"><button class="btn alt" data-more>Show more</button></p>' : '');
    paint();
  };
  const setArea = (a) => {
    if (a === area) return;
    const typing = document.activeElement?.dataset?.f,
      open = $('.mf details')?.open;
    area = a;
    cap = 80;
    MA.value = a?.slug || '';
    history.replaceState(null, '', '#/map' + (a ? '/' + a.slug : ''));
    bar();
    if (open) $('.mf details').open = true;
    if (typing) $(`[data-f="${typing}"]`)?.focus({ preventScroll: true });
    draw();
    list.scrollTop = 0;
  };
  const choose = (a) => {
    close();
    setArea(a);
    fit(a ? [a] : null);
  };
  const follow = () => {
    if (filtered() && !area) return;
    const a = Z >= NEAR ? AR.find((a) => cx > a.x0 && cx < a.x1 && cy > a.y0 && cy < a.y1) : Z < 12 ? null : area;
    if (a !== undefined) setArea(a);
  };
  const mark_ = () => app.querySelectorAll('.pin,.mi[data-id]').forEach((b) => b.setAttribute('aria-pressed', b.dataset.id === id));
  const close = () => {
    id = null;
    pop.hidden = true;
    mark_();
    paint();
  };
  const pick = (i, move) => {
    id = i;
    if (H < 640) $('.key').open = false;
    const p = byId.get(i),
      pic = PHOTOS && p.thumb != null;
    mark_();
    pop.hidden = false;
    pop.innerHTML = `<button class="x" aria-label="Close">×</button>${pic ? `<div class="pic" style="${smallThumb(p)}"></div>` : ''}<div class="in"><h3 style="padding-right:${pic ? 0 : 26}px">${esc(p.name)}</h3><p class="muted">${esc(p.developer || 'Developer not published')}</p><p style="margin-top:6px">${stat(p)} ${pct(p) || ''}</p>${p.point ? '' : '<p class="muted" style="margin-top:6px">Its location is not confirmed, so it has no pin.</p>'}<a class="btn" href="#/project/${i}">View project</a></div>`;
    pop.querySelector('.x').onclick = () => {
      close();
      m.focus({ preventScroll: true });
    };
    paint();
    if (move && p.point && innerWidth <= 1000) m.scrollIntoView({ block: 'center' });
    if (move && p.point) fly(mx(p.point[0]), my(p.point[1]), Math.max(Z, 16.6));
  };
  MA.onchange = () => choose(AR.find((a) => a.slug === MA.value) || null);
  $('.mf').addEventListener('input', (e) => {
    const k = e.target.dataset.f;
    if (k) {
      f[k] = e.target.value;
      cap = 80;
      draw();
    }
  });
  list.onclick = (e) => {
    const b = e.target.closest('button');
    if (!b) return;
    if (b.dataset.area) choose(AR.find((a) => a.slug === b.dataset.area));
    else if (b.dataset.id) pick(b.dataset.id, true);
    else if ('more' in b.dataset) {
      cap += 200;
      draw();
    } else if ('clear' in b.dataset) {
      for (const k in f) delete f[k];
      bar();
      draw();
      follow();
    }
  };
  /* hands: drag, pinch, wheel, double click, keys */
  const fing = new Map();
  let moved = false,
    from = null,
    pinch = null;
  const xy = (e) => {
      const r = m.getBoundingClientRect();
      return [e.clientX - r.left, e.clientY - r.top];
    },
    ui = (e) => e.target.closest('.mapui,.pop,.key,.off');
  m.onpointerdown = (e) => {
    if (ui(e) || e.button) return;
    stop();
    fing.set(e.pointerId, xy(e));
    if (fing.size === 1) {
      moved = false;
      from = [...xy(e), cx, cy];
    } else {
      moved = true;
      pinch = null;
    }
  };
  m.onpointermove = (e) => {
    if (!fing.has(e.pointerId)) return;
    fing.set(e.pointerId, xy(e));
    const a = [...fing.values()];
    if (a.length > 1) {
      const d = Math.hypot(a[0][0] - a[1][0], a[0][1] - a[1][1]),
        x = (a[0][0] + a[1][0]) / 2,
        y = (a[0][1] + a[1][1]) / 2;
      if (pinch) {
        cx -= (x - pinch[1]) / S();
        cy -= (y - pinch[2]) / S();
        turn(Z + Math.log2(d / pinch[0]), x, y);
        show();
      }
      pinch = [d, x, y];
      return;
    }
    const dx = a[0][0] - from[0],
      dy = a[0][1] - from[1];
    if (!moved && Math.abs(dx) + Math.abs(dy) < 5) return;
    if (!moved) {
      moved = true;
      m.classList.add('drag');
      try {
        m.setPointerCapture(e.pointerId);
      } catch {}
    }
    cx = from[2] - dx / S();
    cy = from[3] - dy / S();
    show();
  };
  m.onpointerup = m.onpointercancel = (e) => {
    if (!fing.delete(e.pointerId)) return;
    if (flown && !raf) {
      flown = false;
      done();
    }
    if (!fing.size) setTimeout(() => (moved = false));
    pinch = null;
    m.classList.remove('drag');
    if (fing.size === 1) {
      const a = [...fing.values()][0];
      from = [...a, cx, cy];
    }
  };
  m.onpointerleave = (e) => {
    if (!moved) fing.delete(e.pointerId);
  };
  m.onclick = (e) => {
    if (moved || ui(e) || e.target.closest('.bub')) return;
    const t = e.target.closest('.pin');
    if (t && !e.detail) return pick(t.dataset.id); /* the nearest pin wins, so crowded pins open the right project */
    const [x, y] = xy(e);
    let best = null,
      far = 18;
    pins.querySelectorAll('.pin:not([hidden])').forEach((b) => {
      const p = byId.get(b.dataset.id),
        [a, c] = at(mx(p.point[0]), my(p.point[1])),
        d = Math.hypot(a - x, c - y);
      if (d < far) {
        far = d;
        best = p.id;
      }
    });
    if (best) pick(best);
  };
  m.addEventListener(
    'wheel',
    (e) => {
      if (ui(e)) return;
      e.preventDefault();
      zoom(clamp(-e.deltaY * (e.deltaMode ? 0.12 : 0.004), -0.8, 0.8), ...xy(e));
    },
    { passive: false },
  );
  m.ondblclick = (e) => {
    if (!ui(e) && !e.target.closest('button')) zoom(1, ...xy(e));
  };
  const escape = (e) => {
    if (!m.isConnected) return document.removeEventListener('keydown', escape);
    if (e.key === 'Escape' && !pop.hidden) close();
  };
  document.addEventListener('keydown', escape); /* the card can be open before the map has the focus */
  m.onkeydown = (e) => {
    if (e.target !== m) return;
    const k = { ArrowLeft: [-80, 0], ArrowRight: [80, 0], ArrowUp: [0, -80], ArrowDown: [0, 80] }[e.key];
    if (k) {
      e.preventDefault();
      stop();
      cx += k[0] / S();
      cy += k[1] / S();
      show();
    } else if (e.key === '+' || e.key === '=') zoom(0.7);
    else if (e.key === '-') zoom(-0.7);
  };
  const u = m.querySelectorAll('.mapui button');
  u[0].onclick = () => zoom(1);
  u[1].onclick = () => zoom(-1);
  u[2].onclick = () => choose(null);
  u[3].onclick = () => {
    labelsOn = !labelsOn;
    u[3].setAttribute('aria-pressed', labelsOn);
    load();
    credit();
  };
  const size = () => {
    if (!m.isConnected || (W === m.clientWidth && H === m.clientHeight)) return;
    W = m.clientWidth;
    H = m.clientHeight;
    show();
  };
  onresize = size;
  W = m.clientWidth;
  H = m.clientHeight;
  bar();
  draw();
  const p = byId.get(id);
  if (p?.point) {
    cx = mx(p.point[0]);
    cy = my(p.point[1]);
    Z = 16.6;
    show();
    pick(id);
  } else {
    fit(area ? [area] : null, true);
    if (p) pick(id);
  }
}
