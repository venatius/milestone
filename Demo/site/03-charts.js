/* ---- charts ---- */
const med = (a) => {
  a = a.filter((x) => x != null).sort((x, y) => x - y);
  return a.length ? (a.length % 2 ? a[a.length >> 1] : (a[a.length / 2 - 1] + a[a.length / 2]) / 2) : null;
};
const smooth = (v) => v.map((x, i) => (x == null ? null : med(v.slice(Math.max(0, i - 1), i + 2))));
const mean = (a) => {
  a = a.filter((x) => x != null);
  return a.length ? a.reduce((x, y) => x + y, 0) / a.length : null;
};
/* Calls draw(width) now and whenever the width changes, so chart text keeps its real size. It stops once the page is replaced. */
const fitted = new WeakMap();
function fitWidth(host, draw) {
  fitted.get(host)?.disconnect();
  let width = 0;
  const fit = () => {
    if (!host.isConnected) return observer.disconnect();
    const now = host.clientWidth; /* 0 while the chart sits in a closed "Technical detail" */
    if (now && now !== width) draw((width = now));
  };
  const observer = new ResizeObserver(fit);
  fitted.set(host, observer);
  observer.observe(host);
  fit();
}
/* Round axis values that cover lo to hi. */
function roundTicks(lo, hi, count = 5) {
  const rough = (hi - lo || 1) / (count - 1),
    ten = 10 ** Math.floor(Math.log10(rough)),
    step = [1, 2, 5, 10].map((k) => k * ten).find((k) => k >= rough * 0.999),
    from = Math.floor(lo / step + 1e-9),
    to = Math.max(from + 1, Math.ceil(hi / step - 1e-9));
  return Array.from({ length: to - from + 1 }, (_, i) => +((from + i) * step).toPrecision(12));
}
const decimals = (ticks) => Math.max(0, -Math.floor(Math.log10(ticks[1] - ticks[0]) + 1e-9));
/* A number without "-0", with a real minus sign. */
const fixed = (v, d) => {
  const t = v.toFixed(d);
  return +t === 0 ? t.replace('-', '') : t.replace('-', '−');
};
const signed = (v, d) => (+v.toFixed(d) > 0 ? '+' : '') + fixed(v, d);
/* The frame every chart shares: horizontal lines with round values, and the name and unit of the axis above them. */
function yAxis(ticks, Y, left, right, name, show = fixed) {
  const d = decimals(ticks);
  return (
    `<text x="0" y="12" class="axis">${esc(name)}</text>` +
    ticks
      .map(
        (v) =>
          `<line x1="${left}" x2="${right}" y1="${Y(v)}" y2="${Y(v)}" class="rule"/><text x="${left - 8}" y="${Y(v) + 4}" text-anchor="end">${show(v, d)}</text>`,
      )
      .join('')
  );
}
const legend = (items) =>
  `<div class="legend keys">${items.map(([color, text, block]) => `<span>${color ? `<i style="background:${color}${block ? ';height:10px' : ''}"></i>` : ''}${esc(text)}</span>`).join('')}</div>`;
/* The same numbers as a table, for screen readers and for anyone who prefers one. */
const numbers = (title, head, rows) =>
  `<details class="numbers"><summary>${esc(title)}</summary><div class="scroll"><table><thead><tr>${head.map((h) => `<th scope="col">${esc(h)}</th>`).join('')}</tr></thead><tbody>${rows.map(([first, ...rest]) => `<tr><th scope="row">${esc(first)}</th>${rest.map((x) => `<td>${esc(x)}</td>`).join('')}</tr>`).join('')}</tbody></table></div></details>`;
/* Monthly readings: dots, a 3-month median line and registry dates.
   series: [{n: name, v: value per month, c: colour}]
   o: label, axis (name and unit), d (decimals), u (unit after a value), first (month index), events, range [lo, hi], pick(month) on a click or arrow key */
