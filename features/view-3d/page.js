// A simple block on the project page: the project outline raised to DLD's planned floors. Plain SVG, no library.
const METRES_PER_FLOOR = 3.5;   // our assumption, not a DLD figure. The page says so
const TILT = 30 * Math.PI / 180, STEP = 15;   // how far the view looks down, and how far one button press turns it, in degrees
const MANY_HOMES = ['Villas and townhouses', 'Community'];
const LOOK = {   // stage: [name, how the block is drawn, words under the drawing]
  'visually complete': ['Visually complete', 'solid', 'Solid block: the model suggests the building looks complete.'],
  'structure rising': ['Structure rising', 'glass', 'Part built, height not known. The see-through shape is what is planned.'],
  'cleared ground': ['Cleared ground', 'dashed', 'Cleared ground. The dashed shape is what is planned.'],
  'unsure': ['Unsure', 'dashed', 'Stage not clear. The dashed shape is what is planned.'],
};
const NO_STAGE = ['Not enough data', 'dashed', LOOK.unsure[2]];

// [longitude, latitude] to metres east and north of the middle, anticlockwise, without the repeated last point.
function metres(shape) {
  const lat = shape[0][1] * Math.PI / 180, all = shape.map(([x, y]) => [x * 111320 * Math.cos(lat), y * 111320]);
  const [a, b] = [all[0], all[all.length - 1]], pts = a[0] === b[0] && a[1] === b[1] ? all.slice(0, -1) : all;
  const mid = i => (Math.max(...pts.map(p => p[i])) + Math.min(...pts.map(p => p[i]))) / 2, x0 = mid(0), y0 = mid(1);
  const out = pts.map(([x, y]) => [x - x0, y - y0]), area = out.reduce((s, p, i) => { const q = out[(i + 1) % out.length]; return s + p[0] * q[1] - q[0] * p[1]; }, 0);
  return area < 0 ? out.reverse() : out;
}

// Walls that face the viewer, the farthest first. Comparing middles goes wrong on L and U shapes, so compare where two walls overlap on screen.
function wallsInOrder(pts) {
  const left = pts.map((a, i) => [a, pts[(i + 1) % pts.length]]).filter(([a, b]) => b[0] - a[0] > 1e-6), out = [];
  const depth = ([a, b], x) => a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]);
  const behind = (w, v) => { const from = Math.max(w[0][0], v[0][0]), to = Math.min(w[1][0], v[1][0]), x = (from + to) / 2; return to - from > 1e-6 && depth(w, x) > depth(v, x); };
  while (left.length) out.push(...left.splice(Math.max(0, left.findIndex(v => !left.some(w => w !== v && behind(w, v)))), 1));
  return out;
}

function scene(pts, height, how, degrees) {
  const t = degrees * Math.PI / 180, turned = pts.map(([x, y]) => [x * Math.cos(t) - y * Math.sin(t), x * Math.sin(t) + y * Math.cos(t)]);
  const at = ([x, y], z) => `${x.toFixed(2)},${(-y * Math.sin(TILT) - z * Math.cos(TILT)).toFixed(2)}`;
  const face = (points, style) => `<${points.length > 2 ? 'polygon' : 'polyline'} points="${points.join(' ')}" ${style} vector-effect="non-scaling-stroke" stroke-linejoin="round"/>`;
  const level = z => turned.map(p => at(p, z)), ground = face(level(0), 'fill="#d9c7a3" stroke="#7a6a45" stroke-width="1.5"');
  if (!height) return ground;
  const wall = ([a, b]) => [at(a, 0), at(b, 0), at(b, height), at(a, height)];
  if (how === 'solid') return ground + wallsInOrder(turned).map(w => {
    const side = (w[1][1] - w[0][1]) / Math.hypot(w[1][0] - w[0][0], w[1][1] - w[0][1]), colour = `hsl(167 58% ${(30 + 10 * side).toFixed(0)}%)`;
    return face(wall(w), `fill="${colour}" stroke="${colour}" stroke-width="1"`);
  }).join('') + face(level(height), 'fill="#8fc4b4" stroke="#17695a" stroke-width="1"');
  if (how === 'glass') return ground + turned.map((a, i) => wall([a, turned[(i + 1) % turned.length]])).concat([level(height)]).map(f => face(f, 'fill="#17695a" fill-opacity=".1" stroke="#17695a" stroke-width="1"')).join('');
  // Each upright is one open line, drawn once: two dashed lines on top of each other look solid.
  return ground + turned.map(p => [at(p, 0), at(p, height)]).concat([level(height)]).map(f => face(f, 'fill="none" stroke="#52625d" stroke-width="1.2" stroke-dasharray="5 4"')).join('');
}

