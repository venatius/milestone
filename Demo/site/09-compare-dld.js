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
/* ---- the DLD table ---- */
function dld() {
  const f = readQuery(['q', 'area', 'status', 'by', 'down', 'n']),
    step = 100,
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
    ],
    MT = { plain: 'Not placed yet', good: 'Matched', approximate: 'Approximate', unconfirmed: 'Waiting for a check' };
  if (!cols.some((c) => c[0] === f.by)) f.by = 'name';
  app.innerHTML = `<div class="wrap"><section class="block"><div class="sechead"><div><h1>DLD data</h1><p class="muted lead">All ${num(REG.length)} projects from the Dubai Land Department (DLD) files. Last full file ${day(D.snapshot)}, latest update ${day(DB.snapshot || D.snapshot)}.</p></div><button class="btn alt" id="csv">Download CSV</button></div><div class="card pad"><div class="row"><input class="field grow" type="search" data-f="q" value="${esc(f.q)}" placeholder="Name, developer or number" aria-label="Search records" autocomplete="off" spellcheck="false"><select class="field" data-f="area" aria-label="Community" style="max-width:260px">${opts(uniq(REG.map((p) => p.area)), f.area, 'Any community')}</select><select class="field" data-f="status" aria-label="Status">${opts(statuses(REG), f.status, 'Any status')}</select></div><p class="meta" id="n" role="status" style="margin:14px 0 8px"></p><div class="scroll" tabindex="0" role="region" aria-label="DLD records"><table class="records"><thead><tr>${cols.map((c) => `<th scope="col"${c[2] ? ' class="n"' : ''}><button data-s="${c[0]}">${c[1]}</button></th>`).join('')}</tr></thead><tbody></tbody></table></div><p class="center"><button class="btn alt" id="mr">Show more</button></p></div></section></div>`;
  const body = app.querySelector('tbody'),
    more = document.getElementById('mr'),
    empty = (v) => v == null || v === '';
  let list = [];
  const order = (a, b) => {
    const x = a[f.by],
      y = b[f.by],
      way = f.down ? -1 : 1;
    if (empty(x) || empty(y)) return empty(x) - empty(y); /* empty cells stay last in both directions */
    if (typeof x === 'number' && typeof y === 'number') return (x - y) * way;
    return latin(String(y)) - latin(String(x)) || AZ.compare(x, y) * way;
  };
  /* dates and text use the same comparison, but a date has no letters, so the Latin rule only touches names */
  const draw = () => {
    const found = search(REG, f),
      n = Math.max(step, +f.n || 0);
    list = [...found.list].sort(order);
    document.getElementById('n').textContent =
      many(list.length, 'record') + (found.close && list.length ? `. Nothing matches “${f.q}” exactly. These are close.` : '');
    more.hidden = list.length <= n;
    app.querySelectorAll('th[scope=col]').forEach((th) => {
      const on = th.firstChild.dataset.s === f.by;
      on ? th.setAttribute('aria-sort', f.down ? 'descending' : 'ascending') : th.removeAttribute('aria-sort');
    });
    body.innerHTML =
      list
        .slice(0, n)
        .map(
          (p) =>
            `<tr><td class="n">${p.number}</td><th scope="row"><a href="#/project/${esc(p.id)}">${esc(p.name)}</a></th><td>${esc(p.area)}</td><td>${esc(p.kind)}</td><td>${esc(p.developer || 'Not published')}</td><td class="line">${stat(p)}</td><td class="n">${pct(p) || ''}</td>${['start', 'due', 'completed'].map((k) => `<td class="line">${p[k] ? day(p[k]) : ''}</td>`).join('')}<td>${esc(MT[p.match] || p.match)}</td></tr>`,
        )
        .join('') || `<tr><td colspan="${cols.length}">No record matches.</td></tr>`;
  };
  const change = () => {
    if (!body.isConnected) return;
    writeQuery({ ...f, by: f.by === 'name' ? '' : f.by });
    draw();
  };
  const typed = later(change, 120);
  app.querySelector('.card').addEventListener('input', (e) => {
    f[e.target.dataset.f] = e.target.value;
    f.n = '';
    e.target.dataset.f === 'q' ? typed() : change();
  });
  app.querySelector('thead').onclick = (e) => {
    const by = e.target.closest('[data-s]')?.dataset.s;
    if (!by) return;
    f.down = by === f.by && !f.down ? '1' : '';
    f.by = by;
    change();
  };
  more.onclick = () => {
    const first = Math.max(step, +f.n || 0);
    f.n = String(first + 200);
    change();
    body.rows[first]?.querySelector('a').focus({ preventScroll: true });
  };
  document.getElementById('csv').onclick = () => {
    const keys = 'number name arabic area kind developer developerRecord status percent start due completed units villas match'.split(' ');
    const cell = (v) => `"${String(v ?? '').replace(/"/g, '""')}"`;
    const text = '\ufeff' + [keys.join(','), ...list.map((p) => keys.map((k) => cell(p[k])).join(','))].join('\r\n');
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([text], { type: 'text/csv' }));
    a.download = 'milestone-dld-projects.csv';
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  draw();
}
function watch() {
  const a = P.filter((p) => saved.has(p.id));
  app.innerHTML = `<div class="wrap"><section class="block"><h1>Watchlist</h1><p class="muted lead">Saved in this browser only.</p>${a.length ? `<div class="hits">${a.map(card).join('')}</div>` : '<div class="card empty"><p>Nothing saved yet. Use the bookmark on any project.</p><p><a class="btn" href="#/projects">Find a project</a></p></div>'}</section></div>`;
}
/* ---- sources ---- */
function sources() {
  const c = (k) => F.filter((p) => p.match === k).length,
    auto = D.communities.filter((x) => x.auto),
    scenes = D.counts.scenes,
    years = `${scenes.opticalFrom.slice(0, 4)} to ${scenes.to.slice(0, 4)}`,
    shapes = (D.features || []).find((x) => x.name === 'outlines')?.records || [],
    traced = shapes.filter((r) => r.method === 'traced').length,
    unsigned = shapes.filter((r) => !r.checked_by).length;
  const part = (title, html, open) => `<details${open ? ' open' : ''}><summary>${title}</summary>${html}</details>`;
  app.innerHTML = `<div class="wrap" style="max-width:960px"><section class="block"><h1>Sources and method</h1><p class="muted lead">What each part of the site is built from, and what it cannot tell you.</p>
<div class="card pad trust"><h2>How far to trust this</h2><ul>
<li><b>Registry facts:</b> copied from Dubai Land Department (DLD) files, each with its record date. The registry can be late or wrong.</li>
<li><b>Dated pictures:</b> real satellite images. They show the site on that day, not today.</li>
<li><b>Radar and optical charts:</b> real measurements of a small circle. They show change, not its cause.</li>
${hasFeature('stages') ? '<li><b>Construction stage:</b> a provisional suggestion by a small model. It can be wrong. Look at the picture.</li>' : ''}
<li><b>${hasFeature('forecast') ? 'Completion forecast:</b> provisional. Read how it was tested on the project page.' : 'Completion dates:</b> this site does not predict any.'}</li>
</ul><p class="read">Research demo, not legal or financial advice. Before you pay, check the project with the DLD and read your contract.</p></div>
<div class="card pad" style="margin-top:22px">
${part('Project records', `<p>Dubai Land Department open data: projects export of ${day(DB.snapshot || D.snapshot)}, buildings export of 13 November 2026 and land registry of 27 October 2026. Each area lists the projects the registry places in that master project. Reported progress and dates are the registry's own.</p>`, true)}
${part(
  'Where each project sits',
  `<p>The registry gives parcel numbers but no coordinates. Positions combine names in OpenStreetMap and Overture Maps, points published on project pages, the order of registry plot codes along each road, and dated images. In ${esc(D.communities[0].name)}, checked by hand, ${many(c('good'), 'project')} match on at least two of these. ${c('approximate')} are approximate and ${c('unconfirmed')} not confirmed.</p><p>${auto
    .map((x) => {
      const a = inCom(x);
      return `${esc(x.name)}: ${a.filter((p) => p.point).length} of ${a.length} placed.`;
    })
    .join(
      ' ',
    )} These areas were placed by the pipeline, and positions that failed a check are held. Pins are points, not legal boundaries.</p>`,
)}
${shapes.length ? part('Project outlines', `<p>${shapes.length} projects have a shape on the map. ${shapes.length - traced} come from OpenStreetMap and ${traced} were traced by the team from dated satellite photos. Each was compared with a photo when it was added, but ${unsigned === shapes.length ? 'no teammate has signed any of them off yet' : `${unsigned} are not signed off by a teammate yet`}. They are not legal plot boundaries.</p>`) : ''}
${part('Radar', `<p>Sentinel-1 RTC from ${mon(scenes.radarFrom)}, one descending orbit per area, one pass per month nearest mid-month. The value is the average VV and VH echo inside a circle: 30 m for a building, 120 m for a community, and 50 to 150 m for the study sites. ${num(scenes.radar)} different scenes.</p>`)}
${part('Optical', `<p>Sentinel-2 L2A from ${mon(scenes.opticalFrom)}, the clearest scene each month, 10 m per pixel. Cloud and shadow pixels are removed before averaging. Months without a clear scene stay empty. ${num(scenes.optical)} different scenes.</p>`)}
${part('High-resolution images', `<p>Esri World Imagery Wayback. The date shown is the capture date Esri lists for that spot, not the release date. Esri publishes the archive but does not own the satellites. Vantor does: it was called DigitalGlobe, then Maxar, and took its current name in 2025. The satellite under each date comes from Esri’s metadata. These images are for local student research and should not be republished. The map loads the same archive live from Esri${D.maps.dubai ? `, using the release of ${day(D.maps.dubai.release)}` : ''}.${PHOTOS ? ' It shows saved photos when there is no internet.' : ''} Its street and place names come from Esri, HERE, Garmin and OpenStreetMap contributors.</p>`)}
${
  hasFeature('stages')
    ? part(
        'Construction stage model',
        `<p>A small model suggests the visible stage on each photo date from radar and optical values. It is <b>provisional</b>.</p><ul><li>In its one final test, on 10 projects it had never seen, it matched the team's own labels on <b>71 of 87 photos (82%)</b>. Always answering the most common stage gets 58 of 87 (67%).</li><li><b>Its weakness:</b> it often misses buildings that are still going up. It found 3 of 16 “structure rising” photos, and called 6 of them “visually complete”.</li><li>10 projects are a small test, and nobody outside the team has checked the labels. The score says how often the model agrees with the labels, not how often it is right.</li></ul>`,
      )
    : ''
}
${part('Limits', `<ul><li>Radar and optical changes support a construction story but do not prove a stage.</li><li>A 30 m circle can include roads and neighbouring buildings, and can miss the echo of a tall tower. Radar can also change near a building that is already finished.</li><li>Developer names come from public project pages and may lag behind changes.</li><li>A project listed as active after its registry end date is not proof of a delay.</li>${hasFeature('forecast') ? '' : '<li>There is no completion forecast on this site.</li>'}</ul>`)}
${part('Credits and licences', `<ul><li>Contains modified Copernicus Sentinel data ${years}, processed through Microsoft Planetary Computer.</li><li>Place names and ${shapes.length ? `${shapes.length - traced} project outlines` : 'map names'} © OpenStreetMap contributors, under the <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">Open Database Licence (ODbL)</a>.</li><li>Place names from the Overture Maps Foundation.</li><li>High-resolution images: Esri World Imagery Wayback, Maxar / Vantor.</li><li>Registry: Dubai Land Department open data.</li></ul>`)}
</div></section></div>`;
}
