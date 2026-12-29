/* ---- pages ---- */
function explore() {
  const f = {};
  app.innerHTML = `<div class="hero"${PHOTOS ? ` style="background-image:linear-gradient(#1c2b2722,#1c2b2744),url('${IMG}${D.maps.furjan.file}')"><span class="credit">Al Furjan · Esri Wayback · ${day(D.maps.furjan.date)}</span>` : '>'}<div class="wrap" style="width:100%"><div class="panel"><h1>Watch Dubai's off-plan projects rise from space</h1><p>Dated satellite images, radar signals and Dubai Land Department records, side by side.</p></div></div></div>
<div class="wrap"><form class="card search"><div class="chips" role="group" aria-label="Type"><button type="button" class="chip" data-kind="" aria-pressed="true">All</button>${KINDS.map((k) => `<button type="button" class="chip" data-kind="${k}" aria-pressed="false">${KN[k]}</button>`).join('')}</div><div class="row" style="margin-top:14px"><input class="field grow" type="search" name="q" placeholder="Search a project, developer or number" aria-label="Search"><select class="field" name="status" aria-label="Status">${opts(
    uniq(P.map((p) => p.status)).map((s) => [s, (ST[s] || [s])[0]]),
    '',
    'Any status',
  )}</select><button class="btn">Search projects</button></div></form>
<section class="block"><div class="sechead"><div><h2>Al Furjan, project by project</h2><p class="muted">Every project the land registry lists under the Al Furjan master community.</p></div><a class="btn" href="#/projects/al-furjan">Open Al Furjan</a></div>
<div class="grid">${KINDS.slice(0, 4)
    .map((k) => {
      const a = F.filter((p) => p.kind === k),
        x =
          a.find(
            (p) =>
              p.id ===
              { Community: 'af-2261', 'Villas and townhouses': 'af-2667', Apartments: 'af-2395', 'Hotel apartments': 'af-1789' }[k],
          ) || a[0];
      return `<article class="card pc"><div class="pic" style="${thumb(x)}"></div><h3><a href="#/projects/al-furjan/${encodeURIComponent(k)}">${KN[k]}</a></h3><p class="muted">${a.length} projects, ${a.filter((p) => p.status === 'FINISHED').length} finished</p></article>`;
    })
    .join('')}</div></section>
<section class="block"><div class="sechead"><h2>Monitored sites</h2><span class="meta">The first study sites, checked against DLD</span></div><div class="grid">${P.filter(
    (p) => p.study,
  )
    .map(card)
    .join('')}</div></section>
<section class="block"><div class="sechead"><h2>How it works</h2></div><div class="grid">${[
    ['Find the project', 'Search registry projects by name, developer or number.'],
    ['Watch it from space', 'Step through dated images, from 10 m monthly scenes to half-metre captures.'],
    ['Read the signals', 'See how radar and optical measurements changed at the same spot.'],
    ['Check the evidence', 'Compare what is visible with the registry dates and reported progress.'],
  ]
    .map(
      (x, i) =>
        `<div class="card pad"><p class="meta" style="color:var(--green)">STEP 0${i + 1}</p><h3 style="margin:10px 0 6px">${x[0]}</h3><p class="muted">${x[1]}</p></div>`,
    )
    .join('')}</div></section>
<section class="block grid g3">${[
    [num(REG.length), 'Registry projects on the site', `${SEENP.length} have satellite images and charts so far.`],
    [num(D.counts.scenes), 'Satellite scenes sampled', 'Monthly Sentinel-1 radar and Sentinel-2 optical, 2016 to 2026.'],
    [num(D.counts.dld), 'Projects in the last full DLD file', `Dated ${day(D.snapshot)}. Newer projects come from later updates.`],
  ]
    .map((x) => `<div class="card pad stat"><b>${x[0]}</b><h3 style="margin-top:8px">${x[1]}</h3><p class="muted">${x[2]}</p></div>`)
    .join('')}</section></div>`;
  const form = app.querySelector('form');
  bindFilters(form, f, () => {});
  form.onsubmit = (e) => {
    e.preventDefault();
    pre = { kind: f.kind || '', q: form.q.value, status: form.status.value };
    location.hash = '#/projects';
  };
}
let pre = null;
function projects(place, kind) {
  if (place) {
    const x = PLACES.find((p) => p.slug === place);
    if (x) return communityPage(x, kind);
    app.innerHTML = '<p class="empty">Place not found. <a href="#/projects">See all places</a></p>';
    return;
  }
  const f = pre || {},
    searched = !!pre;
  pre = null;
  app.innerHTML = `<div class="wrap"><section class="block"><h1>Projects</h1><p class="muted">Choose a place to see its timeline, projects, developers and charts.</p><div class="grid" style="margin-top:20px">${PLACES.filter(
    (x) => x.list.some((p) => p.frames),
  )
    .map(placeCard)
    .join(
      '',
    )}</div></section><section class="block card pad"><div class="sechead" style="margin-bottom:14px"><div><h2>More communities</h2><p class="muted">Registry records for the rest of Dubai. Satellite history is added one community at a time.</p></div><input class="field" type="search" id="PQ" placeholder="Find a community" aria-label="Find a community"></div><div class="scroll" style="max-height:430px"><table><thead><tr><th>Community</th><th class="n">Projects</th><th class="n">Finished</th><th class="n">Under construction</th><th class="n">Past end date</th></tr></thead><tbody id="PT"></tbody></table></div></section><section class="block" id="all"><div class="sechead"><div><h2>Search every project</h2><p class="muted">Across all places.</p></div></div><div id="L"></div></section></div>`;
  {
    const rest = PLACES.filter((x) => !x.list.some((p) => p.frames)),
      q = document.getElementById('PQ');
    (q.oninput = () => {
      document.getElementById('PT').innerHTML =
        rest
          .filter((x) => x.name.toLowerCase().includes(q.value.toLowerCase().trim()))
          .map(
            (x) =>
              `<tr><td><a href="#/projects/${x.slug}"><b>${esc(x.name)}</b></a></td><td class="n">${x.list.length}</td><td class="n">${x.list.filter((p) => p.status === 'FINISHED').length}</td><td class="n">${x.list.filter((p) => p.status === 'ACTIVE').length}</td><td class="n">${x.list.filter(late).length}</td></tr>`,
          )
          .join('') || '<tr><td colspan="5">No community matches.</td></tr>';
    })();
  }
  listing(document.getElementById('L'), P, f, true);
  if (searched) jump('all');
}
function placePage(x) {
  const p = x.list[0],
    b = p.box && D.frames[p.box];
  app.innerHTML = `${tabs([['ov', 'Overview'], ...(b ? [['tl', 'Timeline']] : []), ['pr', 'Projects']])}<div class="wrap"><section class="block" id="ov">${crumbs([x.name])}<h1 style="margin-top:6px">${esc(x.name)}</h1><p class="muted" style="font-size:16px;margin-top:8px">${x.list.length} monitored project${x.list.length > 1 ? 's' : ''} here so far.</p></section>${b ? '<section class="block card pad" id="tl"><h2>Ten years from orbit</h2><p class="muted" style="margin:4px 0 16px">Press play to watch the site change.</p><div id="G" style="max-width:820px;margin:auto"></div></section>' : ''}<section class="block" id="pr"><div class="sechead"><h2>Projects</h2></div><div class="grid">${x.list.map(card).join('')}</div></section></div>`;
  bindTabs();
  if (b) growth(document.getElementById('G'), p.box, x.name);
}
function communityPage(x, kind) {
  const F = x.list,
    A = x.com.aligned,
    G = x.com.box && D.frames[x.com.box],
    held = F.filter((p) => !p.point).length,
    fin = F.filter((p) => p.status === 'FINISHED'),
    act = F.filter((p) => p.status === 'ACTIVE');
  const dev = {};
  F.forEach((p) => {
    const k = p.developer || 'Not published';
    (dev[k] ??= []).push(p);
  });
  const top = Object.entries(dev).sort((a, b) => b[1].length - a[1].length);
  app.innerHTML = `${tabs([['ov', 'Overview'], ...(G ? [['tl', 'Timeline']] : []), ['pr', 'Projects'], ...(A ? [['ra', 'Radar']] : []), ['de', 'Developers'], ['co', 'Completions']])}<div class="wrap"><section class="block" id="ov">${crumbs([x.name])}<div class="sechead" style="margin-top:6px"><div><h1>${esc(x.name)}</h1><p class="muted" style="max-width:680px;font-size:16px;margin-top:8px">${esc(x.com.intro)}${x.com.plain ? `${F.length} project${F.length > 1 ? 's' : ''} from the Dubai Land Department registry. ${F.length - held ? `${F.length - held} ${F.length - held > 1 ? 'have' : 'has'} satellite history so far.` : 'Satellite history has not been added here yet.'}` : `All ${F.length} projects from the Dubai Land Department registry are here, with images, radar and optical history for the ${F.length - held} that have a position.${held > 1 ? ` The other ${held} are waiting for a position check.` : ''}`}</p></div>${x.com.plain ? '' : `<a class="btn" href="#/map/${x.slug}">Open the map</a>`}</div>
<div class="grid">${[
    [F.length, 'registered projects'],
    [fin.length, 'finished'],
    [act.length, 'under construction'],
    [F.filter(late).length, 'active past their registry end date'],
  ]
    .map((x) => `<div class="card pad stat"><b>${x[0]}</b><p class="muted">${x[1]}</p></div>`)
    .join('')}</div></section>
${G ? `<section class="block card pad" id="tl"><h2>Ten years from orbit</h2><p class="muted" style="margin:4px 0 16px">Press play to watch ${x.com.plain ? 'the study site' : 'the community'} change.</p><div id="G"${x.com.plain ? ' style="max-width:820px;margin:auto"' : ''}></div></section>` : ''}
<section class="block" id="pr"><div class="sechead"><h2>All projects</h2></div><div id="L"></div></section>
${A ? `<section class="block card pad" id="ra"><h2>What radar saw as buildings rose</h2><p class="muted" style="margin:4px 0 8px;max-width:800px">Change in Sentinel-1 VV echo strength around ${A.n} finished apartment projects, lined up on each project's registry start date. Zero is each site's own average in the 12 months before that date.</p><div id="A"></div><p class="read">${A.text}</p></section>` : ''}
<section class="block g2 grid"><div class="card pad" id="de"><h2>Developers</h2><p class="muted" style="margin-bottom:12px">Names as published on project pages. The registry export mostly names the master developer.</p><div class="scroll" style="max-height:420px"><table><thead><tr><th>Developer</th><th class="n">Projects</th><th class="n">Finished</th></tr></thead><tbody>${top.map(([k, a]) => `<tr><td>${esc(k)}</td><td class="n">${a.length}</td><td class="n">${a.filter((p) => p.status === 'FINISHED').length}</td></tr>`).join('')}</tbody></table></div></div>
<div class="card pad" id="co"><h2>Completions by year</h2><p class="muted" style="margin-bottom:12px">Registry completion dates for finished projects. Later years are registry end dates, not forecasts.</p><div id="Y"></div></div></section></div>`;
  if (G) growth(document.getElementById('G'), x.com.box, x.name);
  listing(document.getElementById('L'), F, { kind: kind || '' }, false);
  if (A) aligned(document.getElementById('A'), A);
  years(document.getElementById('Y'), F);
  bindTabs();
  if (kind) jump('pr');
}
function aligned(h, a) {
  const W = 1000,
    H = 280,
    L = 52,
    T = 16,
    B = 34,
    ks = a.month,
    lo = Math.min(...a.q1) - 0.5,
    hi = Math.max(...a.q3) + 0.5,
    X = (k) => L + ((k - ks[0]) / (ks.at(-1) - ks[0])) * (W - L - 14),
    Y = (v) => T + ((hi - v) / (hi - lo)) * (H - T - B);
  let s = '';
  for (let v = Math.ceil(lo / 2) * 2; v <= hi; v += 2)
    s += `<line x1="${L}" x2="${W - 14}" y1="${Y(v)}" y2="${Y(v)}" stroke="${v ? '#e9e1d1' : '#8b978f'}"/><text x="${L - 8}" y="${Y(v) + 4}" text-anchor="end">${v > 0 ? '+' : ''}${v}</text>`;
  ks.forEach((k) => {
    if (k % 12 === 0) s += `<text x="${X(k)}" y="${H - 10}" text-anchor="middle">${k ? (k > 0 ? '+' : '') + k / 12 + 'y' : 'start'}</text>`;
  });
  const line = (v) => v.map((y, i) => (i ? 'L' : 'M') + X(ks[i]).toFixed(1) + ' ' + Y(y).toFixed(1)).join('');
  s += `<path d="${line(a.q3)}${a.q1
    .map((y, i) => [X(ks[i]), Y(y)])
    .reverse()
    .map((p) => 'L' + p.join(' '))
    .join(
      '',
    )}Z" fill="#17695a" opacity=".16"/><path d="${line(a.med)}" fill="none" stroke="#17695a" stroke-width="3"/><line x1="${X(0)}" x2="${X(0)}" y1="${T}" y2="${H - B}" stroke="#7a2e00" stroke-dasharray="5 4"/>`;
  h.innerHTML = `<div class="legend"><span><i style="background:#17695a"></i>Middle project (median), dB</span><span><i style="background:#17695a44;height:10px"></i>Middle half of projects</span></div><svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Median radar change after registry start">${s}</svg>`;
}
function years(h, F) {
  const c = {};
  F.forEach((p) => {
    const d = p.completed || p.due;
    if (!d || (p.completed === '' && p.status === 'FINISHED')) return;
    const y = d.slice(0, 4);
    (c[y] ??= [0, 0])[p.status === 'FINISHED' ? 0 : 1]++;
  });
  const ys = Object.keys(c).sort(),
    mx = Math.max(...ys.map((y) => c[y][0] + c[y][1])),
    w = 560 / ys.length;
  h.innerHTML = `<div class="legend"><span><i style="background:#17695a;height:10px"></i>Completed</span><span><i style="background:#e0b070;height:10px"></i>Registry end date</span></div><svg class="chart" viewBox="0 0 560 250" role="img" aria-label="Projects by completion year">${ys
    .map((y, i) => {
      const [a, b] = c[y],
        u = 190 / mx;
      return `<rect x="${i * w + 4}" width="${w - 8}" y="${215 - a * u}" height="${a * u}" fill="#17695a"/><rect x="${i * w + 4}" width="${w - 8}" y="${213 - (a + b) * u}" height="${Math.max(0, b * u)}" fill="#e0b070"/><text x="${i * w + w / 2}" y="${207 - (a + b) * u}" text-anchor="middle">${a + b}</text><text x="${i * w + w / 2}" y="234" text-anchor="middle">${"'" + y.slice(2)}</text>`;
    })
    .join('')}</svg>`;
}