function chart(host, series, o) {
  const first = o.first ?? 0,
    last = M.length - 1,
    all = o.range || series.flatMap((s) => s.v.slice(first)).filter((x) => x != null);
  if (!all.length) {
    host.innerHTML = '<p class="empty">No valid measurements here.</p>';
    return;
  }
  const ticks = roundTicks(Math.min(...all), Math.max(...all)),
    lo = ticks[0],
    hi = ticks.at(-1),
    marks = (o.events || []).filter((e) => M.indexOf(e.date.slice(0, 7)) >= first),
    value = (q, i) => `${series.length > 1 ? q.n + ' ' : ''}${q.v[i] == null ? 'no clear reading' : fixed(q.v[i], o.d) + (o.u || '')}`,
    say = (i) => `${mon(M[i])}: ${series.map((q) => value(q, i)).join(', ')}`,
    years = [...new Set(M.slice(first).map((m) => m.slice(0, 4)))];
  host.innerHTML = `${legend([...series.map((q) => [q.c, q.n]), ['', 'Dots are single months. The line is a 3-month median.']])}<div class="plot"></div><p class="meta ro"></p>${numbers(
    'Show as a table',
    ['Year', ...series.map((q) => `${q.n}, average`)],
    years.map((y) => [
      y,
      ...series.map((q) => {
        const a = mean(q.v.filter((_, i) => i >= first && M[i].startsWith(y)));
        return a == null ? 'No reading' : fixed(a, o.d) + (o.u || '');
      }),
    ]),
  )}`;
  const plot = host.querySelector('.plot'),
    ro = host.querySelector('.ro');
  let at = last;
  fitWidth(plot, (W) => {
    const focused = plot.contains(document.activeElement),
      H = W < 600 ? 250 : 300,
      L = 46,
      R = 8,
      T = 26 + marks.length * 16,
      B = 26,
      X = (i) => L + ((i - first) / (last - first)) * (W - L - R),
      Y = (v) => T + ((hi - v) / (hi - lo)) * (H - T - B),
      every = Math.ceil(46 / ((12 / (last - first)) * (W - L - R)));
    let s = yAxis(ticks, Y, L, W - R, o.axis);
    M.filter((m, i) => i >= first && m.endsWith('-01')).forEach((m, k) => {
      const x = X(M.indexOf(m));
      if (k % every === 0 && x < W - 26)
        s += `<text x="${x}" y="${H - 8}"${x > L + 14 ? ' text-anchor="middle"' : ''}>${m.slice(0, 4)}</text>`;
    });
    marks.forEach((e, k) => {
      const x = X(M.indexOf(e.date.slice(0, 7))),
        y = 28 + k * 16,
        left = x > W / 2;
      s += `<line x1="${x}" x2="${x}" y1="${y - 9}" y2="${H - B}" class="event"/><text x="${x + (left ? -5 : 5)}" y="${y}" text-anchor="${left ? 'end' : 'start'}" class="event">${esc(e.label)}</text>`;
    });
    for (const q of series) {
      q.v.forEach((v, i) => {
        if (v != null && i >= first) s += `<circle cx="${X(i).toFixed(1)}" cy="${Y(v).toFixed(1)}" r="2.2" fill="${q.c}" opacity=".35"/>`;
      });
      let d = '',
        pen = false;
      smooth(q.v).forEach((v, i) => {
        if (i < first) return;
        if (v != null) d += (pen ? 'L' : 'M') + X(i).toFixed(1) + ' ' + Y(v).toFixed(1);
        pen = v != null;
      });
      s += `<path d="${d}" fill="none" stroke="${q.c}" stroke-width="2.2" stroke-linejoin="round"/>`;
    }
    plot.innerHTML = `<svg class="chart" viewBox="0 0 ${W} ${H}" height="${H}" role="slider" tabindex="0" aria-label="${esc(o.label)}. Use the arrow keys to move by month." aria-valuemin="${first}" aria-valuemax="${last}">${s}<line class="cur" y1="${T}" y2="${H - B}"/></svg>`;
    const svg = plot.querySelector('svg'),
      cur = svg.querySelector('.cur');
    const show = (i) => {
      at = Math.max(first, Math.min(last, i));
      cur.setAttribute('x1', X(at));
      cur.setAttribute('x2', X(at));
      svg.setAttribute('aria-valuenow', at);
      svg.setAttribute('aria-valuetext', say(at));
      ro.textContent = say(at);
    };
    const pos = (e) => first + Math.round(((e.clientX - svg.getBoundingClientRect().left - L) / (W - L - R)) * (last - first));
    svg.onpointermove = (e) => show(pos(e));
    svg.onclick = (e) => {
      show(pos(e));
      o.pick?.(M[at]);
    };
    svg.onkeydown = (e) => {
      const to = { ArrowLeft: at - 1, ArrowDown: at - 1, ArrowRight: at + 1, ArrowUp: at + 1, Home: first, End: last }[e.key];
      if (to == null) return;
      e.preventDefault();
      show(to);
      o.pick?.(M[at]);
    };
    show(at);
    if (focused) svg.focus({ preventScroll: true });
  });
}
const sig = (id) => D.signals[id];
const col = (id, k, j) => (sig(id)?.[k] || []).map((x) => (x ? x[j] : null));
const events = (p) =>
  [
    p.start && { date: p.start, label: 'DLD start date' },
    p.completed ? { date: p.completed, label: 'DLD completion date' } : p.due && { date: p.due, label: 'DLD end date' },
  ].filter(Boolean);
