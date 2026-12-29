'use strict';
const D = JSON.parse(document.getElementById('evidence').textContent),
  M = D.months,
  app = document.getElementById('app'),
  IMG = 'Images/Satellite/',
  PHOTOS = D.photos !== false; /* the public copy has no Esri photo files */
document.documentElement.classList.toggle('nophotos', !PHOTOS);
const DB = window.DUBAI || { rows: [], changes: {}, place: [], developer: [], escrow: [], area: [] };
/* Every other registry project: a record page without satellite data until its community is processed. */
{
  const have = new Set(D.projects.map((p) => p.number));
  for (const r of DB.rows) {
    if (have.has(r[0])) continue;
    const [
      number,
      name,
      arabic,
      kind,
      status,
      percent,
      start,
      due,
      completed,
      units,
      villas,
      pl,
      ar,
      dv,
      es,
      floors,
      parcel,
      description,
      seen,
    ] = r;
    const src = { source: 'DLD projects export' };
    D.projects.push({
      id: 'd-' + number,
      number,
      name,
      arabic,
      kind,
      status,
      percent,
      start,
      due,
      completed,
      units,
      villas,
      area: DB.place[pl],
      district: DB.area[ar],
      developerRecord: DB.developer[dv],
      escrow: DB.escrow[es],
      floors,
      parcel,
      description,
      plain: true,
      match: 'plain',
      flags: [],
      links: [],
      point: null,
      thumb: null,
      snap: seen,
      positionText: 'Not placed yet. Satellite data is added one community at a time.',
      events: [
        start && { date: start, title: 'Registry start date', text: 'Project start recorded by the Dubai Land Department.', ...src },
        completed && {
          date: completed,
          title: 'Registry completion date',
          text: 'Completion recorded by the Dubai Land Department.',
          ...src,
        },
        {
          date: seen,
          title: 'Registry snapshot',
          text: `Status ${status.replaceAll('_', ' ').toLowerCase()}${percent == null ? '' : ', ' + percent + '% reported'}.`,
          ...src,
        },
      ]
        .filter(Boolean)
        .sort((a, b) => (a.date < b.date ? -1 : 1)),
    });
  }
}
const P = D.projects,
  byId = new Map(P.map((p) => [p.id, p])),
  COM = new Map(D.communities.map((c) => [c.name, c])),
  inCom = (c) => P.filter((p) => p.area === c.name && p.number && !p.site),
  F = inCom(D.communities[0]),
  REG = P.filter((p) => p.number && !p.site),
  SEENP = P.filter((p) => p.frames);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const day = (d) =>
  d
    ? new Date(d + 'T00:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' })
    : 'Not given';
const mon = (m) => new Date(m + '-01T00:00:00Z').toLocaleDateString('en-GB', { month: 'short', year: 'numeric', timeZone: 'UTC' });
const num = (n) => Number(n).toLocaleString('en-GB');
const ST = {
  FINISHED: ['Finished', '#17695a'],
  ACTIVE: ['Under construction', '#d97706'],
  NOT_STARTED: ['Not started', '#6b7280'],
  PENDING: ['Pending', '#7c3aed'],
  CONDITIONAL_ACTIVATING: ['Conditional activation', '#db2777'],
  FRIEZED: ['Frozen', '#1d4ed8'],
  CANCELLED: ['Cancelled', '#991b1b'],
  NONE: ['Finished, not in the DLD list', '#17695a'],
};
const st = (p) => ST[p.status] || ST.NONE,
  stat = (p) => `<span class="st" style="--c:${st(p)[1]}">${st(p)[0]}</span>`;
const pct = (p) => (p.percent == null ? null : p.percent.toLocaleString('en-GB', { maximumFractionDigits: 1 }) + '%');
const late = (p) => p.status === 'ACTIVE' && p.due && p.due < (p.snap || D.snapshot);
let saved = new Set();
try {
  saved = new Set(JSON.parse(localStorage.getItem('ms-watch') || '[]'));
} catch {}
const mark = (p) =>
  `<button class="mark" data-save="${p.id}" aria-pressed="${saved.has(p.id)}" aria-label="Save ${esc(p.name)} to watchlist"><svg viewBox="0 0 24 24"><path d="M6 3h12v18l-6-5-6 5z"/></svg></button>`;
document.addEventListener('click', (e) => {
  const b = e.target.closest('[data-save]');
  if (!b) return;
  e.preventDefault();
  const id = b.dataset.save;
  saved.has(id) ? saved.delete(id) : saved.add(id);
  try {
    localStorage.setItem('ms-watch', JSON.stringify([...saved]));
  } catch {}
  document.querySelectorAll(`[data-save="${id}"]`).forEach((x) => {
    x.setAttribute('aria-pressed', saved.has(id));
    if (x.dataset.word) x.textContent = saved.has(id) ? 'Saved to watchlist' : 'Save to watchlist';
  });
  if (location.hash === '#/watchlist') route();
});
function sheet(s, i) {
  const c = s.columns,
    r = Math.ceil(s.count / c);
  return `background-image:url('${IMG}${s.file}');background-size:${c * 100}% ${r * 100}%;background-position:${c > 1 ? ((i % c) / (c - 1)) * 100 : 0}% ${r > 1 ? (Math.floor(i / c) / (r - 1)) * 100 : 0}%`;
}
const thumb = (p) => (p.thumb == null || !PHOTOS ? '' : sheet(D.thumbs[p.set || 'main'], p.thumb));
function card(p) {
  return `<article class="card pc">${mark(p)}<div class="pic" style="${thumb(p)}">${p.thumb == null ? '<span class="meta" style="position:absolute;inset:45% 12px auto;text-align:center">' + (p.plain ? 'Registry record only' : 'Waiting for a position check') + '</span>' : ''}<span class="tag">${esc(p.kind)}</span></div>
<h3><a href="#/project/${p.id}">${esc(p.name)}</a></h3><p class="muted">${esc([p.developer, p.area].filter(Boolean).join(' · '))}</p>
${p.percent != null ? `<div class="bar" role="img" aria-label="Registry reports ${pct(p)}"><i style="width:${Math.min(100, p.percent)}%"></i></div>` : ''}
<div class="foot">${stat(p)}<span class="meta">${pct(p) || ''}</span></div></article>`;
}
