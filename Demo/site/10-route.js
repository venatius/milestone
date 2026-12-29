function route() {
  const [a, b, c] = location.hash
    .replace(/^#\/?/, '')
    .split('/')
    .map((x) => {
      try {
        return decodeURIComponent(x);
      } catch {
        return x;
      }
    });
  onresize = null;
  document.body.classList.toggle('onmap', a === 'map');
  (
    ({
      '': explore,
      'al-furjan': (k) => projects('al-furjan', k),
      projects,
      map: mapPage,
      project: detail,
      compare,
      dld,
      watchlist: watch,
      sources,
    })[a] || explore
  )(b, c);
  document.querySelectorAll('nav a').forEach((x) => {
    const h = x.getAttribute('href').replace('#/', '');
    h === (a === 'project' || a === 'al-furjan' ? 'projects' : a)
      ? x.setAttribute('aria-current', 'page')
      : x.removeAttribute('aria-current');
  });
  document.title = (app.querySelector('h1,h2')?.textContent || 'MileStone') + ' | MileStone';
}
addEventListener('hashchange', () => {
  scrollTo({ top: 0, behavior: 'instant' });
  route();
  app.focus({ preventScroll: true });
});
route();
