/* ---- project page: words ---- */
/* Registry names come in Arabic or English, whatever the field says. */
const native = (t) => (/[\u0600-\u06ff]/.test(t) ? `<span lang="ar" dir="rtl">${esc(t)}</span>` : esc(t));
const daysBetween = (a, b) => Math.round((new Date(b) - new Date(a)) / 864e5);
/* A length of time in words: "12 days", "about 5 months", "about 2 years and 3 months". */
function lasting(days) {
  if (days < 60) return many(days, 'day');
  const months = Math.round(days / 30.44),
    rest = months % 12;
  return (
    'about ' + (months < 24 ? many(months, 'month') : many((months - rest) / 12, 'year') + (rest ? ' and ' + many(rest, 'month') : ''))
  );
}
/* The status inside a sentence: "Active, no progress reported" becomes "active". */
const inText = (p) => st(p)[0].split(',')[0].toLowerCase();
const recordDate = (p) => p.snap || D.snapshot;
const FIRST_EXPORT = Object.values(DB.changes)
  .flat()
  .reduce((d, c) => (c[0] < d ? c[0] : d), DB.snapshot || D.snapshot);

/* The planned end date beside the date of the record. Facts only: a date that passed is stated, never explained. */
function endDate(p) {
  const rec = recordDate(p);
  if (p.completed) {
    const gap = p.due ? daysBetween(p.due, p.completed) : 0;
    return [
      'Completed ' + day(p.completed),
      'This is the completion date in the DLD record.' +
        (gap ? ` The planned end date was ${day(p.due)}, ${lasting(Math.abs(gap))} ${gap > 0 ? 'earlier' : 'later'}.` : ''),
    ];
  }
  if (p.status === 'FINISHED')
    return ['No completion date', `DLD lists the project as finished${p.due ? `. Its planned end date is ${day(p.due)}` : ''}.`];
  if (!p.due) return ['No end date given', 'The DLD record has no end date for this project.'];
  const left = daysBetween(rec, p.due);
  if (late(p))
    return [
      `${day(p.due)} has passed`,
      `Planned end date was ${day(p.due)}. The project was still listed as ${inText(p)} on ${day(rec)}, ${lasting(-left)} later.`,
    ];
  if (left < 0)
    return [day(p.due), `This date was ${lasting(-left)} before the DLD record of ${day(rec)}, which lists the project as ${inText(p)}.`];
  return [day(p.due), left ? `That was ${lasting(left)} after the DLD record of ${day(rec)}.` : 'That is the same day as the DLD record.'];
}

/* ---- what changed between DLD exports ---- */
const FIELD = {
  'new project': 'First seen',
  status: 'Status',
  percent: 'Reported progress',
  due: 'Planned end date',
  start: 'Start date',
  completed: 'Completion date',
};
/* ACTIVE stays "Active" here, because it does not always mean that work has started. */
function changed(c) {
  const [, , field, a, b] = c,
    /* small moves need two decimals, or both sides would read the same */
    d = field === 'percent' && a && b && (+a).toFixed(1) === (+b).toFixed(1) ? 2 : 1,
    show = (x) =>
      x == null || x === ''
        ? 'Empty'
        : field === 'percent'
          ? (+x).toLocaleString('en-GB', { maximumFractionDigits: d }) + '%'
          : field === 'status' || field === 'new project'
            ? x === 'ACTIVE'
              ? 'Active'
              : label(x)[0]
            : day(x);
  let gap = '';
  if (a && b && field === 'percent') gap = `${signed(b - a, d)} points`;
  if (a && b && ['start', 'due', 'completed'].includes(field)) {
    const n = daysBetween(a, b);
    gap = `${many(Math.abs(n), 'day')} ${n > 0 ? 'later' : 'earlier'}`;
  }
  return { field, name: FIELD[field], before: field === 'new project' ? 'Not in the file' : show(a), after: show(b), gap };
}
/* The newest changes come first, in the order of FIELD. */
const changesOf = (p) => {
  const order = Object.keys(FIELD);
  return [...(DB.changes[p.number] || [])].sort((a, b) => b[1].localeCompare(a[1]) || order.indexOf(a[2]) - order.indexOf(b[2]));
};
function changeSummary(p, log, alerts) {
  if (!p.number) return ['No DLD record', 'No single DLD project is matched to this site.'];
  if (!log.length) {
    return FIRST_EXPORT < recordDate(p)
      ? ['No change', `Status, progress and dates were the same in the DLD files of ${day(FIRST_EXPORT)} and ${day(recordDate(p))}.`]
      : ['Nothing to compare', 'We have only one DLD file with this project.'];
  }
  const last = log.find((c) => c[2] === 'status'),
    since =
      p.status === 'ACTIVE' && last && last[4] === 'NOT_STARTED'
        ? " DLD's newest file lists it as active. That file has no “Not started” status, so we do not count this as a change."
        : '';
  const [from, to] = log[0],
    now = log.filter((c) => c[1] === to).map(changed),
    told = alerts.some((a) => a.change !== 'end date passed'),
    listed = now;
  if (now[0].field === 'new project')
    return ['New in the DLD file', `It is in the file of ${day(to)} and was not in the file of ${day(from)}.`];
  return [
    many(now.length, 'change'),
    `<ul>${listed.map((c) => `<li>${c.name}: ${c.before} → <b>${c.after}</b>${c.gap && c.field !== 'percent' ? ` (${c.gap})` : ''}</li>`).join('')}</ul>${told ? '<button class="link" data-go="al">More under Worth checking</button>. ' : ''}Between the DLD files of ${day(from)} and ${day(to)}.${since}`,
  ];
}