/* The average of the first 12 months beside the average of the last 12. */
function delta(v, from = 0) {
  const i = v.findIndex((x, k) => x != null && k >= from);
  if (i < 0) return null;
  const a = mean(v.slice(i, i + 12)),
    z = v.findLastIndex((x) => x != null),
    b = mean(v.slice(Math.max(0, z - 11), z + 1));
  return a == null || b == null ? null : { a, b, from: M[i], d: b - a };
}
/* Radar change around finished projects of one community, lined up on their start dates. */
function aligned(h, a) {
  const ks = a.month,
    ticks = roundTicks(Math.min(...a.q1), Math.max(...a.q3)),
    lo = ticks[0],
    hi = ticks.at(-1),
    when = (k) => (k ? `${Math.abs(k / 12)} year${Math.abs(k) === 12 ? '' : 's'} ${k < 0 ? 'before' : 'after'} the start` : 'At the start');
  h.innerHTML = `${legend([
    ['#17695a', 'Middle project (median)'],
    ['#17695a44', 'Middle half of the projects', 1],
  ])}<div class="plot"></div>${numbers(
    'Show as a table',
    ['Time', 'Middle project', 'Middle half of the projects'],
    ks
      .map((k, i) => [k, `${signed(a.med[i], 1)} dB`, `${signed(a.q1[i], 1)} to ${signed(a.q3[i], 1)} dB`])
      .filter((r) => r[0] % 12 === 0)
      .map(([k, ...r]) => [when(k), ...r]),
  )}`;
  const plot = h.querySelector('.plot');
  fitWidth(plot, (W) => {
    const H = W < 600 ? 250 : 300,
      L = 46,
      R = 8,
      T = 28,
      B = 40,
      X = (k) => L + ((k - ks[0]) / (ks.at(-1) - ks[0])) * (W - L - R),
      Y = (v) => T + ((hi - v) / (hi - lo)) * (H - T - B),
      line = (v) => v.map((y, i) => (i ? 'L' : 'M') + X(ks[i]).toFixed(1) + ' ' + Y(y).toFixed(1)).join(''),
      back = a.q1
        .map((y, i) => 'L' + X(ks[i]).toFixed(1) + ' ' + Y(y).toFixed(1))
        .reverse()
        .join('');
    plot.innerHTML = `<svg class="chart still" viewBox="0 0 ${W} ${H}" height="${H}" role="img" aria-label="Radar change after the start date for ${a.n} finished projects. The table below has the values.">${yAxis(ticks, Y, L, W - R, 'Change in echo strength (dB)', signed)}${ks
      .filter((k) => k % 12 === 0)
      .map(
        (k) =>
          `<text x="${X(k)}" y="${H - 22}" text-anchor="${k === ks.at(-1) ? 'end' : 'middle'}">${k ? (k < 0 ? '−' : '') + Math.abs(k / 12) : 'Start'}</text>`,
      )
      .join(
        '',
      )}<text x="${(L + W - R) / 2}" y="${H - 5}" text-anchor="middle" class="axis">Years from the DLD start date</text><path d="${line(a.q3)}${back}Z" fill="#17695a" opacity=".16"/><path d="${line(a.med)}" fill="none" stroke="#17695a" stroke-width="2.6"/><line x1="${X(0)}" x2="${X(0)}" y1="${T}" y2="${H - B}" class="event"/></svg>`;
  });
}
function years(h, F) {
  const c = {};
  F.forEach((p) => {
    const d = p.completed || p.due;
    if (!d || (p.completed === '' && p.status === 'FINISHED')) return;
    const y = d.slice(0, 4);
    (c[y] ??= [0, 0])[p.status === 'FINISHED' ? 0 : 1]++;
  });
  const ys = Object.keys(c).sort();
  if (!ys.length) {
    h.innerHTML = '<p class="empty">No completion or end dates in these records.</p>';
    return;
  }
  const ticks = roundTicks(0, Math.max(2, ...ys.map((y) => c[y][0] + c[y][1])), 4),
    hi = ticks.at(-1);
  h.innerHTML = `${legend([
    ['#17695a', 'Finished', 1],
    ['#b0612a', 'Not finished, by DLD end date', 1],
  ])}<div class="plot"></div>${numbers(
    'Show as a table',
    ['Year', 'Finished', 'Not finished, by end date'],
    ys.map((y) => [y, ...c[y]]),
  )}`;
  const plot = h.querySelector('.plot');
  fitWidth(plot, (W) => {
    const H = 250,
      L = 32,
      T = 28,
      B = 26,
      w = (W - L) / ys.length,
      gap = Math.min(4, w * 0.15),
      Y = (v) => T + ((hi - v) / hi) * (H - T - B),
      every = Math.ceil(38 / w),
      bar = (x, from, to, color) =>
        to > from ? `<rect x="${x}" width="${w - 2 * gap}" y="${Y(to)}" height="${Y(from) - Y(to)}" fill="${color}"/>` : '';
    plot.innerHTML = `<svg class="chart still" viewBox="0 0 ${W} ${H}" height="${H}" role="img" aria-label="Number of projects by year. The table below has the values.">${yAxis(ticks, Y, L, W, 'Projects')}${ys
      .map((y, i) => {
        const [done, open] = c[y],
          x = L + i * w + gap;
        return `${bar(x, 0, done, '#17695a')}${bar(x, done, done + open, '#b0612a')}${i % every ? '' : `<text x="${L + i * w + w / 2}" y="${H - 8}" text-anchor="middle">${y}</text>`}`;
      })
      .join('')}</svg>`;
  });
}
