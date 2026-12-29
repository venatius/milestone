function compare(first) {
  const pool = P.filter((p) => sig(p.id));
  let ids = [byId.has(first) ? first : 'af-2395', first === 'af-3400' ? 'af-2395' : 'af-3400'];
  if (ids[0] === ids[1]) ids[1] = 'af-2951';
  app.innerHTML = `<div class="wrap"><section class="block"><h1>Compare projects</h1><p class="muted">Same measures, same months, side by side.</p><div class="grid g2" id="C" style="margin-top:20px"></div></section></div>`;
  const C = document.getElementById('C');
  const range = () => {
    const a = ids.flatMap((i) => col(i, 'radar', 0)).filter((x) => x != null);
    return a;
  };
  const draw = () => {
    C.innerHTML = ids
      .map((i, k) => {
        const p = byId.get(i),
          d = delta(col(i, 'radar', 0));
        return `<div class="card pad"><select class="field" style="width:100%" data-k="${k}" aria-label="Project ${k + 1}">${pool.map((x) => `<option value="${x.id}"${x.id === i ? ' selected' : ''}>${esc(x.name)}</option>`).join('')}</select><div class="pic" style="margin:16px 0;${thumb(p)}"></div><table><tbody>${[
          ['Type', esc(p.kind)],
          ['Area', esc(p.area)],
          ['Developer', esc(p.developer || 'Not published')],
          ['Status', stat(p)],
          ['Reported progress', pct(p) || 'Not reported'],
          ['Registry start', day(p.start)],
          [p.completed ? 'Completion' : 'Registry end date', day(p.completed || p.due)],
          ['Homes', p.units || p.villas ? num(p.units || p.villas) : 'Not reported'],
          ['VV change since 2017', d ? (d.d >= 0 ? '+' : '') + d.d.toFixed(1) + ' dB' : 'Not measured'],
        ]
          .map((x) => `<tr><td class="muted">${x[0]}</td><td><b>${x[1]}</b></td></tr>`)
          .join(
            '',
          )}</tbody></table><h3 style="margin-top:18px">Radar VV</h3><div data-r="${i}"></div><a class="btn alt" style="margin-top:12px" href="#/project/${i}">View project</a></div>`;
      })
      .join('');
    C.querySelectorAll('[data-r]').forEach((h) =>
      chart(h, [{ n: 'VV', v: col(h.dataset.r, 'radar', 0), c: '#17695a' }], {
        d: 0,
        u: ' dB',
        events: events(byId.get(h.dataset.r)),
        label: 'Radar VV',
        first: 12,
        h: 320,
      }),
    );
    C.querySelectorAll('select').forEach(
      (s) =>
        (s.onchange = () => {
          ids[+s.dataset.k] = s.value;
          draw();
        }),
    );
  };
  draw();
}
