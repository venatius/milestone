// The outline on a project page. The map draws the same shapes itself, in Demo/site-template.html.
milestone.show('outlines', (box, records, project, tools) => {
  const r = records[0], east = Math.cos(r.shape[0][1] * Math.PI / 180);
  const xy = r.shape.map(([lon, lat]) => [lon * east, -lat]), xs = xy.map(p => p[0]), ys = xy.map(p => p[1]);
  const left = Math.min(...xs), top = Math.min(...ys), size = Math.max(Math.max(...xs) - left, Math.max(...ys) - top);
  const points = xy.map(([x, y]) => `${((x - left) / size * 100).toFixed(1)},${((y - top) / size * 100).toFixed(1)}`).join(' ');
  box.innerHTML = `<div class="row" style="gap:24px;align-items:center">
    <svg viewBox="-3 -3 106 106" width="130" height="130" role="img" aria-label="Outline of ${tools.esc(project.name)}, north at the top"><polygon points="${points}" fill="#17695a22" stroke="#17695a" stroke-width="2"/></svg>
    <div style="flex:1;min-width:220px"><p>About <b>${tools.num(r.area_m2)} m²</b> inside the outline. North is at the top.</p>
    <p class="muted" style="margin-top:8px">${r.method === 'traced' ? `Traced by the team from dated satellite photos and compared with the one from ${tools.day(r.source_date)}. ${r.certain ? 'An edge can be a few metres off. ' : 'Some edges were hard to see, so this one is less certain. '}` : ''}${r.checked_by ? `Checked by ${tools.esc(r.checked_by)} on ${tools.day(r.checked_on)}.` : (r.method === 'traced' ? '' : 'Compared with a satellite photo when it was added. ') + 'No teammate has signed it off yet.'} This is the shape drawn on the map, not a legal plot boundary.</p>
    <p style="margin-top:8px"><a href="#/map/${project.id}">See it on the map</a> · <a href="${tools.esc(r.source)}" target="_blank" rel="noopener">${r.method === 'traced' ? 'Photo used, on Esri\'s site' : '© OpenStreetMap contributors'}</a></p></div></div>`;
});