/* ---- what to ask next ---- */
const FAQ = 'https://dubailand.gov.ae/en/frequently-asked-questions/';
const LETTER = `Can you send a letter from the project's DLD-approved consultant with the current completion percentage? <a href="${FAQ}" target="_blank" rel="noopener">DLD says</a> buyers have the right to this when a payment is requested.`;
const ESCROW = 'Which escrow account do my payments go into? (Escrow is the project bank account that DLD requires for off-plan sales.)';
function questions(p, log) {
  const it = `project ${p.number}`,
    dev = (t) => ['Ask the developer', t],
    dld = (t) => ['Ask DLD', t];
  if (!p.number) return [dld('Which DLD project number covers this site?')];
  /* Two years after completion, the handover questions no longer fit. */
  if (p.status === 'FINISHED' && p.completed && Date.parse(recordDate(p)) - Date.parse(p.completed) > 2 * 365 * 864e5)
    return [
      ['Ask the seller', 'Can I see the title deed, and does it name you as the owner?'],
      ['Ask the seller', 'What are the yearly service charges, and are any unpaid?'],
      dld(`Is ${it} still listed as finished, and are there any restrictions on this home?`),
    ];
  if (p.status === 'FINISHED')
    return [
      dev("Can I see the building's completion certificate?"),
      dld(`Can the title deed for this home in ${it} be issued now?`),
      dev('Which defects do you still have to repair after handover, and until when?'),
    ];
  if (late(p))
    return [
      dev(`The planned end date was ${day(p.due)}. What is the completion date now, and can you confirm it in writing?`),
      dev(LETTER),
      dld(`Has a new end date been filed for ${it}?`),
    ];
  if (p.status === 'ACTIVE' && !(p.percent > 1))
    return [
      dev(
        `${p.percent == null ? 'DLD gives no progress figure' : `DLD reports ${pct(p)} progress`}. Has building work started, and on what date?`,
      ),
      dev(LETTER),
      dld(`When was ${it} last inspected, and what did the report say?`),
    ];
  if (p.status === 'ACTIVE') {
    const same = !log.some((c) => c[2] === 'percent' || c[2] === 'new project') && FIRST_EXPORT < recordDate(p);
    return [
      dev(LETTER),
      dev(
        same && pct(p)
          ? `DLD's figure was ${pct(p)} on both ${day(FIRST_EXPORT)} and ${day(recordDate(p))}. What work was done between those dates?`
          : `${p.due ? `Is ${day(p.due)}` : 'What is the completion date, and is it'} in my contract${p.due ? ' as the completion date' : ''}, and what does the contract say if it changes?`,
      ),
      dld(`What completion percentage did the latest approved technical audit give for ${it}?`),
    ];
  }
  if (p.status === 'NOT_STARTED')
    return [
      dev('Has the building permit been issued, and on what date will work start?'),
      dev(ESCROW),
      dld(`Is ${it} registered for off-plan sales (homes sold before they are built)?`),
    ];
  return [
    dld(`Why is ${it} listed as ${inText(p)}, and what has to happen before that changes?`),
    dev(`Can homes be sold, or payments taken, while the project is ${inText(p)}?`),
    dev(ESCROW),
  ];
}

