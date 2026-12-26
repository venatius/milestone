// "Worth checking" on a project page: one main change, shown as before and latest, then any other changes in a short list.
milestone.show('alerts', (box, records, project, tools) => {
  const LARGE_MOVE = 365, MAIN_MOVE = 30; // days. LARGE_MOVE is the same limit as in make.py
  const write = (d, options) => new Date(d + 'T00:00:00Z').toLocaleDateString('en-GB', {...options, timeZone: 'UTC'});
  const full = d => write(d, {day: 'numeric', month: 'long', year: 'numeric'});
  const month = (d, year) => write(d, {month: 'long', ...(year && {year: 'numeric'})});
  const isDate = r => r.change === 'end date', isBlank = r => isDate(r) && r.days_moved == null;
  const value = (r, v) => v == null ? 'Blank' : isDate(r) ? full(v) : v;
  const count = (n, word) => `${tools.num(n)} ${word}${n === 1 ? '' : 's'}`;
  const way = r => r.days_moved > 0 ? 'later' : 'earlier';
  const exact = r => `${count(Math.abs(r.days_moved), 'day')} ${way(r)}`;
  const length = days => {
    const months = Math.round(days / 30.44), years = Math.floor(months / 12), rest = months % 12;
    if (days < 60) return count(days, 'day');
    return [years && count(years, 'year'), rest && count(rest, 'month')].filter(Boolean).join(' ');
  };
  const headline = r => !isDate(r) ? 'Status changed' : isBlank(r) ? `Planned end date ${r.new ? 'added' : 'removed'}`
    : `Planned end date moved ${length(Math.abs(r.days_moved))} ${way(r)}`;
  // The two DLD records a change was seen between, by month. Two records from one month need full dates.
  const period = (r, join) => {
    const a = r.previous_date, b = r.date;
    if (a.slice(0, 7) === b.slice(0, 7)) return `${full(a)} ${join} ${full(b)}`;
    return `${month(a, a.slice(0, 4) !== b.slice(0, 4))} ${join} ${month(b, true)}`;
  };
  const reasons = r => {
    if (!isDate(r)) return ['This status change is uncommon.'];
    const why = [];
    if (isBlank(r)) why.push(r.new ? 'The earlier end date was blank.' : 'The latest end date is blank.');
    else if (Math.abs(r.days_moved) >= LARGE_MOVE) why.push('The date moved by a year or more.');
    if (r.new && project.start && r.new <= project.start) why.push('The end date is not after the start date.');
    return why;
  };

  const passed = records.find(r => r.change === 'end date passed'); // make.py decides this. new is the end date, date is the DLD record date
  const newest = records.filter(r => r !== passed).sort((a, b) => b.date.localeCompare(a.date));
  const moved = newest.find(r => isDate(r) && !isBlank(r) && Math.abs(r.days_moved) >= MAIN_MOVE);
  // What comes first: a moved end date, a passed end date (no main change), a blank end date, a status change, then anything smaller.
  const main = moved || (passed ? null : newest.find(isBlank) || newest.find(r => !isDate(r)) || newest[0]);
  const others = newest.filter(r => r !== main);
  const newer = main && newest.some(r => r.change === main.change && r.date > main.date); // then the main change is not the latest value
  const still = passed && `DLD still listed the project as under construction on ${full(passed.date)}.`;
  const itsDate = passed && (main && main.new === passed.new ? 'This planned end date' : `The planned end date, ${full(passed.new)},`); // name the date when it is not the main change
  const progress = project.percent == null ? '' : ` DLD last reported ${tools.num(Math.round(project.percent * 10) / 10)}% progress.`;
  const old = passed && `${+passed.new.slice(0, 4) + 2}${passed.new.slice(4)}` < passed.date; // more than 2 years before the DLD record
  const advice = (old ? "This date is more than 2 years old, so DLD's record may not be up to date." : "DLD's date may be out of date.")
    + (others.some(r => r.needs_checking) ? '' : ' Ask the developer for the current one.'); // an unusual change already says who to ask

  // Safe text, with each date kept on one line.
  const safe = text => tools.esc(text).replace(/\d{1,2} [A-Z][a-z]+ \d{4}/g, '<span class="wc-date">$&</span>');
  const arrow = '<svg class="wc-arrow" viewBox="0 0 24 12" aria-hidden="true"><path d="M1 6h21M17 1l5 5-5 5"/></svg><span class="wc-read"> to </span>';
  const side = (label, text) => `<div class="wc-side"><span>${label}</span> <b>${safe(text)}</b></div>`;
  const unusual = r => r.needs_checking ? `<p class="note wc-note"><b>Unusual change.</b> ${tools.esc(reasons(r).join(' '))} Ask DLD or the developer to confirm.</p>` : '';
  const item = r => `<li><span>${isDate(r) ? tools.esc(headline(r)) : 'Status'}: ${safe(value(r, r.old))} <span aria-hidden="true">→</span><span class="wc-read"> to </span> ${safe(value(r, r.new))}</span>
    <small>${safe(period(r, 'to'))}</small>${unusual(r)}</li>`;

  const top = main ? `<h3>${tools.esc(headline(main))}</h3>
    <div class="wc-pair">${side('Before', value(main, main.old))}${arrow}${side(newer ? 'After' : 'Latest', value(main, main.new))}</div>
    <p><small>${main.days_moved != null && Math.abs(main.days_moved) >= 60 ? tools.esc(exact(main)) + '. ' : ''}Seen between DLD's ${safe(period(main, 'and'))} records.</small></p>
    ${passed ? `<p class="wc-passed">${safe(`${itsDate} has passed. ${still}`)}</p>` : ''}${unusual(main)}`
    : `<h3>Planned end date has passed</h3><div class="wc-pair">${side('Planned end date', full(passed.new))}</div><p>${safe(still + progress)}</p><p class="wc-passed">${safe(advice)}</p>`;

  // Sizes in rem follow the visitor's own text size.
  box.innerHTML = `<style>
    .wc{container-type:inline-size;font-size:.9375rem;line-height:1.5;overflow-wrap:break-word}
    .wc h3{font-size:1.375rem;line-height:1.25}
    .wc-pair{display:flex;align-items:center;gap:16px;margin:16px 0 12px}
    .wc-side{flex:0 1 15.625rem;white-space:nowrap;border:1px solid #1c2b2733;border-radius:12px;padding:12px 16px}
    .wc-side>span{display:block;font-size:.8125rem;color:var(--soft)}
    .wc-side b{display:block;font-size:1.125rem;line-height:1.35}
    .wc-date{white-space:nowrap;font-size:min(1em,10cqi)} /* shrinks only when a whole date is wider than the box */
    .wc-side .wc-date{font-size:min(1em,(100cqi - 34px)/9.9)}
    .wc-arrow{flex:none;width:1.75rem;height:.875rem;fill:none;stroke:var(--ink);stroke-width:1.75;stroke-linecap:round;stroke-linejoin:round}
    .wc-read{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
    .wc small{font-size:.8125rem;color:var(--soft)}
    .wc-passed{margin-top:12px}
    .wc-note{margin-top:14px;color:var(--ink)}
    .wc-more{margin-top:22px;padding-top:16px;border-top:1px solid #1c2b2726}
    .wc-more h4{margin:0;font-size:.9375rem}
    .wc-more ul{list-style:none;padding:0}
    .wc-more li{display:flex;flex-wrap:wrap;justify-content:space-between;gap:2px 20px;margin-top:10px}
    .wc-more li>*{min-width:0}
    .wc-more .wc-note{flex-basis:100%;margin-top:6px}
    .wc-stack{flex-direction:column;align-items:stretch;gap:5px}
    .wc-stack .wc-side{flex:none;white-space:normal}
    .wc-stack .wc-arrow{transform:rotate(90deg);margin:.4375rem 0 .4375rem 16px}
  </style><div class="wc">${top}
  ${others.length ? `<div class="wc-more"><h4>Other changes</h4><ul>${others.map(item).join('')}</ul></div>` : ''}</div>`;

  // Before and latest go under each other only when they do not fit side by side in this box, whatever the screen or text size.
  const pair = box.querySelector('.wc-pair');
  const fit = () => {
    pair.classList.remove('wc-stack');
    pair.classList.toggle('wc-stack', pair.scrollWidth > pair.clientWidth);
  };
  fit();
  new ResizeObserver(() => requestAnimationFrame(fit)).observe(box);
  document.fonts.ready.then(fit); // the site's font can be wider than the one shown while it loads
});
