/* ---- filters shared by lists ---- */
const KINDS = ['Community', 'Villas and townhouses', 'Apartments', 'Hotel apartments', 'Mall'];
const KN = {
  Community: 'Communities',
  'Villas and townhouses': 'Villas and townhouses',
  Apartments: 'Apartments',
  'Hotel apartments': 'Hotel apartments',
  Mall: 'Malls',
};
const AZ = new Intl.Collator('en', { numeric: true, ignorePunctuation: true });
const opts = (a, v, all) =>
  `<option value="">${esc(all)}</option>` +
  a
    .map((x) => {
      const [k, l] = Array.isArray(x) ? x : [x, x];
      return `<option value="${esc(k)}"${k === v ? ' selected' : ''}>${esc(l)}</option>`;
    })
    .join('');
const uniq = (a) => [...new Set(a.filter(Boolean))].sort(AZ.compare);
const statuses = (pool) => [...uniq(pool.map(state)).map((s) => [s, label(s)[0]]), ['LATE', 'Active past the planned end date']];
/* ---- search: ignores case, accents, spaces and punctuation, and takes the words in any order ---- */
const plainText = (s) =>
  String(s ?? '')
    .toLowerCase()
    .normalize('NFKD')
    .replace(/[\u0300-\u036f\u0640\u064b-\u065f]/g, '')
    .replaceAll('ى', 'ي')
    .replaceAll('ة', 'ه')
    .replace(/[^\p{L}\p{N}]+/gu, ' ')
    .trim();
const searchable = new Map();
function searchText(p) {
  if (!searchable.has(p)) {
    const parts = [p.name, p.official, p.arabic, p.developer, p.developerRecord, p.area, p.number].map(plainText);
    searchable.set(p, { text: parts.join(' '), tight: parts.join('|').replaceAll(' ', ''), words: parts.join(' ').split(' ') });
  }
  return searchable.get(p);
}
const has = (p, w) => searchText(p).text.includes(w) || (w.length > 3 && searchText(p).tight.includes(w));
/* True when one letter was added, left out, changed or swapped with its neighbour. */
function oneTypo(a, b) {
  if (Math.abs(a.length - b.length) > 1) return false;
  let i = 0;
  while (i < a.length && a[i] === b[i]) i++;
  const rest = (x, n) => x.slice(i + n);
  return (
    rest(a, 1) === rest(b, 1) ||
    rest(a, 1) === rest(b, 0) ||
    rest(a, 0) === rest(b, 1) ||
    (a[i] === b[i + 1] && a[i + 1] === b[i] && rest(a, 2) === rest(b, 2))
  );
}
const nearly = (p, w) => w.length > 3 && searchText(p).words.some((x) => [-1, 0, 1].some((n) => oneTypo(w, x.slice(0, w.length + n))));
const inFilters = (p, f) =>
  (!f.area || p.area === f.area) &&
  (!f.kind || p.kind === f.kind) &&
  (!f.status || (f.status === 'LATE' ? late(p) : state(p) === f.status)) &&
  (!f.dev || p.developer === f.dev) &&
  (!f.year || (p.completed || p.due || '').startsWith(f.year));
