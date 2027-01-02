'use strict';
/* build_site.py packs the page data so it loads fast. These functions put it back. They touch no page, so test_site_pages.py can run them in Node. */
const DLD_EXPORT = { source: 'DLD projects export' };
/* What the registry record itself dates: the start, the completion and the day the record was saved. */
function registryEvents(p, saved) {
  if (!p.number || !p.status || p.status === 'NONE') return [];
  const reported = p.percent == null ? '' : `, ${+p.percent.toPrecision(6)}% reported`;
  return [
    p.start && { date: p.start, title: 'Registry start date', text: 'Project start recorded by the Dubai Land Department.', ...DLD_EXPORT },
    p.completed && {
      date: p.completed,
      title: 'Registry completion date',
      text: 'Completion recorded by the Dubai Land Department.',
      ...DLD_EXPORT,
    },
    {
      date: p.snap || saved,
      title: 'Registry snapshot',
      text: `Status ${p.status.replaceAll('_', ' ').toLowerCase()}${reported}.`,
      ...DLD_EXPORT,
    },
  ].filter(Boolean);
}
function unpack(D) {
  const rows = (columns, scale) => columns[0].map((v, i) => (v == null ? null : columns.map((c) => c[i] / scale)));
  for (const [id, s] of Object.entries(D.signals)) D.signals[id] = { radar: rows(s.radar, 100), optical: rows(s.optical, 1000) };
  for (const p of D.projects) {
    if (p.frames)
      p.frames.dates = p.frames.dates.map(([date, provider, satellite, link, zoom]) => ({
        date,
        provider,
        satellite,
        url:
          zoom == null ? link : `https://livingatlas.arcgis.com/wayback/#active=${link}&mapCenter=${p.point[0]}%2C${p.point[1]}%2C${zoom}`,
      }));
    const when = (e) => e.date || '0';
    p.events = [...registryEvents(p, D.snapshot), ...(p.events || [])].sort((a, b) => (when(a) < when(b) ? -1 : when(a) > when(b) ? 1 : 0));
  }
  return D;
}
/* The rest of the registry (demo-dubai.js) as project records without satellite data. */
function registryProjects(DB, have) {
  const names =
    'number name arabic kind status percent start due completed units villas area district developerRecord escrow floors parcel description snap';
  const keys = names.split(' '),
    lists = { area: DB.place, district: DB.area, developerRecord: DB.developer, escrow: DB.escrow };
  return DB.rows
    .filter((r) => !have.has(r[0]))
    .map((r) => {
      const p = Object.fromEntries(keys.map((k, i) => [k, lists[k] ? lists[k][r[i]] : r[i]]));
      if (p.area === '0') p.area = p.district; /* a few records have 0 instead of a community name */
      return {
        ...p,
        id: 'd-' + p.number,
        plain: true,
        match: 'plain',
        flags: [],
        links: [],
        point: null,
        thumb: null,
        positionText: 'Not placed yet. Satellite data is added one community at a time.',
        events: registryEvents(p),
      };
    });
}
