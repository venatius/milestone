/* ---- section tabs ---- */
const tabs = (s) =>
  `<nav class="subnav" aria-label="On this page"><div class="wrap">${s.map((x) => `<button class="chip" data-go="${esc(x[0])}">${esc(x[1])}</button>`).join('')}</div></nav>`;
const jump = (id) => {
  const el = document.getElementById(id),
    bars = [...document.querySelectorAll('header,.subnav')].filter((b) => getComputedStyle(b).position === 'sticky');
  scrollTo({
    top: el.getBoundingClientRect().top + scrollY - bars.reduce((h, b) => h + b.offsetHeight, 12),
    behavior: 'instant',
  });
  return el;
};
function bindTabs() {
  const bar = document.querySelector('.subnav'),
    buttons = [...bar.querySelectorAll('[data-go]')];
  const show = (id) => buttons.forEach((b) => b.setAttribute('aria-current', b.dataset.go === id));
  bar.onclick = (e) => {
    const b = e.target.closest('[data-go]');
    if (!b) return;
    const h = jump(b.dataset.go).querySelector('h1,h2');
    if (h) {
      h.tabIndex = -1;
      h.focus({ preventScroll: true });
    }
    show(b.dataset.go);
  };
  /* the section under the bars is the current one */
  const o = new IntersectionObserver((seen) => seen.forEach((x) => x.isIntersecting && show(x.target.id)), {
    rootMargin: '-20% 0px -75%',
  });
  buttons.forEach((b) => {
    const el = document.getElementById(b.dataset.go);
    if (el) o.observe(el);
  });
}
const crumbs = (...a) =>
  `<p class="meta crumbs"><a href="#/projects">Projects</a>${a.map((x) => ` / ${x[1] ? `<a href="${esc(x[1])}">${esc(x[0])}</a>` : esc(x[0])}`).join('')}</p>`;
const slug = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, '-');
const PLACES = uniq(REG.map((p) => p.area).concat(SEENP.map((p) => p.area)))
  .map((name) => {
    const com = COM.get(name),
      list = com ? inCom(com) : P.filter((p) => p.area === name);
    return { name, slug: slug(name), com: com || { intro: '', plain: true, box: list.find((p) => p.box)?.box }, list };
  })
  .sort((a, b) => b.list.length - a.list.length || AZ.compare(a.name, b.name));
const seen = (x) => x.list.filter((p) => p.frames).length;
const WITH_HISTORY = PLACES.filter(seen).sort((a, b) => seen(b) - seen(a));
function placeCard(x) {
  const pic = D.pictures.places[x.slug],
    n = (s) => x.list.filter((p) => p.status === s).length,
    counts = [
      [n('FINISHED'), 'finished'],
      [n('ACTIVE'), 'active'],
    ];
  return `<article class="card pc"><div class="pic">${picture(pic, '')}${pic ? `<span class="stamp">${day(pic.date)}</span>` : ''}</div><h3><a href="#/projects/${esc(x.slug)}">${esc(x.name)}</a></h3><p class="muted">${[
    many(x.list.length, 'project'),
    ...counts.filter((c) => c[0]).map((c) => c.join(' ')),
  ].join(' · ')}</p></article>`;
}
const pictureCredit = () =>
  PHOTOS
    ? 'Photos: Esri World Imagery Wayback, Maxar / Vantor.'
    : 'Sentinel-2 images, 10 m per pixel. Contains modified Copernicus Sentinel data.';
