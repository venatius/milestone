// "Worth checking" on a project page, in one card: the main alert, its key facts, a short explanation, other changes, then a small note.
milestone.show('alerts', (box, records, project, tools) => {
  const LARGE_MOVE = 365, MAIN_MOVE = 30; // days. LARGE_MOVE is the same limit as in make.py
  const write = (d, options) => new Date(d + 'T00:00:00Z').toLocaleDateString('en-GB', {...options, timeZone: 'UTC'});
  const full = d => write(d, {day: 'numeric', month: 'long', year: 'numeric'});
  const short = d => `${+d.slice(8)} ${write(d, {month: 'short'}).slice(0, 3)} ${d.slice(0, 4)}`; // some browsers write Sept
  const month = (d, year) => write(d, {month: 'long', ...(year && {year: 'numeric'})});
  const isDate = r => r.change === 'end date', isBlank = r => isDate(r) && r.days_moved == null;
  // DLD calls a project active before any work is reported, so 0% is not described as under construction.
  const quiet = project.status === 'ACTIVE' && project.percent === 0;
  const word = v => quiet && v === 'Under construction' ? 'Active' : v;
  const value = (r, v) => v == null ? 'Blank' : isDate(r) ? short(v) : word(v);
  const count = (n, word) => `${tools.num(n)} ${word}${n === 1 ? '' : 's'}`;
  const way = r => r.days_moved > 0 ? 'later' : 'earlier';
  const length = days => {
    const months = Math.round(days / 30.44), years = Math.floor(months / 12), rest = months % 12;
    if (days < 60) return count(days, 'day');
    return [years && count(years, 'year'), rest && count(rest, 'month')].filter(Boolean).join(' ');
  };
  const headline = r => !isDate(r) ? 'Status changed' : isBlank(r) ? `Planned end date ${r.new ? 'added' : 'removed'}`
    : `Planned end date moved ${length(Math.abs(r.days_moved))} ${way(r)}`;
  // The two DLD records a change was seen between, by month. Two records from one month need full dates.
  const period = r => {
    const a = r.previous_date, b = r.date;
    if (a.slice(0, 7) === b.slice(0, 7)) return `${short(a)} to ${short(b)}`;
    return `${month(a, a.slice(0, 4) !== b.slice(0, 4))} to ${month(b, true)}`;
  };
  const reasons = r => {
    if (!isDate(r)) return ['This status change is uncommon.'];
    const why = [];
    if (isBlank(r)) why.push(r.new ? 'The earlier end date was blank.' : 'The latest end date is blank.');
    else if (Math.abs(r.days_moved) >= LARGE_MOVE) why.push('We flag any move of a year or more.');
    if (r.new && project.start && r.new <= project.start) why.push('The end date is not after the start date.');
    return why;
  };

  const passed = records.find(r => r.change === 'end date passed'); // make.py decides this. new is the end date, date is the DLD record date
  const newest = records.filter(r => r !== passed).sort((a, b) => b.date.localeCompare(a.date));
  const moved = newest.find(r => isDate(r) && !isBlank(r) && Math.abs(r.days_moved) >= MAIN_MOVE);
  // A finished project never leads with an end date change. For the others, what comes first: a moved end date, a passed end date (no main change), a blank end date, a status change, then anything smaller.
  const finished = project.status === 'FINISHED', status = newest.find(r => !isDate(r));
  const seen = finished && status && status.new === 'Finished' ? status : null; // the change to Finished, when we saw it
  const already = finished && !seen; // DLD lists it as finished, but we did not see when that changed
  const main = finished ? seen : moved || (passed ? null : newest.find(isBlank) || status || newest[0]);
  const others = newest.filter(r => r !== main);
  // DLD's web file never says Not started, so the project's status can be newer than the last change we list.
  const now = {NOT_STARTED: 'Not started', ACTIVE: 'Under construction', PENDING: 'Pending', FINISHED: 'Finished'}[project.status];
  const newer = main && (newest.some(r => r.change === main.change && r.date > main.date) || (main === status && now && now !== main.new)); // then the main change is not the latest value
  const title = already ? 'Finished' : !main ? 'Planned end date has passed' : isDate(main) || newer || !main.new ? headline(main) : quiet && main.new === 'Under construction' ? 'Now active, no progress reported' : `Now ${main.new.toLowerCase()}`;

  // The explanation has no DLD record dates. They are in the note at the bottom.
  const itsDate = passed && (main && main.new === passed.new ? 'This planned end date' : `The planned end date, ${short(passed.new)},`); // name the date when it is not the main change
  const old = passed && `${+passed.new.slice(0, 4) + 2}${passed.new.slice(4)}` < passed.date; // more than 2 years before the DLD record
  const still = `DLD still listed the project as ${quiet ? 'active, with no progress reported' : 'under construction'}.`;
  const why = already ? '' : !main ? still + (old ? ' This date is more than 2 years old.' : '') : passed ? `${itsDate} has passed. ${still}` : isDate(main) && !main.needs_checking ? "DLD's records do not give a reason." : '';
  // The advice is said once, for the whole card.
  const ask = records.some(r => r.needs_checking) ? 'Ask DLD or the developer to confirm.' : main || already ? '' : 'Ask the developer for the current date.';
  const note = (main ? `${isDate(main) ? 'End date' : 'Status'} change seen between the DLD records of ${full(main.previous_date)} and ${full(main.date)}.${passed && passed.date !== main.date ? ` Latest DLD record: ${full(passed.date)}.` : ''}`
    : `DLD record of ${full(already ? project.snap || newest[0].date : passed.date)}.`) + ' DLD dates may be out of date.';

  // Safe text, with each date kept on one line.
  const safe = text => tools.esc(text).replace(/\d{1,2} [A-Z][a-z]+ \d{4}/g, '<span class="wc-date">$&</span>');
  const widest = text => Math.max(...text.replace(/(\d) ([A-Z][a-z]+) (\d)/, '$1-$2-$3').split(/\s+/).map(w => w.length)); // so that a long word or a date shrinks to fit a narrow box
  // The headline's longest word also counts, so that a value is never larger than the headline.
  const fact = (text, label) => `<div class="wc-fact"><b style="--w:${Math.max(widest(text), widest(title))}">${safe(text)}</b><span>${label}</span></div>`;
  const arrow = '<svg class="wc-arrow" viewBox="0 0 24 12" aria-hidden="true"><path d="M1 6h21M17 1l5 5-5 5"/></svg><span class="wc-read"> to </span>';
  const unusual = r => r.needs_checking ? `<p class="wc-unusual"><b>Unusual change.</b> ${tools.esc(reasons(r).join(' '))}</p>` : '';
  const from = r => isBlank(r) && r.new ? '' : `${safe(value(r, r.old))} <span aria-hidden="true">→</span><span class="wc-read"> to </span> `; // "added" already says that the date was blank
  const item = r => `<li><b>${isDate(r) ? tools.esc(headline(r)) : 'Status'}: ${from(r)}${safe(value(r, r.new))}</b>
    <span>${safe(period(r))}</span>${unusual(r)}</li>`;

  const percent = project.percent == null ? null : `${tools.num(Math.round(project.percent * 10) / 10)}%`; // blank in the DLD record: no figure and no bar
  const facts = main ? `<div class="wc-facts wc-pair">${fact(value(main, main.old), 'Before')}${arrow}${fact(value(main, main.new), newer ? 'After' : 'Latest')}</div>`
    : already ? (project.completed ? `<div class="wc-facts">${fact(short(project.completed), 'Completion date in the DLD record')}</div>` : '')
    : `<div class="wc-facts">${fact(short(passed.new), 'Planned end date')}${percent ? fact(percent, 'Progress DLD last reported') : ''}</div>
    ${percent ? `<div class="wc-bar" role="img" aria-label="DLD last reported ${percent} progress"><i style="width:${Math.max(0, Math.min(100, project.percent))}%"></i></div>` : ''}`;

  // Sizes in rem follow the visitor's own text size. They match the developer record.
  box.innerHTML = `<style>
    .wc{container-type:inline-size;font-size:.9375rem;line-height:1.5;overflow-wrap:break-word}
    .wc h3{font-size:min(2rem,calc(100cqi / ${widest(title)} / .68));line-height:1.1;letter-spacing:-.02em}
    .wc-facts{display:flex;flex-wrap:wrap;gap:16px 40px;margin-top:24px}
    .wc-fact{max-width:100%}
    .wc-fact b{display:block;font-size:min(1.75rem,calc(100cqi / var(--w) / .68));line-height:1.1;font-weight:600;letter-spacing:-.02em}
    .wc-fact>span{display:block;margin-top:6px;color:var(--soft)}
    .wc-pair{flex-flow:column;gap:12px}
    .wc-arrow{flex:none;width:2rem;height:1rem;fill:none;stroke:var(--soft);stroke-width:1.75;stroke-linecap:round;stroke-linejoin:round;transform:rotate(90deg);margin:.5rem 0}
    .wc-read{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
    .wc-bar{height:.625rem;margin-top:24px;border-radius:4px;overflow:hidden;background:#1c2b271f}
    .wc-bar i{display:block;height:100%;background:#d97706}
    .wc-line{margin-top:20px}
    .wc-date{white-space:nowrap;font-size:min(1em,10cqi)} /* shrinks only when a whole date is wider than the box */
    .wc-unusual{margin-top:16px;padding-left:14px;border-left:4px solid #d97706}
    .wc-unusual b{display:block;font-size:min(1.0625rem,calc(100cqi / ${widest(title)} / .68))} /* never larger than the headline */
    .wc-ask{margin-top:16px;font-weight:600}
    .wc-more{margin-top:20px;padding-top:14px;border-top:1px solid #1c2b2726}
    .wc-more h4{margin:0;font-size:.9375rem;font-weight:600}
    .wc-more ul{list-style:none;padding:0;margin-top:8px}
    .wc-more li{padding:10px 0;border-bottom:1px solid #1c2b2714}
    .wc-more li>*{display:block;min-width:0}
    .wc-more li>b{font-weight:500}
    .wc-more li>span{color:var(--soft)}
    .wc-more .wc-unusual{margin:8px 0 2px}
    .wc-more .wc-unusual b{display:inline;font-size:1em}
    .wc-note{margin-top:20px;font-size:.8125rem;color:var(--soft)}
    @container (min-width:36em){
      .wc h3{font-size:min(2.875rem,calc(100cqi / ${widest(title)} / .68))}
      .wc-fact b{font-size:min(2.5rem,calc(100cqi / var(--w) / .68))}
      .wc-pair:not(.wc-stack){flex-flow:row;gap:28px;white-space:nowrap}
      .wc-pair:not(.wc-stack) .wc-arrow{transform:none;margin:.875rem 0 0}
      .wc-more li{display:flex;flex-wrap:wrap;justify-content:space-between;gap:0 24px}
      .wc-more li>span{text-align:right}
      .wc-more .wc-unusual{flex-basis:100%}
    }
  </style><div class="wc"><h3>${tools.esc(title)}</h3>
  ${facts}
  ${why ? `<p class="wc-line">${safe(why)}</p>` : ''}${main ? unusual(main) : ''}${ask ? `<p class="wc-ask">${ask}</p>` : ''}
  ${others.length ? `<div class="wc-more"><h4>Other changes</h4><ul>${others.map(item).join('')}</ul></div>` : ''}
  <p class="wc-note">${safe(note)}</p></div>`;

  // Before and latest are always under each other in a narrow box. In a wide one they are too, when they do not fit side by side.
  const pair = box.querySelector('.wc-pair');
  if (!pair) return;
  const fit = () => {
    pair.classList.remove('wc-stack');
    pair.classList.toggle('wc-stack', pair.scrollWidth > pair.clientWidth);
  };
  fit();
  new ResizeObserver(() => requestAnimationFrame(fit)).observe(box);
  document.fonts.ready.then(fit); // the site's font can be wider than the one shown while it loads
});
