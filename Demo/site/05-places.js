/* ---- section tabs ---- */
const tabs = (s) =>
  `<div class="subnav" role="navigation" aria-label="On this page"><div class="wrap">${s.map((x) => `<button class="chip" data-go="${x[0]}">${x[1]}</button>`).join('')}</div></div>`;
const jump = (id) => scrollTo({ top: document.getElementById(id).getBoundingClientRect().top + scrollY - 128, behavior: 'instant' });
function bindTabs() {
  document.querySelector('.subnav').onclick = (e) => {
    const b = e.target.closest('[data-go]');
    if (b) jump(b.dataset.go);
  };
}
const crumbs = (...a) =>
  `<p class="meta crumbs"><a href="#/projects">Projects</a>${a.map((x) => ` / ${x[1] ? `<a href="${x[1]}">${esc(x[0])}</a>` : esc(x[0])}`).join('')}</p>`;
const slug = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, '-');
const PLACES = uniq(P.map((p) => p.area))
  .map((n) => ({
    name: n,
    slug: slug(n),
    com: COM.get(n) || { intro: '', plain: true, box: P.find((p) => p.area === n && p.box)?.box },
    list: COM.has(n) ? inCom(COM.get(n)) : P.filter((p) => p.area === n),
  }))
  .sort((a, b) => b.list.length - a.list.length || a.name.localeCompare(b.name));
function placeCard(x) {
  const c = x.list.find((p) => p.id === 'af-2261') || x.list.find((p) => p.thumb != null) || x.list[0],
    n = x.list.length;
  return `<article class="card pc"><div class="pic" style="${thumb(c)}"></div><h3><a href="#/projects/${x.slug}">${esc(x.name)}</a></h3><p class="muted">${[
    `${n} project${n > 1 ? 's' : ''}`,
    ...[
      ['FINISHED', 'finished'],
      ['ACTIVE', 'under construction'],
    ]
      .map((s) => [x.list.filter((p) => p.status === s[0]).length, s[1]])
      .filter((s) => s[0])
      .map((s) => s.join(' ')),
  ].join(' · ')}</p></article>`;
}
