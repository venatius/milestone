// "Developer record" on a project page: the developer, how many matched projects are at each stage, one bar, then the projects.
milestone.show('developers', (box, records, project, tools) => {
  const d = records[0], all = d.projects, here = all.find(p => p.number === project.number), n = tools.num;
  const write = (v, options) => new Date(v + 'T00:00:00Z').toLocaleDateString('en-GB', {...options, timeZone: 'UTC'});
  const full = v => write(v, {day: 'numeric', month: 'long', year: 'numeric'});
  const month = (v, year) => write(v, {month: 'long', ...(year && {year: 'numeric'})});
  const short = v => `${write(v, {month: 'short'}).slice(0, 3)}&nbsp;${v.slice(0, 4)}`; // some browsers write Sept. The month and year stay on one line
  // The first and last DLD records, by month as in the alerts. Two records from one month need full dates.
  const period = (a, b) => a.slice(0, 7) === b.slice(0, 7) ? `${full(a)} and ${full(b)}` : `${month(a, a.slice(0, 4) !== b.slice(0, 4))} and ${month(b, true)}`;
  const count = (v, word) => `${n(v)} ${word}${v === 1 ? '' : 's'}`;
  const length = days => { // the same rounding as the alerts
    const months = Math.round(days / 30.44), years = Math.floor(months / 12), rest = months % 12;
    if (days < 60) return count(days, 'day');
    return [years && count(years, 'year'), rest && count(rest, 'month')].filter(Boolean).join(' ');
  };
  const safe = text => tools.esc(text).replace(/\d{1,2} [A-Z][a-z]+ \d{4}/g, '<span class="dr-date">$&</span>'); // keeps each date on one line
  const source = `Developer name from <a href="${tools.esc(here.name_source)}" target="_blank" rel="noopener">this project's public page</a>.`;
  const longest = Math.max(...d.name.split(/\s+/).map(w => w.length)); // so that a long word shrinks to fit a narrow box

  // Sizes in rem follow the visitor's own text size.
  const style = `<style>
    .dr{container-type:inline-size;font-size:.9375rem;line-height:1.5;overflow-wrap:break-word}
    .dr h3{font-size:min(2.125rem,calc(100cqi / ${longest} / .68));line-height:1.1;letter-spacing:-.02em}
    .dr-sub{margin-top:8px}
    .dr-nums{display:flex;flex-wrap:wrap;gap:16px 40px;margin-top:24px}
    .dr-num{max-width:100%}
    .dr-num b{display:block;font-size:3.5rem;line-height:1;font-weight:600;letter-spacing:-.03em}
    .dr-num span{display:block;margin-top:6px}
    .dr-key{display:inline-block;width:.75em;height:.75em;margin-right:.5em;border-radius:3px;background:var(--c)}
    .dr-bar{display:flex;gap:2px;height:.625rem;margin-top:24px}
    .dr-bar i{flex:1 1 0;min-width:0;background:var(--c)}
    .dr-bar i:first-child{border-radius:4px 0 0 4px}
    .dr-bar i:last-child{border-radius:0 4px 4px 0}
    .dr-line{margin-top:12px}
    .dr-date{white-space:nowrap}
    .dr details{margin-top:20px;padding-top:14px;border-top:1px solid #1c2b2726}
    .dr summary{cursor:pointer;font-weight:600}
    .dr ul{list-style:none;padding:0;margin-top:8px}
    .dr li{padding:10px 0;border-bottom:1px solid #1c2b2714}
    .dr li>*{display:block;min-width:0}
    .dr li>span{color:var(--soft)}
    .dr-note{margin-top:20px;font-size:.8125rem;color:var(--soft)}
    @container (min-width:36em){
      .dr h3{font-size:min(3rem,calc(100cqi / ${longest} / .68))}
      .dr li{display:flex;justify-content:space-between;gap:24px}
      .dr li>span{text-align:right}
    }
  </style>`;
  const scope = "Only projects in the nine areas we mapped in full whose public page names this developer. This is not the developer's full record.";
  const title = `<h3>${tools.esc(d.name)}</h3>`;

  if (d.matched === 1) {
    box.innerHTML = `${style}<div class="dr">${title}<p class="dr-sub">This is the only project we could match to ${tools.esc(d.name)}. ${scope}</p><p class="dr-note">${source}</p></div>`;
    return;
  }

  // The bar has one piece for each project. Projects past their planned end date are part of "under construction".
  const COLOUR = {finished: '#17695a', building: '#d97706', passed: '#1c2b27', other: '#6b7280'}; // the site's own colours
  const group = p => p.status === 'Finished' ? 'finished' : p.end_date_passed ? 'passed' : p.status === 'Under construction' ? 'building' : 'other';
  const key = g => `<i class="dr-key" style="--c:${COLOUR[g]}" aria-hidden="true"></i>`;
  const number = (value, g, label) => `<div class="dr-num"><b>${n(value)}</b><span>${key(g)}${label}</span></div>`;
  const order = Object.keys(COLOUR), sorted = [...all].sort((a, b) => order.indexOf(group(a)) - order.indexOf(group(b)));
  const label = [`${n(d.finished)} finished`, `${n(d.under_construction - d.end_date_passed)} under construction`,
    d.end_date_passed && `${n(d.end_date_passed)} under construction and past the planned end date`, d.other_status && `${n(d.other_status)} other`].filter(Boolean).join(', ');

  const others = {};
  for (const p of all) if (group(p) === 'other') others[p.status || 'No status'] = (others[p.status || 'No status'] || 0) + 1;
  const rest = Object.entries(others).map(([s, v]) => `${n(v)} ${s.toLowerCase()}`).join(', ');
  const movers = all.filter(p => p.days_moved), way = p => p.days_moved > 0 ? 'later' : 'earlier';
  const between = d.history_from && `between DLD's ${period(d.history_from, d.history_to)} records.`;
  const building = all.filter(p => group(p) === 'building'), blank = building.filter(p => !p.end_date).length;
  const has = blank === building.length ? ['has no', 'has a'] : ['is not past its', 'is past its']; // a project with no end date cannot be past it
  const none = d.end_date_passed || !building.length ? '' : (building.length === 1 ? `The 1 project under construction ${has[0]}` : `None of the ${n(building.length)} under construction ${has[1]}`)
    + ` planned end date in the DLD records. ${blank && blank < building.length ? `${n(blank)} ${blank === 1 ? 'has' : 'have'} no end date. ` : ''}`;
  const dates = none + (!d.history_from ? `Date changes are not known yet, because we have only one DLD record of each project.`
    : !movers.length ? `No end dates moved ${between}`
    : movers.length === 1 ? `1 planned end date moved ${length(Math.abs(movers[0].days_moved))} ${way(movers[0])} (${movers[0].name}) ${between}`
    : `${n(movers.length)} planned end dates moved (${[d.moved_later && `${n(d.moved_later)} later`, d.moved_earlier && `${n(d.moved_earlier)} earlier`].filter(Boolean).join(', ')}) ${between}`);

  const when = p => !p.end_date ? 'no end date in the DLD record' : `${p.end_date_passed ? 'Was planned for' : 'Planned for'} ${short(p.end_date)}`;
  const item = p => `<li><b>${p === here ? `${tools.esc(p.name)} (this project)` : `<a href="#/project/${encodeURIComponent(p.page)}">${tools.esc(p.name)}</a>`}</b>
    <span>${tools.esc(p.status || 'No status')} · ${when(p)}</span></li>`;
  const first = p => ['building', 'passed'].includes(group(p)) ? 0 : group(p) === 'other' ? 1 : 2; // the list starts with what is still being built
  const list = [...all].sort((a, b) => first(a) - first(b) || (b.end_date || '').localeCompare(a.end_date || '') || a.number - b.number);

  const taken = [...new Set(all.map(p => p.record_date))].sort(), compared = all.filter(p => p.history_from);
  const note = [taken.length > 1 ? `DLD records dated ${full(taken[0])} to ${full(taken[taken.length - 1])}.` : `DLD records of ${full(taken[0])}.`,
    compared.length && compared.length < d.matched && `We could compare ${n(compared.length)} of the ${n(d.matched)} projects.`,
    new Set(compared.map(p => p.history_from + p.record_date)).size > 1 && 'Not every project is in every record.', 'DLD dates may be out of date.'].filter(Boolean).join(' ');

  box.innerHTML = `${style}<div class="dr">${title}
    <p class="dr-sub">${n(d.matched)} projects matched. ${scope}</p>
    <div class="dr-nums">${number(d.finished, 'finished', 'Finished')}${number(d.under_construction, 'building', 'Under construction')}${d.end_date_passed ? number(d.end_date_passed, 'passed', `Of those ${n(d.under_construction)}, past planned end date`) : ''}</div>
    <div class="dr-bar" role="img" aria-label="${n(d.matched)} projects: ${label}">${sorted.map(p => `<i style="--c:${COLOUR[group(p)]}"></i>`).join('')}</div>
    <p class="dr-line">${rest ? `${key('other')}${tools.esc(rest)}. ` : ''}${safe(dates)}</p>
    <details><summary>See the ${n(d.matched)} projects</summary><ul>${list.map(item).join('')}</ul></details>
    <p class="dr-note">${safe(note)} ${source}</p></div>`;
});