/* ---- sections of the page ---- */
const fact = (k, v) => (v == null || v === '' ? '' : `<div><dt>${k}</dt><dd>${v}</dd></div>`);
const section = (id, part, title, body) =>
  `<section class="block card pad" id="${id}" data-part="${part}"><h2 tabindex="-1">${title}</h2>${body}</section>`;
function satellites(p) {
  if (p.frames)
    return [
      'Latest photo ' + day(p.frames.dates.at(-1).date),
      `${p.frames.dates.length} dated photos, plus radar and colour readings for most months up to ${mon(M.at(-1))}. <button class="link" data-go="ph">See the photos</button>`,
    ];
  return [
    'No photos yet',
    p.plain
      ? `We add satellite photos one community at a time. ${esc(p.area)} has not been added.`
      : `We have not confirmed where this project stands, so we show no photos or readings. ${esc(p.positionText.replace(/^Waiting for a position check\. /, ''))}`,
  ];
}
function glance(p, log, alerts = []) {
  const said = p.number
      ? [
          `${stat(p)}${pct(p) ? `<b class="big">${pct(p)}</b>` : ''}`,
          `${pct(p) ? 'Status and completed work, as reported to DLD' : 'DLD gives no progress figure'}. Record of ${day(recordDate(p))}.`,
        ]
      : [stat(p), 'No DLD record is matched to this site.'],
    tile = (title, [answer, text], cls = '') =>
      `<div class="fact-card${cls}"><h3>${title}</h3><p class="answer">${answer}</p><div class="muted">${text}</div></div>`;
  return `<div class="fact-cards">${tile('What DLD says', said)}${p.number ? tile(p.completed || p.status === 'FINISHED' ? 'Completion' : 'Planned end date', endDate(p), late(p) ? ' passed' : '') : ''}${tile('What changed at DLD', changeSummary(p, log, alerts))}${tile('What satellites can add', satellites(p))}</div>
<div class="asks"><div><h3>What to ask next</h3><ol>${questions(p, log)
    .map(([who, text]) => `<li><b>${who}:</b> ${text}</li>`)
    .join(
      '',
    )}</ol></div><div><h3>What this cannot tell you</h3><p>How good the work is, why a date passed, or when a home will be ready to move into.</p><p class="muted">This is not a forecast and not legal or financial advice. DLD is the Dubai Land Department, which runs the land registry.</p></div></div>`;
}
function intro(p, log, alerts) {
  const maker = p.developer
    ? `Developer: ${esc(p.developer)}`
    : p.developerRecord
      ? `Registered developer: ${native(p.developerRecord)}`
      : 'Developer not published';
  return `<section class="block card pad" id="ov" data-part="ov"><div class="title${PHOTOS && p.thumb != null ? ' withpic' : ''}"><div>${crumbs([p.area, '#/projects/' + slug(p.area)], [p.name])}<h1>${esc(p.name)}</h1>${p.arabic && p.arabic !== p.name ? `<p class="muted">${native(p.arabic)}</p>` : ''}<p class="kind">${esc(p.kind)} in ${esc(p.area)}${p.number ? ` · DLD project ${p.number}` : ''}</p><p class="muted">${maker}</p><div class="row actions"><button class="btn" data-save="${p.id}" data-word="1" aria-pressed="${saved.has(p.id)}">${saved.has(p.id) ? 'Saved to watchlist' : 'Save to watchlist'}</button><a class="btn alt" href="#/compare/${p.id}">Compare</a>${p.point ? `<a class="btn alt" href="#/map/${p.id}">Show on map</a>` : ''}</div></div>${PHOTOS && p.thumb != null ? `<div class="pic" role="img" aria-label="Latest satellite photo of ${esc(p.name)}" style="${thumb(p)}"></div>` : ''}</div><h2 tabindex="-1">At a glance</h2>${glance(p, log, alerts)}</section>`;
}
function record(p) {
  if (!p.number) return '<p>No single DLD project is matched to this site.</p>';
  const notes = [
    p.start && p.start === p.due && 'The start and end dates are the same. Shown as supplied.',
    p.start && p.due && p.start > p.due && 'The start date is after the end date. Shown as supplied.',
    p.status === 'FINISHED' &&
      p.percent != null &&
      p.percent < 99.5 &&
      `DLD lists the project as finished and its progress as ${pct(p)}. Shown as supplied.`,
  ].filter(Boolean);
  return `<p class="muted">From the Dubai Land Department file of ${day(recordDate(p))}. Progress is what was reported to DLD, not a satellite estimate.</p>${notes.map((n) => `<p class="note">${n}</p>`).join('')}<dl class="record-list">${[
    fact('Project number', p.number),
    fact('Name in the record', p.official && p.official.toLowerCase() !== p.name.toLowerCase() ? native(p.official) : null),
    fact('Status', st(p)[0]),
    fact('Reported progress', pct(p) || 'Not given'),
    fact('Start date', day(p.start)),
    fact('Planned end date', day(p.due)),
    fact('Completion date', p.completed ? day(p.completed) : null),
    fact('Units', p.units ? num(p.units) : null),
    fact('Villas or plots', p.villas ? num(p.villas) : null),
    fact('Floors', p.floors ? esc(p.floors) : null),
    fact('Plot area', p.plotArea ? num(p.plotArea) + ' m²' : null),
    fact('Plot code', esc(p.plotCode)),
    fact('Parcel ID', esc(p.parcel)),
    fact('Registered developer', p.developerRecord ? native(p.developerRecord) : null),
    fact('Escrow bank', p.escrow ? native(p.escrow) : null),
  ].join(
    '',
  )}</dl>${p.description ? `<p class="muted described"><b>Description in the record:</b> ${esc(p.description)}</p>` : ''}${dldEvents(p)}`;
}
function changeTable(log) {
  const [from, to] = log[0],
    onePair = log.every((c) => c[1] === to) /* then the dates go in the heading, not in every row */,
    dated = (text, date) => `<td>${text}${onePair ? '' : `<small>${day(date)}</small>`}</td>`;
  return `<p class="muted">Differences between the DLD files we saved. DLD does not give reasons.</p><div class="scroll"><table><thead><tr><th scope="col">Field</th><th scope="col">${onePair ? day(from) : 'Before'}</th><th scope="col">${onePair ? day(to) : 'After'}</th><th scope="col">Difference</th></tr></thead><tbody>${log
    .map((c) => {
      const x = changed(c);
      return `<tr><th scope="row">${x.name}</th>${dated(x.before, c[0])}${dated(x.after, c[1])}<td>${x.gap}</td></tr>`;
    })
    .join('')}</tbody></table></div>`;
}
/* The DLD rows repeat the record, so a table is drawn only when another source adds something. */
const FROM_DLD = 'DLD projects export';
const otherEvidence = (p) => p.events.some((e) => e.source !== FROM_DLD);
const dldEvents = (p) =>
  otherEvidence(p) || !p.events.length
    ? ''
    : `<details><summary>Dated entries in the record</summary><ul class="links">${p.events.map((e) => `<li>${day(e.date)}: ${esc(e.title)}. ${esc(e.text)}</li>`).join('')}</ul></details>`;