// An arrow on the ground that points north, turned with the block.
function north(degrees) {
  const t = degrees * Math.PI / 180, x = -Math.sin(t), y = -Math.cos(t) * Math.sin(TILT);
  return `<ellipse rx="20" ry="10" fill="none" stroke="#d9cfbb"/><line x2="${(x * 20).toFixed(1)}" y2="${(y * 20).toFixed(1)}" stroke="#7a2e00" stroke-width="2.5"/><circle r="2" fill="#7a2e00"/><text x="${(x * 29).toFixed(1)}" y="${(y * 34 + 4).toFixed(1)}" text-anchor="middle" font-size="12" font-weight="700" fill="#7a2e00">N</text>`;
}

milestone.show('3d', (box, records, project, tools) => {
  const r = records[0], used = r.outline_used;
  // The shapes are already on the page for the map (D in Demo/site-template.html), so feature-3d.json does not repeat them.
  const outline = D.features.find(f => f.name === 'outlines')?.records.find(o => o.number === r.number);
  if (!outline) { box.innerHTML = '<p>The outline of this project is not available, so there is nothing to draw.</p>'; return; }
  const many = MANY_HOMES.includes(project.kind), flat = many || r.planned_floors == null, height = flat ? 0 : r.planned_floors * METRES_PER_FLOOR;
  const [stage, how, words] = LOOK[r.stage] || NO_STAGE, floors = r.planned_floors == null ? 'not given by DLD' : tools.num(r.planned_floors);
  const caption = many ? 'Only the outline is shown. This project has many homes, so one block would be wrong.' : flat ? 'Only the outline is shown, because DLD gives no usable floor count.' : words;
  const warning = project.status === 'FINISHED' && ['cleared ground', 'structure rising'].includes(r.stage) ? 'DLD lists this project as finished, so the suggested stage may be wrong or out of date.'
    : project.status === 'ACTIVE' && r.stage === 'visually complete' ? 'DLD still lists this project as active, so the suggested stage may be wrong.' : '';
  const pts = metres(outline.shape), radius = Math.max(...pts.map(p => Math.hypot(...p))), pad = radius * .08;
  const up = radius * Math.sin(TILT) + height * Math.cos(TILT), view = [-radius - pad, -up - pad, 2 * (radius + pad), up + radius * Math.sin(TILT) + 2 * pad].map(v => v.toFixed(2)).join(' ');
  const about = `${flat ? 'Flat outline' : 'Simple block'} of ${project.name}, seen from above at an angle. ${caption}${flat ? '' : ` Planned floors: ${floors}, drawn about ${tools.num(Math.round(height))} metres high.`}`;
  let degrees = 30;
  box.innerHTML = `<div style="position:relative;background:var(--sand);border:1px solid var(--line);border-radius:12px;overflow:hidden">
      <svg data-block viewBox="${view}" role="img" aria-label="${tools.esc(about)}" style="display:block;width:100%;height:340px;padding:12px;cursor:grab;touch-action:pan-y">${scene(pts, height, how, degrees)}</svg>
      <svg data-north viewBox="-40 -30 80 60" width="80" height="60" aria-hidden="true" style="position:absolute;right:8px;top:8px;pointer-events:none">${north(degrees)}</svg></div>
    <p style="margin-top:10px"><b>${caption}</b></p>
    <div class="row" style="margin-top:10px"><button type="button" class="btn alt" data-turn="-1">← Turn left</button><button type="button" class="btn alt" data-turn="1">Turn right →</button><span class="muted">or drag the drawing</span></div>
    <p style="margin-top:14px">Planned floors: <b>${floors}</b> · Stage: <b>${stage}</b>, provisional · ${r.photo_date ? 'photo date ' + tools.day(r.photo_date) : 'photo date unknown'}</p>
    ${warning ? `<p style="margin-top:8px">${warning}</p>` : ''}
    <p class="muted" style="margin-top:10px">${flat ? 'This is only the project outline, not the real design.' : `This is a simple block made from the project outline and DLD's planned floors. It is not the real design or a measured height. We assume ${METRES_PER_FLOOR} m for each floor.`} Some outlines follow the whole site, so the ${flat ? 'shape' : 'block'} can look wider than the building.</p>
    <p class="muted" style="margin-top:8px">Outline: <a href="${tools.esc(used.source)}" target="_blank" rel="noopener">${used.method === 'traced' ? `traced by the team from a photo dated ${tools.esc(tools.day(used.source_date))}` : '© OpenStreetMap contributors'}</a></p>`;
  const block = box.querySelector('[data-block]'), arrow = box.querySelector('[data-north]');
  const turn = by => { degrees = (degrees + by) % 360; block.innerHTML = scene(pts, height, how, degrees); arrow.innerHTML = north(degrees); };
  box.querySelectorAll('[data-turn]').forEach(b => { b.onclick = () => turn(b.dataset.turn * STEP); });
  let from = null;
  block.onpointerdown = e => { from = e.clientX; block.setPointerCapture(e.pointerId); };
  block.onpointermove = e => { if (from != null) { turn((e.clientX - from) * .6); from = e.clientX; } };
  block.onpointerup = block.onpointercancel = () => { from = null; };
});
