function compare(first) {
  const pool = P.filter((p) => sig(p.id));
  let ids = [byId.has(first) ? first : 'af-2395', first === 'af-3400' ? 'af-2395' : 'af-3400'];
  if (ids[0] === ids[1]) ids[1] = 'af-2951';
  app.innerHTML = `<div class="wrap"><section class="block"><h1>Compare projects</h1><p class="muted">Same measures, same months, side by side.</p><div class="grid g2" id="C" style="margin-top:20px"></div></section></div>`;
  const C = document.getElementById('C');
  const range = () => {
    const a = ids.flatMap((i) => col(i, 'radar', 0)).filter((x) => x != null);
    return a;
  };
  const draw = () => {
    C.innerHTML = ids
      .map((i, k) => {
        const p = byId.get(i),
          d = delta(col(i, 'radar', 0));
        return `<div class="card pad"><select class="field" style="width:100%" data-k="${k}" aria-label="Project ${k + 1}">${pool.map((x) => `<option value="${x.id}"${x.id === i ? ' selected' : ''}>${esc(x.name)}</option>`).join('')}</select><div class="pic" style="margin:16px 0;${thumb(p)}"></div><table><tbody>${[
          ['Type', esc(p.kind)],
          ['Area', esc(p.area)],
          ['Developer', esc(p.developer || 'Not published')],
          ['Status', stat(p)],
          ['Reported progress', pct(p) || 'Not reported'],
          ['Registry start', day(p.start)],
          [p.completed ? 'Completion' : 'Registry end date', day(p.completed || p.due)],
          ['Homes', p.units || p.villas ? num(p.units || p.villas) : 'Not reported'],
          ['VV change since 2017', d ? (d.d >= 0 ? '+' : '') + d.d.toFixed(1) + ' dB' : 'Not measured'],
        ]
          .map((x) => `<tr><td class="muted">${x[0]}</td><td><b>${x[1]}</b></td></tr>`)
          .join(
            '',
          )}</tbody></table><h3 style="margin-top:18px">Radar VV</h3><div data-r="${i}"></div><a class="btn alt" style="margin-top:12px" href="#/project/${i}">View project</a></div>`;
      })
      .join('');
    C.querySelectorAll('[data-r]').forEach((h) =>
      chart(h, [{ n: 'VV', v: col(h.dataset.r, 'radar', 0), c: '#17695a' }], {
        d: 0,
        u: ' dB',
        events: events(byId.get(h.dataset.r)),
        label: 'Radar VV',
        first: 12,
        h: 320,
      }),
    );
    C.querySelectorAll('select').forEach(
      (s) =>
        (s.onchange = () => {
          ids[+s.dataset.k] = s.value;
          draw();
        }),
    );
  };
  draw();
}
function dld() {
  let key = 'name',
    dir = 1,
    q = '',
    s = '',
    w = '',
    cap = 150;
  const F = REG,
    cols = [
      ['number', 'No.', 1],
      ['name', 'Project'],
      ['area', 'Community'],
      ['kind', 'Type'],
      ['developer', 'Developer'],
      ['status', 'Status'],
      ['percent', 'Reported', 1],
      ['start', 'Start'],
      ['due', 'Registry end'],
      ['completed', 'Completed'],
      ['match', 'Position'],
    ];
  app.innerHTML = `<div class="wrap"><section class="block"><div class="sechead"><div><h1>DLD data</h1><p class="muted">All ${num(F.length)} projects from the Dubai Land Department files. Last full file ${day(D.snapshot)}, latest update ${day(DB.snapshot || D.snapshot)}.</p></div><button class="btn alt" id="csv">Download CSV</button></div><div class="card pad"><div class="row"><input class="field grow" type="search" id="q" placeholder="Name, developer or number" aria-label="Search records"><select class="field" id="w" aria-label="Community">${opts(uniq(F.map((p) => p.area)), '', 'Any community')}</select><select class="field" id="s" aria-label="Status">${opts(
    uniq(F.map((p) => p.status)).map((x) => [x, (ST[x] || [x])[0]]),
    '',
    'Any status',
  )}</select><span class="meta" id="n" aria-live="polite"></span></div><div class="scroll" style="margin-top:16px"><table><thead><tr>${cols.map((c) => `<th class="${c[2] ? 'n' : ''}"><button data-s="${c[0]}">${c[1]}</button></th>`).join('')}</tr></thead><tbody></tbody></table></div><p style="text-align:center;margin-top:16px"><button class="btn alt" id="mr">Show more</button></p></div></section></div>`;
  document.getElementById('mr').onclick = () => {
    cap += 300;
    draw();
  };
  const MT = { plain: 'Not placed yet', good: 'Matched', approximate: 'Approximate', unconfirmed: 'Waiting for a check' };
  let r = [];
  const draw = () => {
    r = F.filter((p) => match(p, { q, status: s, area: w })).sort((a, b) => {
      const x = a[key] ?? '',
        y = b[key] ?? '';
      return (typeof x === 'number' && typeof y === 'number' ? x - y : String(x).localeCompare(String(y))) * dir;
    });
    document.getElementById('n').textContent = num(r.length) + ' records';
    document.getElementById('mr').hidden = r.length <= cap;
    app.querySelector('tbody').innerHTML = r
      .slice(0, cap)
      .map(
        (p) =>
          `<tr><td class="n">${p.number}</td><td><a href="#/project/${p.id}"><b>${esc(p.name)}</b></a></td><td>${esc(p.area)}</td><td>${p.kind}</td><td>${esc(p.developer || 'Not published')}</td><td style="white-space:nowrap">${stat(p)}</td><td class="n">${pct(p) || ''}</td>${['start', 'due', 'completed'].map((k) => `<td style="white-space:nowrap">${p[k] ? day(p[k]) : ''}</td>`).join('')}<td>${MT[p.match]}</td></tr>`,
      )
      .join('');
  };
  app.querySelector('thead').onclick = (e) => {
    const b = e.target.closest('[data-s]');
    if (b) {
      dir = key === b.dataset.s ? -dir : 1;
      key = b.dataset.s;
      draw();
    }
  };
  document.getElementById('q').oninput = (e) => {
    q = e.target.value;
    draw();
  };
  document.getElementById('s').onchange = (e) => {
    s = e.target.value;
    draw();
  };
  document.getElementById('w').onchange = (e) => {
    w = e.target.value;
    draw();
  };
  document.getElementById('csv').onclick = () => {
    const k = [
      'number',
      'name',
      'arabic',
      'area',
      'kind',
      'developer',
      'status',
      'percent',
      'start',
      'due',
      'completed',
      'units',
      'villas',
      'match',
    ];
    const t = '\ufeff' + [k.join(','), ...r.map((p) => k.map((x) => `"${String(p[x] ?? '').replace(/"/g, '""')}"`).join(','))].join('\r\n');
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([t], { type: 'text/csv' }));
    a.download = 'milestone-dld-projects.csv';
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  draw();
}
function watch() {
  const a = P.filter((p) => saved.has(p.id));
  app.innerHTML = `<div class="wrap"><section class="block"><h1>Watchlist</h1><p class="muted" style="margin-bottom:20px">Saved in this browser only.</p>${a.length ? `<div class="grid">${a.map(card).join('')}</div>` : '<div class="card empty">Nothing saved yet. Use the bookmark on any project.<br><br><a class="btn" href="#/projects">Browse projects</a></div>'}</section></div>`;
}
function sources() {
  const c = (k) => F.filter((p) => p.match === k).length,
    auto = D.communities.filter((x) => x.auto);
  app.innerHTML = `<div class="wrap" style="max-width:960px"><section class="block"><h1>Sources and method</h1><p class="muted" style="font-size:16px;margin-top:8px">What each part of the site is built from, and what it cannot tell you.</p><div class="card pad" style="margin-top:22px">
<details open><summary>Project records</summary><p>Dubai Land Department open data: projects export of ${day(DB.snapshot || D.snapshot)}, buildings export of 13 November 2026 and land registry of 27 October 2026. Each community lists the projects the registry places in that master project. Reported progress and dates are the registry's own.</p></details>
<details><summary>Where each project sits</summary><p>The registry gives parcel numbers but no coordinates. Positions combine names in OpenStreetMap and Overture Maps, points published on project pages, the order of registry plot codes along each road, and dated images. In Al Furjan, checked by hand, ${c('good')} projects match on at least two of these. ${c('approximate')} are approximate and ${c('unconfirmed')} is not confirmed. ${auto
    .map((x) => {
      const a = inCom(x);
      return `${esc(x.name)} was placed by the pipeline. ${a.filter((p) => p.point).length} of ${a.length} positions passed the checks and the rest are held.`;
    })
    .join(' ')} Pins are points, not legal boundaries.</p></details>
<details><summary>Radar</summary><p>Sentinel-1 RTC, one descending orbit per area, one pass per month nearest mid-month. The value is the average VV and VH echo inside a circle: 30 m for a building, 120 m for a community, and 50 to 150 m for the study sites.</p></details>
<details><summary>Optical</summary><p>Sentinel-2 L2A, the clearest scene each month. Cloud and shadow pixels are removed before averaging. Months without a clear scene stay empty.</p></details>
<details><summary>High-resolution images</summary><p>Esri World Imagery Wayback. The date shown is the capture date Esri lists for that spot, not the release date. Esri publishes the archive but does not own the satellites. Vantor does: it was called DigitalGlobe, then Maxar, and took its current name in 2025. The satellite under each date comes from Esri’s metadata. These images are for local student research and should not be republished. The map loads the same archive live from Esri, using the release of 17 December 2026, and shows saved photos when there is no internet. Its street and place names come from Esri, HERE, Garmin and OpenStreetMap contributors.</p></details>
<details><summary>Limits</summary><ul><li>Radar and optical changes support a construction story but do not prove a stage.</li><li>A 30 m circle can include roads and neighbouring buildings.</li><li>Developer names come from public project pages and may lag behind changes.</li><li>There is no completion forecast on this site.</li></ul></details></div></section></div>`;
}