const evidence = (p) =>
  `<p class="muted">Dated records only. Each row says what was seen or reported on that date.</p><div class="scroll"><table class="evidence"><thead><tr><th scope="col">Date</th><th scope="col">What the evidence shows</th><th scope="col">Source</th></tr></thead><tbody>${p.events.map((e) => `<tr><td>${e.date ? day(e.date) : 'Undated'}</td><td><b>${esc(e.title)}</b><br>${esc(e.text)}</td><td>${e.url ? `<a href="${esc(e.url)}" target="_blank" rel="noopener">${esc(e.source)}</a>` : esc(e.source)}</td></tr>`).join('')}</tbody></table></div>`;
/* Notes about the position stay. Notes about dates and progress are written from the record instead, for every project. */
const positionNotes = (p) => p.flags.filter((x) => !/^The (registry|planned) (end date passed|marks this project finished)/.test(x));
const sourceList = (p) =>
  `<p><b>DLD record:</b> Dubai Land Department open data, file of ${day(recordDate(p))}.</p>${p.plain ? '' : `<p><b>Position:</b> ${esc(p.positionText)}${p.point ? ` <span class="meta">${p.point[1].toFixed(5)}, ${p.point[0].toFixed(5)}</span>` : ''}</p>`}${positionNotes(
    p,
  )
    .map((x) => `<p class="note">${esc(x)}</p>`)
    .join(
      '',
    )}${p.links.length ? `<ul class="links">${p.links.map((l) => `<li><a href="${esc(l[1])}" target="_blank" rel="noopener">${esc(l[0])}</a></li>`).join('')}</ul>` : ''}<p><a href="#/sources">How we collect this, and its limits</a></p>`;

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
const featureSection = (f, part, p) =>
  section(
    'f-' + f.name,
    part,
    esc(f.title),
    `<div data-feature="${f.name}"></div>${f.name === 'outlines' ? `<p class="meta updated">Position: ${esc(p.positionText)}</p>` : ''}<p class="meta updated">Page updated ${day(f.made_on)}</p>`,
  );

