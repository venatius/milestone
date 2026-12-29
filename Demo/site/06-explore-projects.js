/* ---- pages ---- */
function explore() {
  const hero = D.pictures.hero,
    overdue = REG.filter(late),
    active = REG.filter((p) => p.status === 'ACTIVE'),
    dates = uniq(overdue.map((p) => p.snap || D.snapshot)),
    scenes = D.counts.scenes;
  app.innerHTML = `<div class="hero">${picture(hero, '', true)}${hero ? `<span class="credit">${esc(hero.place)} · ${PHOTOS ? 'Esri Wayback' : 'Sentinel-2'} · ${day(hero.date)}</span>` : ''}<div class="wrap"><div class="panel"><h1>Watch Dubai's off-plan projects rise from space</h1><p>Buying off-plan, before it is built? Check what the land registry says against dated satellite photos.</p>
<form role="search"><input class="field grow big" type="search" name="q" placeholder="Project, developer or number" aria-label="Find your project" autocomplete="off" spellcheck="false"><button class="btn">Find your project</button></form>
<p class="try">Try ${['Binghatti', 'Azizi Orchid', 'Business Bay'].map((x) => `<a href="${searchLink({ q: x })}">${x}</a>`).join(', ')}</p></div></div></div>
<div class="wrap">${
    overdue.length && window.DUBAI
      ? `<section class="block card pad finding"><p class="big">${num(overdue.length)}<span> of ${num(active.length)}</span></p><div><h2>Active projects past their registry end date</h2><p>Of the ${num(active.length)} projects the Dubai Land Department (DLD, the land registry) lists as active, ${num(overdue.length)} were already past their own registry end date in the record of ${dates.map(day).join(' or ')}.</p><p class="muted">This alone does not prove a delay. An end date can change, and the registry can be updated late.</p><p><a class="btn" href="${searchLink({ status: 'LATE', sort: 'due' })}">See the ${num(overdue.length)} projects</a></p></div></section>`
      : ''
  }
<section class="block"><h2>See it in 3 projects</h2><p class="muted lead">What the registry says, what the pictures show, and what neither can tell you.</p><ol class="stories">${D.pictures.stories.map(story).join('')}</ol></section>
<section class="block"><div class="sechead"><div><h2>Areas with satellite history</h2><p class="muted">Every project the registry lists there, with pictures and charts where the location is confirmed.</p></div><a class="btn alt" href="#/map">Open the map</a></div><div class="grid">${WITH_HISTORY.map(placeCard).join('')}</div><p class="muted credits">${pictureCredit()}</p></section>
<section class="block grid g3">${[
    [
      num(REG.length),
      'projects in the registry',
      `Records of ${uniq(REG.map((p) => p.snap || D.snapshot))
        .map(day)
        .join(' and ')}. ${num(SEENP.filter((p) => p.number).length)} have satellite history so far.`,
    ],
    [
      num(scenes.optical + scenes.radar),
      'different satellite scenes',
      `${num(scenes.optical)} optical from ${mon(scenes.opticalFrom)} and ${num(scenes.radar)} radar from ${mon(scenes.radarFrom)}, up to ${mon(scenes.to)}. One scene can cover several areas.`,
    ],
    hasFeature('forecast')
      ? ['1', 'provisional forecast', 'Read how it was tested on the sources page before you rely on it.']
      : ['0', 'forecasts', 'No completion date is predicted here. You see dated records and pictures, and decide.'],
  ]
    .map((x) => `<div class="card pad stat"><b>${x[0]}</b><h3>${x[1]}</h3><p class="muted">${x[2]}</p></div>`)
    .join('')}</section></div>`;
  /* Two screens early, so a picture is there before a reader scrolls to it */
  app.querySelectorAll('.pic > img').forEach((img) => whenNear(img, () => (img.loading = 'eager'), '200%'));
  app.querySelector('form').onsubmit = (e) => {
    e.preventDefault();
    const q = e.target.q.value.trim();
    location.hash = '#/projects' + (q ? '?' + new URLSearchParams({ q }) : '');
  };
}
/* One step of the walk-through. The wording and the picture dates are in build_site.py, and the registry facts come from the record. */
function story(s, i, all) {
  const p = byId.get(s.id),
    record = [
      st(p)[0],
      pct(p) && `${pct(p)} reported`,
      p.completed ? `completion recorded on ${day(p.completed)}` : p.due && `registry end date ${day(p.due)}`,
    ]
      .filter(Boolean)
      .join(', ');
  return `<li class="card story"><div class="pair">${s.pictures
    .map((x) => `<div class="pic">${picture(x, `${p.name}, ${day(x.date)}`)}<span class="stamp">${day(x.date)}</span></div>`)
    .join(
      '',
    )}</div><div class="pad"><p class="meta">${i + 1} of ${all.length}</p><h3>${esc(uniq([p.name, p.area]).length > 1 ? `${p.name}, ${p.area}` : p.name)}</h3><dl><dt>Registry, ${day(p.snap || D.snapshot)}</dt><dd>${esc(record)}.</dd><dt>Pictures</dt><dd>${esc(s.shows)}</dd></dl><p class="read">${esc(s.lesson)}</p><a class="btn alt" href="#/project/${esc(p.id)}">Open the full record</a></div></li>`;
}
function projects(place, kind) {
  if (place) {
    const x = PLACES.find((p) => p.slug === place);
    return x ? communityPage(x, kind) : missing('This area is not on the site.');
  }
  const rest = PLACES.filter((x) => !seen(x));
  app.innerHTML = `<div class="wrap"><section class="block"><h1>Projects</h1><p class="muted lead">Search ${num(REG.length)} projects from the Dubai Land Department (DLD), the land registry.</p><div id="L"></div></section>
<div id="places"><section class="block"><h2>Areas with satellite history</h2><p class="muted lead">Pictures, charts and every registry project in the area.</p><div class="grid">${WITH_HISTORY.map(placeCard).join('')}</div><p class="muted credits">${pictureCredit()}</p></section>
<section class="block card pad"><h2>${num(rest.length)} more areas</h2><p class="muted lead">Registry records only. Satellite history is added one area at a time.</p><div class="scroll" style="max-height:430px" tabindex="0" role="region" aria-label="More areas"><table><thead><tr><th scope="col">Area</th><th scope="col" class="n">Projects</th><th scope="col" class="n">Finished</th><th scope="col" class="n">Active</th><th scope="col" class="n">Past end date</th></tr></thead><tbody>${rest
    .map(
      (x) =>
        `<tr><th scope="row"><a href="#/projects/${esc(x.slug)}">${esc(x.name)}</a></th>${[x.list, x.list.filter((p) => p.status === 'FINISHED'), x.list.filter((p) => p.status === 'ACTIVE'), x.list.filter(late)].map((a) => `<td class="n">${a.length}</td>`).join('')}</tr>`,
    )
    .join('')}</tbody></table></div></section></div></div>`;
  const places = document.getElementById('places'),
    host = document.getElementById('L');
  listing(host, P, {
    area: true,
    changed: (active) => {
      places.hidden = active;
      host.classList.toggle('idle', !active);
    },
  });
}
function communityPage(x, kind) {
  const list = x.list,
    A = x.com.aligned,
    G = x.com.box && D.frames[x.com.box],
    placed = seen(x),
    fin = list.filter((p) => p.status === 'FINISHED'),
    act = list.filter((p) => p.status === 'ACTIVE'),
    dev = new Map();
  for (const p of list) if (p.developer) dev.set(p.developer, [...(dev.get(p.developer) || []), p]);
  const names = [...dev].sort((a, b) => b[1].length - a[1].length || AZ.compare(a[0], b[0])),
    unnamed = list.length - names.reduce((n, d) => n + d[1].length, 0);
  app.innerHTML = `${tabs([['ov', 'Overview'], ['pr', 'Projects'], ...(G ? [['tl', 'Timeline']] : []), ...(A ? [['ra', 'Radar']] : []), ['de', 'Developers and dates']])}<div class="wrap"><section class="block" id="ov">${crumbs([x.name])}<div class="sechead"><div><h1>${esc(x.name)}</h1><p class="muted lead">${esc(x.com.intro)}${many(list.length, 'project')}${list.every((p) => p.number) ? ' from the Dubai Land Department (DLD), the land registry' : ''}. ${placed ? `${placed === list.length ? 'All' : placed} ${placed === 1 && list.length > 1 ? 'has' : 'have'} satellite history.${placed < list.length && !x.com.plain ? ` ${list.length - placed === 1 ? 'The other one is' : 'The others are'} waiting for a position check.` : ''}` : 'Satellite history has not been added here yet.'}</p></div>${x.com.plain ? '' : `<a class="btn" href="#/map/${esc(x.slug)}">Open the map</a>`}</div>
<div class="grid stats">${[
    [list.length, 'projects'],
    [fin.length, 'finished'],
    [act.length, 'active in the registry'],
    [list.filter(late).length, 'active past the registry end date'],
  ]
    .map((s) => `<div class="card pad stat"><b>${s[0]}</b><p class="muted">${s[1]}</p></div>`)
    .join('')}</div></section>
<section class="block" id="pr"><h2 style="margin-bottom:18px">Projects</h2><div id="L"></div></section>
${G ? `<section class="block card pad" id="tl"><h2>Month by month from orbit</h2><p class="muted lead">Press play to watch ${x.com.plain ? 'the study site' : 'the area'} change.</p><div id="G"${x.com.plain ? ' style="max-width:820px;margin:auto"' : ''}></div></section>` : ''}
${A ? `<section class="block card pad" id="ra"><h2>What radar saw as buildings rose</h2><p class="muted lead">Radar satellites send a pulse and measure the echo. New structures usually make it stronger. This chart lines up ${A.n} finished apartment projects on their registry start date. Zero is each site's own average in the 12 months before.</p><div id="A"></div><p class="read">${esc(A.text)}</p></section>` : ''}
<section class="block g2 grid" id="de"><div class="card pad"><h2>Developers</h2><p class="muted lead">Names as published on project pages.${unnamed ? ` ${many(unnamed, 'project has', 'projects have')} no published name.` : ''}</p>${names.length ? `<div class="scroll" style="max-height:420px" tabindex="0" role="region" aria-label="Developers"><table><thead><tr><th scope="col">Developer</th><th scope="col" class="n">Projects</th><th scope="col" class="n">Finished</th></tr></thead><tbody>${names.map(([k, a]) => `<tr><th scope="row"><a href="#/projects/${esc(x.slug)}?${esc(new URLSearchParams({ dev: k }))}">${esc(k)}</a></th><td class="n">${a.length}</td><td class="n">${a.filter((p) => p.status === 'FINISHED').length}</td></tr>`).join('')}</tbody></table></div>` : ''}</div>
<div class="card pad"><h2>Completions by year</h2><p class="muted lead">Finished projects by registry completion date. The others by registry end date, which is not a forecast.</p><div id="Y"></div></div></section></div>`;
  const g = document.getElementById('G'),
    a = document.getElementById('A'),
    y = document.getElementById('Y');
  if (G) whenNear(g, () => growth(g, x.com.box, x.name));
  listing(document.getElementById('L'), list, { kind: KINDS.includes(kind) ? kind : '', label: 'Search projects in ' + x.name });
  let width = 0;
  const charts = () => {
    if (!y.isConnected || width === y.clientWidth) return;
    width = y.clientWidth;
    if (A) aligned(a, A);
    years(y, list);
  };
  charts();
  onresize = charts;
  bindTabs();
  if (kind) jump('pr');
}
/* Both charts are drawn at the width of their box, so the labels stay readable on a phone. */
function aligned(h, a) {
  const W = Math.max(260, h.clientWidth),
    H = 280,
    L = 40,
    R = 14,
    T = 16,
    B = 34,
    ks = a.month,
    lo = Math.min(...a.q1) - 0.5,
    hi = Math.max(...a.q3) + 0.5,
    X = (k) => L + ((k - ks[0]) / (ks.at(-1) - ks[0])) * (W - L - R),
    Y = (v) => T + ((hi - v) / (hi - lo)) * (H - T - B);
  let s = '';
  for (let v = Math.ceil(lo / 4) * 4; v <= hi; v += 4)
    s += `<line x1="${L}" x2="${W - R}" y1="${Y(v)}" y2="${Y(v)}" stroke="${v ? '#e9e1d1' : '#8b978f'}"/><text x="${L - 8}" y="${Y(v) + 4}" text-anchor="end">${v > 0 ? '+' : ''}${v}</text>`;
  ks.forEach((k) => {
    if (k >= 0 && k % 12 === 0) s += `<text x="${X(k)}" y="${H - 10}" text-anchor="middle">${k ? `${k / 12} yr` : 'start'}</text>`;
  });
  const line = (v) => v.map((y, i) => (i ? 'L' : 'M') + X(ks[i]).toFixed(1) + ' ' + Y(y).toFixed(1)).join('');
  const back = a.q1.map((y, i) => `L${X(ks[i]).toFixed(1)} ${Y(y).toFixed(1)}`).reverse();
  s += `<path d="${line(a.q3)}${back.join('')}Z" fill="#17695a" opacity=".16"/><path d="${line(a.med)}" fill="none" stroke="#17695a" stroke-width="3"/><line x1="${X(0)}" x2="${X(0)}" y1="${T}" y2="${H - B}" stroke="#7a2e00" stroke-dasharray="5 4"/>`;
  h.innerHTML = `<div class="legend"><span><i style="background:#17695a"></i>Middle project (median), change in decibels (dB)</span><span><i style="background:#17695a44;height:10px"></i>Middle half of the projects</span></div><svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Radar echo change after the registry start date. ${esc(a.text)}">${s}</svg>`;
}
function years(h, list) {
  const c = {};
  list.forEach((p) => {
    const d = p.completed || (p.status === 'FINISHED' ? '' : p.due);
    if (d) (c[d.slice(0, 4)] ??= [0, 0])[p.status === 'FINISHED' ? 0 : 1]++;
  });
  const ys = Object.keys(c).sort();
  if (!ys.length) {
    h.innerHTML = '<p class="empty">No dates recorded.</p>';
    return;
  }
  const W = Math.max(260, h.clientWidth),
    top = Math.max(...ys.map((y) => c[y][0] + c[y][1])),
    w = Math.min(64, W / ys.length),
    u = 180 / top,
    gap = w > 16 ? 3 : 1,
    each = Math.ceil(26 / w);
  h.innerHTML = `<div class="legend"><span><i style="background:#17695a;height:10px"></i>Completed</span><span><i style="background:#e0b070;height:10px"></i>Registry end date</span></div><svg class="chart" viewBox="0 0 ${W} 240" role="img" aria-label="${esc(ys.map((y) => `${y}: ${c[y][0]} completed, ${c[y][1]} with an end date`).join('. '))}">${ys
    .map((y, i) => {
      const [a, b] = c[y],
        x = i * w + gap,
        t = `x="${i * w + w / 2}" text-anchor="middle"`;
      return `<rect x="${x}" width="${w - 2 * gap}" y="${208 - a * u}" height="${a * u}" fill="#17695a"/><rect x="${x}" width="${w - 2 * gap}" y="${208 - (a + b) * u}" height="${b * u}" fill="#e0b070"/>${w > 16 ? `<text ${t} y="${202 - (a + b) * u}">${a + b}</text>` : ''}${i % each ? '' : `<text ${t} y="226">’${y.slice(2)}</text>`}`;
    })
    .join('')}</svg>`;
}
