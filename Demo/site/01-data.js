const D = unpack(JSON.parse(document.getElementById('evidence').textContent)),
  M = D.months,
  app = document.getElementById('app'),
  IMG = 'Images/Satellite/',
  PHOTOS = D.photos !== false; /* the public copy has no Esri photo files */
document.documentElement.classList.toggle('nophotos', !PHOTOS);
const DB = window.DUBAI || { rows: [], changes: {}, place: [], developer: [], escrow: [], area: [] };
D.projects.push(...registryProjects(DB, new Set(D.projects.map((p) => p.number))));
const P = D.projects,
  byId = new Map(P.map((p) => [p.id, p])),
  byNumber = new Map(P.filter((p) => p.number).map((p) => [p.number, p])),
  COM = new Map(D.communities.map((c) => [c.name, c])),
  inCom = (c) => P.filter((p) => p.area === c.name && p.number && !p.site),
  F = inCom(D.communities[0]),
  REG = P.filter((p) => p.number && !p.site) /* every registry project. This is the one project count */,
  SEENP = P.filter((p) => p.frames);
/* A registry-only page has the address d-<number>. It changes when its community gets satellite data, so old links are found by number. */
const findProject = (id) => byId.get(id) || byNumber.get(+/^(?:d-)?(\d+)$/.exec(id)?.[1]);
const hasFeature = (name) => (D.features || []).some((f) => f.name === name);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const day = (d) =>
  d
    ? new Date(d + 'T00:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' })
    : 'Not given';
const mon = (m) => new Date(m + '-01T00:00:00Z').toLocaleDateString('en-GB', { month: 'short', year: 'numeric', timeZone: 'UTC' });
const num = (n) => Number(n).toLocaleString('en-GB');
const many = (n, one, more = one + 's') => `${num(n)} ${n === 1 ? one : more}`;
const ST = {
  FINISHED: ['Finished', '#17695a'],
  ACTIVE: ['Under construction', '#d97706'],
  QUIET: ['Active, no progress reported', '#8a6a3b'],
  NOT_STARTED: ['Not started', '#6b7280'],
  PENDING: ['Pending', '#7c3aed'],
  CONDITIONAL_ACTIVATING: ['Conditional activation', '#db2777'],
  FRIEZED: ['Frozen', '#1d4ed8'],
  CANCELLED: ['Cancelled', '#991b1b'],
  NONE: ['Finished, not in the DLD list', '#17695a'],
};
/* The registry calls a project active before any work is reported, so those get their own label. */
const state = (p) => (p.status === 'ACTIVE' && !p.percent ? 'QUIET' : p.status);
/* A status this page does not know is shown as the registry wrote it, never as a guess. */
const label = (s) => (Object.hasOwn(ST, s) ? ST[s] : [s || 'Status not given', '#6b7280']),
  st = (p) => label(state(p)),
  stat = (p) => `<span class="st" style="--c:${st(p)[1]}">${esc(st(p)[0])}</span>`;
const pct = (p) => (p.percent == null ? null : p.percent.toLocaleString('en-GB', { maximumFractionDigits: 1 }) + '%');
const late = (p) => p.status === 'ACTIVE' && p.due && p.due < (p.snap || D.snapshot);
/* ---- watchlist, saved in this browser ---- */
let saved = new Set();
function readSaved() {
  try {
    saved = new Set(JSON.parse(localStorage.getItem('ms-watch') || '[]').map((id) => findProject(id)?.id || id));
  } catch {}
}
readSaved();
const mark = (p) =>
  `<button class="mark" data-save="${esc(p.id)}" aria-pressed="${saved.has(p.id)}" aria-label="Save ${esc(p.name)} to watchlist"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 3h12v18l-6-5-6 5z"/></svg></button>`;
function showSaved() {
  document.querySelectorAll('[data-save]').forEach((b) => {
    const on = saved.has(b.dataset.save);
    b.setAttribute('aria-pressed', on);
    if (b.dataset.word) b.textContent = on ? 'Saved to watchlist' : 'Save to watchlist';
  });
}
document.addEventListener('click', (e) => {
  const b = e.target.closest('[data-save]');
  if (!b) return;
  e.preventDefault();
  readSaved(); /* another tab may have saved something since */
  const id = b.dataset.save;
  saved.has(id) ? saved.delete(id) : saved.add(id);
  try {
    localStorage.setItem('ms-watch', JSON.stringify([...saved]));
  } catch {}
  showSaved();
  if (location.hash === '#/watchlist') {
    route();
    focusHeading(); /* the button that had the focus is gone */
  }
});
addEventListener('storage', (e) => {
  if (e.key !== 'ms-watch' && e.key !== null) return;
  readSaved();
  location.hash === '#/watchlist' ? route() : showSaved();
});
/* ---- pictures ---- */
function sheet(s, i) {
  const c = s.columns,
    r = Math.ceil(s.count / c);
  return `background-image:url('${IMG}${s.file}');background-size:${c * 100}% ${r * 100}%;background-position:${c > 1 ? ((i % c) / (c - 1)) * 100 : 0}% ${r > 1 ? (Math.floor(i / c) / (r - 1)) * 100 : 0}%`;
}
const thumb = (p) => (p.thumb == null || !PHOTOS ? '' : sheet(D.thumbs[p.set || 'main'], p.thumb));
/* The same picture from a smaller sheet, for lists. */
const smallThumb = (p) => {
  const t = D.thumbs[p.set || 'main'];
  return sheet({ ...t, file: t.small || t.file }, p.thumb);
};
/* A picture from D.pictures: its own small file, or one tile of a larger sheet when make_covers.py has not been run. */
const picture = (x, alt, eager) =>
  !x
    ? ''
    : x.columns
      ? `<div class="tile" role="img" aria-label="${esc(alt)}" style="--r:${x.width / x.height};${sheet(x, x.tile)}"></div>`
      : `<img src="${IMG}${esc(x.file)}" alt="${esc(alt)}"${eager ? ' fetchpriority="high"' : ' decoding="async" loading="lazy"'}>`;
/* Runs once, when the element is about to come on screen. */
function whenNear(el, run, margin = '400px') {
  const o = new IntersectionObserver(
    (seen) => {
      if (!seen.some((x) => x.isIntersecting)) return;
      o.disconnect();
      run();
    },
    { rootMargin: margin },
  );
  o.observe(el);
}
function card(p) {
  const about = [KN[p.kind] || p.kind, p.developer, p.area].filter(Boolean).join(' · '),
    when = late(p)
      ? `Registry end date ${day(p.due)}, still listed as active on ${day(p.snap || D.snapshot)}`
      : p.completed
        ? `Completed ${day(p.completed)}`
        : p.due
          ? `Registry end date ${day(p.due)}`
          : '';
  return `<article class="card hit">${p.thumb == null || !PHOTOS ? '' : `<div class="pic" style="${smallThumb(p)}"></div>`}<div class="in"><h3><a href="#/project/${esc(p.id)}">${esc(p.name)}</a></h3><p class="muted">${esc(about)}</p><p class="foot">${stat(p)}${pct(p) ? `<span class="muted">${pct(p)} reported</span>` : ''}</p>${when ? `<p class="muted">${when}</p>` : ''}</div>${mark(p)}</article>`;
}