/* {list, close}. close is true when nothing matched exactly and the list allows one typo in each word. */
function search(pool, f) {
  const list = pool.filter((p) => inFilters(p, f)),
    /* "DLD project no. 3504" means 3504 */
    q = plainText(f.q).replace(/^(?:(?:dld|project|number|no) )+(?=\d+$)/, ''),
    words = q.split(' ').filter(Boolean);
  if (!words.length) return { list, close: false };
  const exact = list.filter((p) => words.every((w) => has(p, w)));
  if (!exact.length) return { list: list.filter((p) => words.every((w) => has(p, w) || nearly(p, w))), close: true };
  const rank = (p) => {
    const name = plainText(p.name);
    return String(p.number) === q ? 0 : name.startsWith(q) ? 1 : words.every((w) => name.includes(w)) ? 2 : 3;
  };
  const ranked = exact.map((p) => [rank(p), p]).sort((a, b) => a[0] - b[0]);
  return { list: ranked.map((x) => x[1]), close: false };
}
/* Names that share the most letter pairs with a search that found nothing. */
function suggestions(q) {
  const pairs = (s) => new Set([...s.replaceAll(' ', '')].map((c, i, a) => c + (a[i + 1] || ''))),
    want = pairs(plainText(q)),
    score = (name) => {
      const has_ = pairs(plainText(name));
      return (2 * [...want].filter((x) => has_.has(x)).length) / (want.size + has_.size);
    };
  return uniq(P.flatMap((p) => [p.name, p.developer, p.area]))
    .map((name) => [score(name), name])
    .filter((x) => x[0] > 0.4)
    .sort((a, b) => b[0] - a[0])
    .slice(0, 4)
    .map((x) => x[1]);
}
/* ---- filters in the address, so Back, refresh and a shared link keep them ---- */
const readQuery = (keys) => {
  const q = new URLSearchParams(location.hash.split('?')[1] || '');
  return Object.fromEntries(keys.map((k) => [k, q.get(k) || '']));
};
function writeQuery(f) {
  const q = new URLSearchParams(Object.entries(f).filter((x) => x[1]));
  history.replaceState(history.state, '', location.hash.split('?')[0] + (q.size ? '?' + q : ''));
}
const searchLink = (f) => '#/projects?' + esc(new URLSearchParams(f));
const later = (run, ms) => {
  let t = 0;
  return () => {
    clearTimeout(t);
    t = setTimeout(run, ms);
  };
};
const SORTS = {
  name: ['Name', (a, b) => byName(a, b)],
  due: ['Planned end date, earliest first', (a, b) => (a.due || '9').localeCompare(b.due || '9')],
  start: ['Registry start, newest first', (a, b) => (b.start || '').localeCompare(a.start || '')],
  progress: ['Reported progress, highest first', (a, b) => (b.percent ?? -1) - (a.percent ?? -1)],
};
/* Names written only in Arabic come after the Latin ones, because most visitors cannot sort by them. */
const latin = (s) => /[a-z]/i.test(s);
const byName = (a, b) => latin(b.name) - latin(a.name) || AZ.compare(a.name, b.name);
/* The search box, filters and results. `changed` hears whether anything is being searched. */
function listing(host, pool, { area = false, kind = '', label = 'Search projects', changed = () => {} } = {}) {
  const f = readQuery(['q', 'kind', 'area', 'status', 'dev', 'year', 'sort', 'n']),
    step = 24,
    /* the mall has no registry record, so it can be found but is not counted among the registry projects */
    count = (a) => (area ? a.filter((p) => p.number).length : a.length),
    active = () => ['kind', 'area', 'status', 'dev', 'year'].filter((k) => f[k]).length;
  f.kind ||= kind;
  const select = (k, name, list, all) =>
    `<label class="sel"><span>${name}</span><select class="field" data-f="${k}">${opts(list, f[k], all)}</select></label>`;
  host.innerHTML = `<div class="card pad finder" role="search"><div class="row"><input class="field grow big" type="search" data-f="q" value="${esc(f.q)}" placeholder="Project, developer or number" aria-label="${esc(label)}" autocomplete="off" spellcheck="false"><button class="btn alt more" type="button" aria-expanded="false">Filters</button></div>
<div class="filters">${area ? select('area', 'Area', uniq(pool.map((p) => p.area)), 'All areas') : ''}${select('status', 'Status', statuses(pool), 'Any status')}${select(
    'kind',
    'Type',
    KINDS.filter((k) => pool.some((p) => p.kind === k)).map((k) => [k, KN[k]]),
    'Any type',
  )}${select('dev', 'Developer, where published', uniq(pool.map((p) => p.developer)), 'Any developer')}${select('year', 'Completion or end year', uniq(pool.map((p) => (p.completed || p.due || '').slice(0, 4))), 'Any year')}${select(
    'sort',
    'Sort by',
    Object.entries(SORTS).map(([k, s]) => [k, s[0]]),
    'Best match',
  )}</div></div><div class="found"><p role="status"></p><button class="link" type="button">Clear search and filters</button></div><p class="hint"></p><div class="hits"></div><p class="center"><button class="btn" type="button">Show more</button></p>`;
  const bar = host.querySelector('.finder'),
    said = host.querySelector('[role=status]'),
    clear = host.querySelector('.found .link'),
    hint = host.querySelector('.hint'),
    hits = host.querySelector('.hits'),
    more = host.querySelector('.center'),
    toggle = host.querySelector('.more');
  const draw = () => {
    const found = search(pool, f),
      n = Math.max(step, +f.n || 0),
      list = f.sort && SORTS[f.sort] ? [...found.list].sort(SORTS[f.sort][1]) : found.list,
      asked = !!plainText(f.q);
    said.textContent = `${num(count(list))} of ${many(count(pool), 'project')}`;
    clear.hidden = !f.q && !active();
    toggle.textContent = active() ? `Filters (${active()})` : 'Filters';
    const places = asked && area ? PLACES.filter((x) => plainText(x.name).includes(plainText(f.q))).slice(0, 4) : [],
      other = asked && !list.length ? suggestions(f.q) : [];
    hint.innerHTML = [
      found.close && list.length ? `Nothing matches “${esc(f.q)}” exactly. These are close.` : '',
      places.length
        ? `Area pages: ${places.map((x) => `<a href="#/projects/${esc(x.slug)}">${esc(x.name)}</a> (${x.list.length})`).join(', ')}`
        : '',
      f.dev && !f.q
        ? `Few projects have a published developer name. <a href="${searchLink({ q: f.dev, ...(f.status && { status: f.status }) })}">Search all projects for “${esc(f.dev)}”</a> to find more.`
        : '',
      other.length ? `Did you mean ${other.map((x) => `<a href="${searchLink({ q: x })}">${esc(x)}</a>`).join(', ')}?` : '',
    ]
      .filter(Boolean)
      .join('<br>');
    hint.hidden = !hint.innerHTML;
    hits.innerHTML =
      list.slice(0, n).map(card).join('') ||
      `<p class="empty">No project matches${asked ? ` “${esc(f.q)}”` : ''}${active() ? ' with these filters' : ''}. Try fewer words, or the project number from your contract.</p>`;
    more.hidden = list.length <= n;
    changed(asked || active() > 0);
  };
  const change = () => {
    if (!host.isConnected) return;
    f.n = '';
    writeQuery(f);
    draw();
  };
  const typed = later(change, 120);
  bar.addEventListener('input', (e) => {
    const k = e.target.dataset.f;
    if (!k) return;
    f[k] = e.target.value;
    k === 'q' ? typed() : change();
  });
  toggle.onclick = () => toggle.setAttribute('aria-expanded', bar.classList.toggle('open'));
  clear.onclick = () => {
    for (const k in f) f[k] = '';
    bar.querySelectorAll('[data-f]').forEach((x) => (x.value = ''));
    change();
    bar.querySelector('input').focus();
  };
  more.onclick = (e) => {
    if (!e.target.closest('button')) return;
    const first = Math.max(step, +f.n || 0);
    f.n = String(first + step);
    writeQuery(f);
    draw();
    hits.children[first]?.querySelector('a').focus({ preventScroll: true });
  };
  draw();
}
