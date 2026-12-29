function player(b, range, count, step, ms) {
  let t = 0;
  const stop = () => {
    clearInterval(t);
    t = 0;
    b.textContent = 'Play';
    b.setAttribute('aria-pressed', false);
  };
  b.onclick = () => {
    if (t) return stop();
    b.textContent = 'Pause';
    b.setAttribute('aria-pressed', true);
    if (+range.value === count - 1) step(+range.min);
    t = setInterval(() => {
      if (!b.isConnected) return clearInterval(t);
      const n = +range.value + 1;
      if (n >= count) return stop();
      step(n);
    }, ms);
  };
  return stop;
}
/* A project page opens one year before the DLD start date, always with a photo from before that start and at least three photos. */
function view(p) {
  const full = { from: 0, first: 12, all: true };
  if (!p.start || p.start < '2017-01') return full;
  const y = +p.start.slice(0, 4) - 1,
    at = y + p.start.slice(4, 7),
    i = Math.max(12, Math.min(M.indexOf(at) < 0 ? M.length : M.indexOf(at), M.length - 24));
  if (i <= 12) return full;
  const d = p.frames ? p.frames.dates : [],
    n = d.length;
  let k = d.findIndex((x) => x.date >= at);
  if (k < 0) k = n;
  const old = d.findLastIndex((x) => x.date < p.start);
  if (old >= 0) k = Math.min(k, old);
  k = Math.max(0, Math.min(k, n - 3));
  return { from: k, first: i, all: false };
}
function viewer(host, p, base = 0) {
  const s = p.frames;
  if (!s) {
    host.innerHTML =
      '<p class="empty">' +
      (p.plain
        ? 'This page has the registry record only. Satellite images are added one community at a time.'
        : 'This project is waiting for a position check, so no site image is shown.') +
      '</p>';
    return null;
  }
  if (!PHOTOS) {
    host.innerHTML =
      '<p class="muted" style="margin:12px 0">The dated photos are not included in this copy, because Esri\'s terms do not let us share the files. Open a date to see it on the Esri Wayback site.</p><div class="row">' +
      s.dates
        .slice(base)
        .map((d) => `<a class="btn alt" href="${esc(d.url)}" target="_blank" rel="noopener">${day(d.date)}</a>`)
        .join('') +
      '</div>';
    return null;
  }
  const n = s.dates.length;
  let i = n - 1,
    j = base,
    cmp = false,
    near = !!s.close;
  host.innerHTML = `<div class="row" style="justify-content:space-between;margin:14px 0 12px"><div class="chips" role="group" aria-label="Zoom">${s.close ? `<button class="chip" data-z="1">Close up</button>` : ''}<button class="chip" data-z="0">Wider view</button></div><div class="row"><button class="btn alt" data-c aria-pressed="false">Compare dates</button><a class="btn alt" target="_blank" rel="noopener">Open in Esri Wayback</a></div></div><div class="grid" style="grid-template-columns:minmax(0,820px);justify-content:center" data-g></div><div class="row" style="margin:12px auto 0;flex-wrap:nowrap;max-width:820px"><button class="btn" data-p aria-pressed="false">Play</button><input type="range" min="${base}" max="${n - 1}" value="${i}" aria-label="Capture date"></div><p class="meta" style="margin-top:10px" data-n></p><div class="dates" role="group" aria-label="Capture date"></div>`;
  const g = host.querySelector('[data-g]'),
    ds = host.querySelector('.dates'),
    a = host.querySelector('a'),
    rg = host.querySelector('input'),
    note = host.querySelector('[data-n]');
  const pic = (k) => {
    const v = near ? s.close : s;
    return `<div class="photo" style="${sheet({ file: v.file, columns: s.columns, count: n }, k)}"><span class="stamp">${day(s.dates[k].date)}</span><i class="target" style="width:${((2 * p.radius) / v.span) * 100}%;aspect-ratio:1"></i></div>`;
  };
  const draw = () => {
    const v = near ? s.close : s;
    g.style.gridTemplateColumns = cmp ? '1fr 1fr' : 'minmax(0,820px)';
    g.innerHTML = (cmp ? pic(j) : '') + pic(i);
    a.href = s.dates[i].url;
    rg.value = i;
    host.querySelectorAll('[data-z]').forEach((b) => b.setAttribute('aria-pressed', (b.dataset.z === '1') === near));
    note.textContent = `${v.span} m across.${near && !s.close.sharp[i] ? ' Esri has less detail for this date, so it looks softer.' : ''} The ring marks the measured area, not a plot boundary. Each date names the satellite. Published by Esri World Imagery Wayback, from Vantor (formerly Maxar and DigitalGlobe).`;
    const x = ds.scrollLeft;
    ds.innerHTML = s.dates
      .map((d, k) =>
        k < base
          ? ''
          : `<button data-k="${k}" aria-pressed="${k === i || (cmp && k === j)}">${day(d.date)}<small>${esc(d.satellite || d.provider || 'Not listed')}</small></button>`,
      )
      .join('');
    ds.scrollLeft = x;
  };
  const go = (k) => {
      i = cmp && n > base + 1 ? Math.max(base + 1, k) : k;
      if (cmp && j >= i) j = Math.max(base, i - 1);
      draw();
    },
    stop = player(host.querySelector('[data-p]'), rg, n, go, 900);
  rg.oninput = () => {
    stop();
    go(+rg.value);
  };
  host.querySelector('.chips').onclick = (e) => {
    const b = e.target.closest('[data-z]');
    if (b) {
      near = b.dataset.z === '1';
      draw();
    }
  };
  ds.onclick = (e) => {
    const b = e.target.closest('button');
    if (!b) return;
    stop();
    const k = +b.dataset.k;
    if (cmp && k < i) {
      j = k;
      draw();
    } else go(k);
  };
  host.querySelector('[data-c]').onclick = (e) => {
    cmp = !cmp;
    e.currentTarget.setAttribute('aria-pressed', cmp);
    if (j >= i) {
      j = base;
      if (i === j && i < n - 1) i++;
    }
    draw();
  };
  draw();
  ds.scrollLeft = 9999;
  return (m) => {
    stop();
    let k = base;
    s.dates.forEach((d, q) => {
      if (q >= base && d.date <= m + '-31') k = q;
    });
    go(k);
  };
}
const fact = (k, v) => (v == null || v === '' ? '' : `<div><dt>${k}</dt><dd>${v}</dd></div>`);
/* The team's features. A section appears only when that feature has a record for the project, and one that fails does not break the page. */
function featuresOf(p) {
  return p.number
    ? (D.features || [])
        .map((f) => ({
          ...f,
          records: f.records.filter((r) => (f.name === 'developers' ? r.project_numbers.includes(p.number) : r.number === p.number)),
        }))
        .filter((f) => f.records.length)
    : [];
}
function drawFeatures(feats, p) {
  for (const f of feats) {
    const box = app.querySelector(`div[data-feature="${f.name}"]`),
      failed = (e) => {
        console.error('Feature ' + f.name + ':', e);
        box.innerHTML = '<p class="muted">This part could not be shown.</p>';
      };
    try {
      if (!milestone.pages[f.name]) throw Error('page.js did not call milestone.show("' + f.name + '", ...)');
      Promise.resolve(milestone.pages[f.name](box, f.records, p, { esc, day, num })).catch(failed);
    } catch (e) {
      failed(e);
    }
  }
}
function detail(id) {
  const p = byId.get(id);
  if (!p) {
    app.innerHTML = '<p class="empty">Project not found. <a href="#/projects">See all projects</a></p>';
    return;
  }
  const secs = [
      ['ov', 'Overview'],
      ['tl', 'Site timeline'],
      ['ra', 'Radar'],
      ['op', 'Optical'],
      ['cs', 'Dated evidence'],
      ['dl', 'DLD record'],
      ['so', 'Sources'],
    ],
    log = DB.changes[p.number] || [];
  if (log.length) secs.splice(6, 0, ['ch', 'Changes']);
  const feats = featuresOf(p);
  secs.splice(-1, 0, ...feats.map((f) => ['f-' + f.name, f.title]));
  app.innerHTML = `${tabs(p.plain ? secs.filter((s) => !['tl', 'ra', 'op'].includes(s[0])) : secs)}<div class="wrap">
<section class="block card pad grid g2" id="ov" style="margin-top:24px;align-items:center"><div>${crumbs([p.area, '#/projects/' + slug(p.area)], [p.name])}<p class="meta" style="margin-top:10px">${esc(p.kind.toUpperCase())}</p><h1 style="margin:8px 0">${esc(p.name)}</h1><p class="muted" style="font-size:16px">${esc(p.developer || 'Developer name not published')}${p.arabic ? ` · <span lang="ar" dir="rtl">${esc(p.arabic)}</span>` : ''}</p>
<p style="margin:16px 0">${stat(p)}${pct(p) ? ` · registry reports <b>${pct(p)}</b>` : ''}</p>${p.percent != null ? `<div class="bar"><i style="width:${Math.min(100, p.percent)}%"></i></div>` : ''}
<p style="margin-top:16px">${esc(p.summary || p.description || '')}</p>${p.flags.map((x) => `<p class="note" style="margin-top:12px">${esc(x)}</p>`).join('')}
<div class="row" style="margin-top:20px"><button class="btn" data-save="${p.id}" data-word="1" aria-pressed="${saved.has(p.id)}">${saved.has(p.id) ? 'Saved to watchlist' : 'Save to watchlist'}</button><a class="btn alt" href="#/compare/${p.id}">Compare</a>${p.point ? `<a class="btn alt" href="#/map/${p.id}">Show on map</a>` : ''}</div></div><div class="pic" style="${thumb(p)}">${p.thumb == null ? `<span class="meta" style="position:absolute;inset:46% 12px auto;text-align:center">${p.plain ? 'No satellite images yet' : 'Waiting for a position check'}</span>` : ''}</div></section>
${p.plain ? '<p class="note" style="margin-top:28px">Satellite images and charts are not available here yet. They are added one community at a time.</p>' : ''}<div${p.plain ? ' hidden' : ''}><section class="block card pad" id="tl"><h2>Site timeline</h2>${PHOTOS ? '<p class="muted">Press play to watch this plot change, pick a date, or compare two.</p>' : ''}<div class="row" id="W" style="margin-top:10px" hidden><p class="muted" id="WT"></p><button class="btn alt" id="WB"></button></div><div id="V"></div></section>
<section class="block card pad" id="ra"><h2>Sentinel-1 radar</h2><p class="muted">Echo strength each month. Buildings usually reflect more radar than bare sand.</p><div class="legend"><span><i style="background:var(--green)"></i>VV</span><span><i style="background:var(--vh)"></i>VH</span><span class="muted">Dots are single passes. Lines are a 3-month median.</span></div><div id="R"></div><p class="read" id="RT"></p></section>
<section class="block card pad" id="op"><div class="sechead" style="margin:0"><div><h2>Sentinel-2 optical</h2><p class="muted" id="OH"></p></div><div class="chips" id="OC">${['Vegetation (NDVI)', 'Bare soil (BSI)', 'Brightness'].map((x, i) => `<button class="chip" data-m="${i}" aria-pressed="${i === 1}">${x}</button>`).join('')}</div></div><div id="O"></div><p class="read" id="OT"></p></section></div>
<section class="block card pad" id="cs"><h2>Dated evidence</h2><p class="muted" style="margin-bottom:14px">What was seen or reported, and when. No phase is guessed between dates.</p><div class="scroll"><table><thead><tr><th>Date</th><th>Event</th><th>What the evidence shows</th><th>Source</th></tr></thead><tbody>${p.events.map((e) => `<tr><td class="meta" style="white-space:nowrap">${e.date ? day(e.date) : 'Undated'}</td><td><b>${esc(e.title)}</b></td><td>${esc(e.text)}</td><td>${e.url ? `<a href="${esc(e.url)}" target="_blank" rel="noopener">${esc(e.source)}</a>` : esc(e.source)}</td></tr>`).join('') || '<tr><td colspan="4">No dated evidence recorded.</td></tr>'}</tbody></table></div></section>
<section class="block card pad" id="dl"><h2>DLD record</h2><p class="muted" style="margin-bottom:14px">Dubai Land Department export, ${day(p.snap || D.snapshot)}. Progress is what the registry reports, not a satellite estimate.</p>${p.number ? `<dl class="facts">${[fact('Project number', p.number), fact('Name in the DLD record', p.official && p.official.toLowerCase() !== p.name.toLowerCase() ? esc(p.official) : null), fact('Status', st(p)[0]), fact('Reported progress', pct(p)), fact('Start', day(p.start)), fact('Registry end date', day(p.due)), fact('Completion', p.completed ? day(p.completed) : null), fact('Units', p.units ? num(p.units) : null), fact('Villas or plots', p.villas ? num(p.villas) : null), fact('Floors', p.floors), fact('Plot area', p.plotArea ? num(p.plotArea) + ' m²' : null), fact('Registry plot code', esc(p.plotCode)), fact('Parcel ID', esc(p.parcel)), fact('Developer on record', p.developerRecord ? `<span lang="ar" dir="rtl">${esc(p.developerRecord)}</span>` : null), fact('Escrow agent', p.escrow ? `<span lang="ar" dir="rtl">${esc(p.escrow)}</span>` : null)].join('')}</dl>${p.description ? `<p class="muted" style="margin-top:14px">${esc(p.description)}</p>` : ''}` : '<p>No single registry project is matched to this site.</p>'}</section>
${
  log.length
    ? `<section class="block card pad" id="ch"><h2>What changed in the registry</h2><p class="muted" style="margin-bottom:14px">Differences between two saved DLD exports.</p><div class="scroll"><table><thead><tr><th>Field</th><th>${day(log[0][0])}</th><th>${day(log[0][1])}</th><th>Difference</th></tr></thead><tbody>${log
        .filter((c) => c[1] === log[0][1])
        .map((c) => {
          const F = {
              'new project': 'New in this export',
              status: 'Status',
              percent: 'Reported progress',
              start: 'Start',
              due: 'Registry end date',
              completed: 'Completion',
            },
            v = (x) =>
              x == null || x === ''
                ? 'Empty'
                : c[2] === 'percent'
                  ? Number(x).toFixed(1) + '%'
                  : c[2] === 'status' || c[2] === 'new project'
                    ? (ST[x] || [x])[0]
                    : day(x),
            n = c[2] === 'due' && c[3] && c[4] ? Math.round((new Date(c[4]) - new Date(c[3])) / 864e5) : null;
          return `<tr><td><b>${F[c[2]]}</b></td><td>${v(c[3])}</td><td>${v(c[4])}</td><td>${n ? `${Math.abs(n)} days ${n > 0 ? 'later' : 'earlier'}` : c[2] === 'percent' && c[3] != null && c[4] != null ? `${c[4] - c[3] >= 0 ? '+' : ''}${(c[4] - c[3]).toFixed(1)} points` : ''}</td></tr>`;
        })
        .join('')}</tbody></table></div></section>`
    : ''
}
${feats.map((f) => `<section class="block card pad" id="f-${f.name}"><h2>${esc(f.title)}</h2><div data-feature="${f.name}" style="margin-top:10px"></div><p class="meta" style="margin-top:14px">Updated ${day(f.made_on)}</p></section>`).join('')}
<section class="block card pad" id="so"><h2>Where this comes from</h2><p style="margin-top:10px"><b>Position:</b> ${esc(p.positionText)}${p.point ? ` <span class="meta">${p.point[1].toFixed(5)}, ${p.point[0].toFixed(5)}</span>` : ''}</p><ul style="margin-top:10px;padding-left:20px">${p.links.map((l) => `<li><a href="${esc(l[1])}" target="_blank" rel="noopener">${esc(l[0])}</a></li>`).join('')}</ul></section></div>`;
  bindTabs();
  drawFeatures(feats, p);
  const near = view(p),
    V = document.getElementById('V');
  let full = near.all,
    pick,
    metric = 1;
  const both = (m) => pick?.(m);
  const vv = col(id, 'radar', 0),
    vh = col(id, 'radar', 1),
    R = document.getElementById('R');
  if (!sig(id)) {
    viewer(V, p);
    R.innerHTML = '<p class="empty">No position is confirmed, so nothing was measured.</p>';
    document.getElementById('RT').hidden = true;
    document.getElementById('O').innerHTML = R.innerHTML;
    document.getElementById('OT').hidden = true;
    document.getElementById('OC').hidden = true;
    return;
  }
  const paint = () => {
    const first = full ? 12 : near.first,
      b = document.getElementById('WB');
    pick = viewer(
      V,
      p,
      near.all
        ? 0
        : full
          ? Math.max(
              0,
              p.frames.dates.findIndex((x) => x.date >= '2016'),
            )
          : near.from,
    );
    document.getElementById('W').hidden = near.all;
    document.getElementById('WT').textContent = full
      ? 'Showing everything from 2016.'
      : `Charts start about 1 year before the DLD start date, ${day(p.start)}. Photos start with an earlier capture, and the gap depends on the dates available.`;
    b.textContent = full ? 'Start near the project' : 'Show from 2016';
    b.onclick = () => {
      full = !full;
      paint();
    };
    chart(
      R,
      [
        { n: 'VV', v: vv, c: '#17695a' },
        { n: 'VH', v: vh, c: '#b0612a' },
      ],
      { d: 0, u: ' dB', events: events(p), label: 'Monthly radar echo strength for ' + p.name, pick: both, first },
    );
    const d = delta(vv, first);
    document.getElementById('RT').textContent = d
      ? `VV averaged ${d.a.toFixed(1)} dB in the 12 months from ${mon(d.from)} and ${d.b.toFixed(1)} dB over the last 12. That is ${Math.abs(d.d).toFixed(1)} dB ${d.d >= 0 ? 'stronger' : 'weaker'}. ${Math.abs(d.d) < 1.5 ? 'This is a small change.' : d.d > 0 ? 'A rise like this is consistent with new structures, but radar alone cannot confirm a stage.' : 'A fall can follow demolition, clearance or smoother ground.'} Click the chart to jump the images to that month.`
      : '';
    const H = [
      'Higher means more green plants.',
      'Higher means more exposed sand or soil.',
      'How bright the surface looks in visible light.',
    ];
    const od = (k) => {
      document.getElementById('OH').textContent = H[k];
      const v = col(id, 'optical', k);
      chart(document.getElementById('O'), [{ n: ['NDVI', 'BSI', 'Brightness'][k], v, c: '#17695a' }], {
        d: 2,
        events: events(p),
        label: 'Monthly optical index for ' + p.name,
        pick: both,
        first: full ? 0 : first,
      });
      const q = delta(v, full ? 0 : first);
      document.getElementById('OT').textContent = q
        ? `Average moved from ${q.a.toFixed(3)} (12 months from ${mon(q.from)}) to ${q.b.toFixed(3)} (last 12 months).`
        : 'Too few clear scenes for a summary.';
    };
    document.getElementById('OC').onclick = (e) => {
      const b = e.target.closest('[data-m]');
      if (!b) return;
      document.querySelectorAll('#OC .chip').forEach((x) => x.setAttribute('aria-pressed', x === b));
      metric = +b.dataset.m;
      od(metric);
    };
    od(metric);
  };
  paint();
}