/* ---- section menu ---- */
/* Marks the part being read, and moves the page and the keyboard focus to the part that is chosen. */
function followSections() {
  const menu = app.querySelector('.subnav'),
    buttons = [...menu.querySelectorAll('[data-go]')],
    parts = [...app.querySelectorAll('[data-part]')];
  let now = null;
  const mark = () => {
    if (!menu.isConnected) return removeEventListener('scroll', mark);
    const line = menu.getBoundingClientRect().bottom + 40,
      end = innerHeight + scrollY >= document.documentElement.scrollHeight - 4,
      part = end && scrollY > 0 ? parts.at(-1) : parts.findLast((s) => s.getBoundingClientRect().top <= line) || parts[0];
    if (part.dataset.part === now) return;
    now = part.dataset.part;
    for (const b of buttons) {
      if (b.dataset.go !== now) b.removeAttribute('aria-current');
      else {
        b.setAttribute('aria-current', 'true');
        b.parentNode.scrollLeft = b.offsetLeft - b.parentNode.offsetLeft - 16;
      }
    }
  };
  addEventListener('scroll', mark, { passive: true });
  mark();
  for (const b of app.querySelectorAll('[data-go]'))
    b.onclick = () => {
      const to = parts.find((s) => s.dataset.part === b.dataset.go);
      to.scrollIntoView({ behavior: 'instant' });
      to.querySelector('h2').focus({ preventScroll: true });
      mark();
    };
}

