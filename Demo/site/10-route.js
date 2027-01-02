/* ---- addresses: everything after # picks the page. A Map, so odd words such as __proto__ find nothing ---- */
const PAGES = new Map([
  ['', explore],
  ['al-furjan', (kind) => projects('al-furjan', kind)],
  ['projects', projects],
  ['map', mapPage],
  ['project', openProject],
  ['compare', compare],
  ['dld', dld],
  ['watchlist', watch],
  ['sources', sources],
]);
function openProject(id) {
  const p = findProject(id);
  if (!p) return missing('This project is not on the site.');
  if (p.id !== id) history.replaceState(history.state, '', '#/project/' + p.id);
  detail(p.id);
}
function missing(what = 'This page does not exist.') {
  app.innerHTML = `<div class="wrap"><section class="block"><h1>Not found</h1><p class="lead">${esc(what)} The address may be old or mistyped.</p><div class="row"><a class="btn" href="#/projects">Search projects</a><a class="btn alt" href="#/">Go to the start</a></div></section></div>`;
}
function route() {
  const parts = location.hash
    .replace(/^#\/?/, '')
    .split('?')[0]
    .split('/')
    .map((x) => {
      try {
        return decodeURIComponent(x);
      } catch {
        return x;
      }
    });
  const [page, ...rest] = parts,
    draw = PAGES.get(page);
  onresize = null;
  document.body.classList.toggle('onmap', page === 'map');
  draw ? draw(...rest) : missing();
  const tab = ['project', 'al-furjan'].includes(page) ? 'projects' : page;
  document.querySelectorAll('#menu a').forEach((x) => {
    x.getAttribute('href') === '#/' + tab ? x.setAttribute('aria-current', 'page') : x.removeAttribute('aria-current');
  });
  const name = app.querySelector('h1')?.textContent;
  document.title = !page || !name ? HOME_TITLE : name + ' | MileStone';
}
const HOME_TITLE = document.title;
/* Screen readers hear the new page, and the next Tab starts at its top. */
function focusHeading() {
  const h = app.querySelector('h1') || app;
  h.tabIndex = -1;
  h.focus({ preventScroll: true });
}
/* The browser cannot restore the scroll of a page that is drawn later, so each history entry keeps its own. */
history.scrollRestoration = 'manual';
const keepScroll = () => history.replaceState({ ...history.state, y: Math.round(scrollY) }, '');
addEventListener('scroll', later(keepScroll, 100), { passive: true });
document.addEventListener('click', (e) => e.target.closest('a[href^="#/"]') && keepScroll(), true);
const toOldScroll = () => scrollTo({ top: history.state?.y || 0, behavior: 'instant' });
addEventListener('hashchange', () => {
  menu(false);
  route();
  toOldScroll();
  focusHeading();
});
/* ---- phone menu and skip link ---- */
const menuButton = document.getElementById('menu-button');
const menu = (open) => {
  menuButton.setAttribute('aria-expanded', open);
  document.body.classList.toggle('menu-open', open);
};
menuButton.onclick = () => menu(menuButton.getAttribute('aria-expanded') !== 'true');
document.addEventListener('keydown', (e) => {
  if (e.key !== 'Escape' || !document.body.classList.contains('menu-open')) return;
  menu(false);
  menuButton.focus();
});
document.addEventListener('click', (e) => e.target.closest('header') || menu(false));
document.querySelector('.skip').onclick = (e) => {
  e.preventDefault();
  focusHeading();
};
if (!window.DUBAI)
  document.getElementById('notice').innerHTML =
    `<p role="alert"><b>Most of the registry list did not load.</b> Only ${num(REG.length)} projects are shown. Keep demo-dubai.js in the same folder as demo.html, then reload.</p>`;
route();
toOldScroll();
