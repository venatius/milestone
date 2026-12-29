/* ---- filters shared by lists ---- */
const KINDS = ['Community', 'Villas and townhouses', 'Apartments', 'Hotel apartments', 'Mall'];
const KN = {
  Community: 'Communities',
  'Villas and townhouses': 'Villas and townhouses',
  Apartments: 'Apartments',
  'Hotel apartments': 'Hotel apartments',
  Mall: 'Malls',
};
function match(p, f) {
  const q = (f.q || '').toLowerCase().trim();
  return (
    (!f.area || p.area === f.area) &&
    (!f.kind || p.kind === f.kind) &&
    (!f.status || (f.status === 'LATE' ? late(p) : p.status === f.status)) &&
    (!f.dev || p.developer === f.dev) &&
    (!f.year || (p.completed || p.due || '').startsWith(f.year)) &&
    (!q || [p.name, p.arabic, p.developer, p.area, p.number].join(' ').toLowerCase().includes(q))
  );
}
const opts = (a, v, all) =>
  `<option value="">${all}</option>` +
  a
    .map((x) => {
      const [k, l] = Array.isArray(x) ? x : [x, x];
      return `<option value="${esc(k)}"${k === v ? ' selected' : ''}>${esc(l)}</option>`;
    })
    .join('');
const uniq = (a) => [...new Set(a.filter(Boolean))].sort((x, y) => x.localeCompare(y));
function filterBar(pool, f, withArea) {
  const kinds = KINDS.filter((k) => pool.some((p) => p.kind === k));
  return `<div class="chips" role="group" aria-label="Type"><button class="chip" data-kind="" aria-pressed="${!f.kind}">All (${pool.length})</button>${kinds.map((k) => `<button class="chip" data-kind="${k}" aria-pressed="${f.kind === k}">${KN[k]} (${pool.filter((p) => p.kind === k).length})</button>`).join('')}</div>
<div class="row" style="margin-top:12px"><input class="field grow" type="search" data-f="q" value="${esc(f.q)}" placeholder="Name, developer or project number" aria-label="Search projects">
${withArea ? `<select class="field" data-f="area" aria-label="Area">${opts(uniq(pool.map((p) => p.area)), f.area, 'All areas')}</select>` : ''}
<select class="field" data-f="status" aria-label="Status">${opts([...uniq(pool.map((p) => p.status)).map((s) => [s, (ST[s] || [s])[0]]), ['LATE', 'Past registry end date']], f.status, 'Any status')}</select>
<select class="field" data-f="dev" aria-label="Developer" style="max-width:210px">${opts(uniq(pool.map((p) => p.developer)), f.dev, 'Any developer')}</select>
<select class="field" data-f="year" aria-label="Completion year">${opts(uniq(pool.map((p) => (p.completed || p.due || '').slice(0, 4))), f.year, 'Any completion year')}</select></div>`;
}
function bindFilters(root, f, draw) {
  root.addEventListener('click', (e) => {
    const b = e.target.closest('[data-kind]');
    if (!b) return;
    f.kind = b.dataset.kind;
    root.querySelectorAll('[data-kind]').forEach((x) => x.setAttribute('aria-pressed', x === b));
    draw();
  });
  root.addEventListener('input', (e) => {
    const k = e.target.dataset.f;
    if (k) {
      f[k] = e.target.value;
      draw();
    }
  });
}
function listing(host, pool, f, withArea) {
  host.innerHTML = `<div class="card pad fb">${filterBar(pool, f, withArea)}</div><p class="meta" style="margin:18px 0 12px" aria-live="polite"></p><div class="grid"></div><p style="text-align:center;margin-top:24px"><button class="btn">Show more</button></p>`;
  let n = 16;
  const g = host.querySelector('.grid'),
    c = host.querySelector('.meta'),
    more = host.querySelector('p .btn');
  const draw = () => {
    const r = pool.filter((p) => match(p, f));
    c.textContent = `${r.length} of ${pool.length} projects`;
    g.innerHTML = r.slice(0, n).map(card).join('') || '<p class="empty" style="grid-column:1/-1">No project matches these filters.</p>';
    more.hidden = r.length <= n;
  };
  bindFilters(host.querySelector('.fb'), f, () => {
    n = 16;
    draw();
  });
  more.onclick = () => {
    n += 24;
    draw();
  };
  draw();
}