/* ---- the page ---- */
function detail(id) {
  const p = byId.get(id);
  const log = changesOf(p),
    measured = !!(p.frames && sig(p.id)),
    feats = featuresOf(p),
    alerts = feats.filter((f) => f.name === 'alerts'),
    makers = feats.filter((f) => f.name === 'developers'),
    others = feats.filter((f) => !['alerts', 'developers'].includes(f.name)),
    ground = measured || others.length > 0,
    /* The menu holds five items, so Sources joins the part before it when there are alerts. */
    last = alerts.length && measured ? 'gr' : 'so',
    menu = [
      ['ov', 'At a glance'],
      alerts.length && ['al', 'Worth checking'],
      measured && ['ph', 'Photos'],
      ['dl', 'DLD record'],
      ground && ['gr', last === 'gr' ? 'Ground and sources' : 'Ground'],
      last === 'so' && ['so', 'Sources'],
    ].filter(Boolean);
  app.innerHTML = `${tabs(menu)}<div class="wrap project">${intro(
    p,
    log,
    alerts.flatMap((f) => f.records),
  )}${alerts.map((f) => featureSection(f, 'al', p)).join('')}${measured ? section('ph', 'ph', 'See the site', photosIntro(p) + '<div id="V"></div>') : ''}${log.length ? section('ch', 'dl', 'What changed in the DLD record', changeTable(log)) : ''}${section('dl', 'dl', 'DLD record', record(p))}${otherEvidence(p) ? section('ev', 'dl', 'Dated evidence', evidence(p)) : ''}${makers.map((f) => featureSection(f, 'dl', p)).join('')}${ground ? `<div class="side-by-side">${measured ? readings() : ''}${others.map((f) => featureSection(f, 'gr', p)).join('')}</div>` : ''}${section('so', last, 'Sources and limits', sourceList(p))}</div>`;
  followSections();
  drawFeatures(feats, p);
  if (measured) drawReadings(p, viewer(document.getElementById('V'), p));
}
function photosIntro(p) {
  const first = p.frames.dates[0].date;
  return `<p class="muted">${p.start && first < p.start && p.start < p.frames.dates.at(-1).date ? `The last photo before the DLD start date of ${day(p.start)}, beside the latest one.` : 'An earlier photo beside the latest one.'}</p><p class="meta">Position: ${esc(p.positionText)}</p>`;
}

/* ---- radar and colour readings ---- */
/* Moves smaller than "small" are called a small change. These limits are our own, for wording only. */
const RADAR_SMALL = 1.5;
/* A check on what radar can say: projects that were finished before the first reading should not change, yet some do. */
const OLD = P.filter((p) => p.status === 'FINISHED' && p.completed && p.completed < '2016-12' && delta(col(p.id, 'radar', 0), 12)),
  OLD_MOVED = OLD.filter((p) => Math.abs(delta(col(p.id, 'radar', 0), 12).d) >= RADAR_SMALL).length;
const COLOURS = [
  {
    chip: 'Green plants',
    axis: 'Green plant index (NDVI)',
    code: 'NDVI',
    small: 0.03,
    up: 'More green shows than at the start of this chart.',
    down: 'Less green shows than at the start of this chart.',
  },
  {
    chip: 'Bare ground',
    axis: 'Bare ground index (BSI)',
    code: 'BSI',
    small: 0.03,
    up: 'More bare ground shows than at the start of this chart.',
    down: 'Less bare ground shows than at the start of this chart.',
  },
  {
    chip: 'Brightness',
    axis: 'Brightness (share of light reflected)',
    code: 'Brightness',
    small: 0.05,
    up: 'The site looks brighter than at the start of this chart.',
    down: 'The site looks darker than at the start of this chart.',
  },
];
/* A project's charts open one year before its DLD start date, with at least two years to show. The first radar month is month 12. */
function chartStart(p) {
  if (!p.start || p.start < '2017-01') return 12;
  const at = M.indexOf(+p.start.slice(0, 4) - 1 + p.start.slice(4, 7));
  return Math.max(12, Math.min(at < 0 ? M.length : at, M.length - 24));
}
const readings = () =>
  section(
    'ra',
    'gr',
    'Has the ground changed? Radar',
    `<p class="reading" id="RT"></p><p class="muted" id="RC"></p><div id="R"></div><p id="WP"><button class="btn alt" id="WB"></button></p><details><summary>Technical detail</summary><p id="RD"></p><h3>VH echo</h3><div id="RH"></div></details>`,
  ) +
  section(
    'op',
    'gr',
    'What covers the ground? Satellite colour',
    `<p class="reading" id="OT"></p><p class="muted">Worked out from the colours in the clearest satellite image of each month.</p><div class="chips switch" id="OC" role="group" aria-label="Measure">${COLOURS.map((m, i) => `<button class="chip" data-m="${i}" aria-pressed="${i === 1}">${m.chip}</button>`).join('')}</div><div id="O"></div><details><summary>Technical detail</summary><p id="OD"></p></details>`,
  );
