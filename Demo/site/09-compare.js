/* ---- compare two projects ---- */
const PAIR = ['af-2395', 'af-3400']; /* an example, for a visitor who opens Compare without a project */
function compare(a, b) {
  const example = !a,
    ids = example ? PAIR : [a, b],
    two = ids.map((id) => (id ? findProject(id) : null)),
    shown = two.filter(Boolean),
    address = (side, id) =>
      '#/compare/' + [side ? ids[0] || '-' : id, side ? id : ids[1]].filter(Boolean).map(encodeURIComponent).join('/');
  app.innerHTML = `<div class="wrap project"><section class="block"><h1>Compare projects</h1><p class="muted">${example ? 'This is an example. Search below to choose your own two projects.' : 'The same facts and the same months, side by side.'}</p><div class="grid g2 sides">${two
    .map(
      (p, side) =>
        `<div class="card pad"><h2>${p ? `<a href="#/project/${p.id}">${esc(p.name)}</a>` : side ? 'Second project' : 'First project'}</h2><p class="muted">${
          p
            ? `${esc(p.kind)} in ${esc(p.area)}`
            : ids[side] && ids[side] !== '-'
              ? `No project has the address "${esc(ids[side])}".`
              : 'Choose one to compare.'
        }</p><label>${p ? 'Change to' : 'Find a project'}<input class="field" type="search" data-side="${side}" placeholder="Name, developer or number" autocomplete="off"></label><p class="sr" role="status"></p><ul class="picks"></ul></div>`,
    )
    .join('')}</div></section>${
    shown.length
      ? `<section class="block card pad"><h2>What DLD says</h2><div class="scroll"><table class="versus"><thead><tr><td></td>${shown.map((p) => `<th scope="col">${esc(p.name)}</th>`).join('')}</tr></thead><tbody>${compareRows(shown)}</tbody></table></div></section><section class="block card pad"><h2>Has the ground changed? Radar</h2><p class="muted">Buildings usually echo more than bare sand. Both charts use the same scale and the same months.</p><div class="grid g2 sides">${shown
          .map(
            (p) =>
              `<div><h3>${esc(p.name)}</h3>${sig(p.id) ? `<div data-chart="${p.id}"></div>` : `<p class="empty">Not measured. ${p.plain ? 'This community has not been added yet.' : 'The position is not confirmed yet.'}</p>`}</div>`,
          )
          .join('')}</div></section>`
      : ''
  }</div>`;
  app.querySelectorAll('.sides input').forEach((box) => {
    const side = +box.dataset.side,
      list = box.closest('.card').querySelector('.picks'),
      status = box.closest('.card').querySelector('[role="status"]');
    box.oninput = () => {
      const q = box.value.trim(),
        found = q ? search(P, { q }).list : [],
        all = found.filter((p) => !shown.includes(p));
      status.textContent = q ? many(all.length, all.length < found.length ? 'other project' : 'project') + ' found' : '';
      list.innerHTML = q
        ? all
            .slice(0, 6)
            .map(
              (p) =>
                `<li><a href="${address(side, p.id)}"><b>${esc(p.name)}</b> <span class="muted">${esc(p.area)}${p.number ? ' · ' + p.number : ''}</span></a></li>`,
            )
            .join('') || `<li class="muted">${found.length ? 'Already in this comparison.' : 'No project matches.'}</li>`
        : '';
    };
  });
  const echo = (p) => col(p.id, 'radar', 0),
    all = shown.flatMap((p) => echo(p).slice(12)).filter((x) => x != null);
  app.querySelectorAll('[data-chart]').forEach((host) => {
    const p = byId.get(host.dataset.chart);
    chart(host, [{ n: 'Radar echo', v: echo(p), c: '#17695a' }], {
      d: 1,
      u: ' dB',
      axis: 'Echo strength (dB)',
      events: events(p),
      first: 12,
      range: [Math.min(...all), Math.max(...all)],
      label: `Monthly radar echo for ${p.name}`,
    });
  });
}
function compareRows(shown) {
  return [
    ['Status', stat],
    ['Reported progress', (p) => pct(p) || 'Not given'],
    ['Start date', (p) => day(p.start)],
    ['Registry end date', (p) => day(p.due) + (late(p) ? `<small>Passed before the record of ${day(recordDate(p))}</small>` : '')],
    ['Completion date', (p) => (p.completed ? day(p.completed) : 'None in the record')],
    ['Homes', (p) => (p.units || p.villas ? num(p.units || p.villas) : 'Not given')],
    [
      'Developer',
      (p) =>
        p.developer
          ? esc(p.developer)
          : p.developerRecord
            ? native(p.developerRecord) + '<small>Registered developer</small>'
            : 'Not published',
    ],
    ['Date of the DLD record', (p) => (p.number ? day(recordDate(p)) : 'No DLD record matched')],
    ['Latest photo', (p) => (p.frames ? day(p.frames.dates.at(-1).date) : 'No photos yet')],
  ]
    .map(([name, cell]) => `<tr><th scope="row">${name}</th>${shown.map((p) => `<td>${cell(p)}</td>`).join('')}</tr>`)
    .join('');
}