function drawReadings(p, pick) {
  const el = (id) => document.getElementById(id),
    near = chartStart(p),
    circle = `Each value is the average inside a circle of ${p.radius} m around the project point, so nearby roads and buildings can be included.`,
    halves = (d, digits, unit) =>
      `It averaged ${fixed(d.a, digits)}${unit} in the 12 months from ${mon(d.from)} and ${fixed(d.b, digits)}${unit} over the last 12 months of readings.`;
  let first = near,
    metric = 1;
  const radar = () => {
    const vv = col(p.id, 'radar', 0),
      d = delta(vv, first),
      shared = { d: 1, u: ' dB', axis: 'Echo strength (dB)', events: events(p), first, pick };
    el('RT').textContent = !d
      ? 'There are too few radar readings to compare.'
      : Math.abs(d.d) < RADAR_SMALL
        ? 'Little change. The radar echo is close to what it was at the start of this chart.'
        : `The radar echo is ${d.d > 0 ? 'stronger' : 'weaker'} than at the start of this chart. ${
            p.completed && p.completed.slice(0, 7) <= M[first]
              ? `DLD lists this project as completed on ${day(p.completed)}, before the chart begins, so building it is not the cause.`
              : 'Building work can cause this, but radar alone cannot confirm it.'
          }`;
    el('RC').textContent =
      `Buildings usually send back a stronger radar echo than bare sand, but nearby work, traffic and radar noise also move it: ${num(OLD_MOVED)} of ${num(OLD.length)} mapped projects that were finished before these readings began still moved by ${RADAR_SMALL} dB (decibels) or more. Choose a month to see the latest photo up to then.`;
    chart(el('R'), [{ n: 'Radar echo', v: vv, c: '#17695a' }], { ...shared, label: `Monthly radar echo for ${p.name}` });
    chart(el('RH'), [{ n: 'VH echo', v: col(p.id, 'radar', 1), c: '#b0612a' }], {
      ...shared,
      label: `Monthly VH radar echo for ${p.name}`,
    });
    el('RD').textContent =
      `The readings come from the Sentinel-1 satellite. The main chart shows VV: the signal is sent and received in the same direction (vertical). VH is the part that returns turned sideways, and it reacts more to plants. Decibels (dB) compare the echo with the signal: 3 dB more is about twice as strong. ${circle} Each value is an average of dB readings. Tall towers lean in radar images, so a small circle can miss part of their echo.${d ? ` VV: ${halves(d, 1, ' dB')} We call a move under ${RADAR_SMALL} dB little change.` : ''}`;
  };
  const colour = () => {
    const m = COLOURS[metric],
      v = col(p.id, 'optical', metric),
      d = delta(v, first);
    el('OT').textContent = !d
      ? 'There are too few clear images to compare.'
      : Math.abs(d.d) < m.small
        ? `Little change in ${m.chip.toLowerCase()} since the start of this chart.`
        : d.d > 0
          ? m.up
          : m.down;
    chart(el('O'), [{ n: m.chip, v, c: '#17695a' }], {
      d: 2,
      axis: m.axis,
      events: events(p),
      first,
      pick,
      label: `Monthly ${m.chip.toLowerCase()} for ${p.name}`,
    });
    el('OD').textContent =
      `The images come from the Sentinel-2 satellite, with pixels of 10 to 20 m. NDVI compares red with near-infrared light and is higher with more green plants. BSI (bare soil index) also uses blue and shortwave infrared light and is higher with more exposed sand or soil. ${circle} Months without a clear image stay empty.${d ? ` ${m.code}: ${halves(d, 2, '')} We call a move under ${m.small} little change.` : ''}`;
  };
  const draw = () => {
    el('WB').textContent = first === near ? `Show from ${M[12].slice(0, 4)}` : 'Start near the project';
    radar();
    colour();
  };
  el('WP').hidden = near === 12;
  el('WB').onclick = () => {
    first = first === near ? 12 : near;
    draw();
  };
  el('OC').onclick = (e) => {
    const b = e.target.closest('[data-m]');
    if (!b) return;
    metric = +b.dataset.m;
    el('OC')
      .querySelectorAll('button')
      .forEach((x) => x.setAttribute('aria-pressed', x === b));
    colour();
  };
  draw();
}
