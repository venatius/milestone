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
function chart(host, series, o) {
  const W = 1000,
    H = o.h || 270,
    L = 52,
    R = 14,
    T = 26,
    B = 30,
    first = o.first ?? 0,
    last = M.length - 1;
  const all = series.flatMap((s) => s.v.slice(first)).filter((x) => x != null);
  if (!all.length) {
    host.innerHTML = '<p class="empty">No valid measurements here.</p>';
    return;
  }
  let lo = Math.min(...all),
    hi = Math.max(...all);
  const pad = (hi - lo) * 0.1 || 1;
  lo -= pad;
  hi += pad;
  const X = (i) => L + ((i - first) / (last - first)) * (W - L - R),
    Y = (v) => T + ((hi - v) / (hi - lo)) * (H - T - B);
  let s = '';
  for (let k = 0; k < 5; k++) {
    const v = lo + ((hi - lo) * k) / 4;
    s += `<line x1="${L}" x2="${W - R}" y1="${Y(v)}" y2="${Y(v)}" stroke="#e9e1d1"/><text x="${L - 8}" y="${Y(v) + 4}" text-anchor="end">${v.toFixed(o.d)}</text>`;
  }
  M.forEach((m, i) => {
    if (i >= first && m.endsWith('-01')) s += `<text x="${X(i)}" y="${H - 9}">${m.slice(0, 4)}</text>`;
  });
  for (const e of o.events || []) {
    const i = M.indexOf(e.date.slice(0, 7));
    if (i >= first) {
      const right = X(i) > W - 190;
      s += `<line x1="${X(i)}" x2="${X(i)}" y1="${T - 8}" y2="${H - B}" stroke="#7a2e00" stroke-dasharray="5 4"/><text x="${X(i) + (right ? -5 : 5)}" y="${e.low ? T + 10 : T - 10}" text-anchor="${right ? 'end' : 'start'}" style="fill:#7a2e00">${esc(e.label)}</text>`;
    }
  }
  for (const q of series) {
    q.v.forEach((v, i) => {
      if (v != null && i >= first) s += `<circle cx="${X(i)}" cy="${Y(v)}" r="2.4" fill="${q.c}" opacity=".32"/>`;
    });
    let d = '',
      pen = 0;
    smooth(q.v).forEach((v, i) => {
      if (i < first) return;
      if (v == null) {
        pen = 0;
        return;
      }
      d += (pen ? 'L' : 'M') + X(i).toFixed(1) + ' ' + Y(v).toFixed(1);
      pen = 1;
    });
    s += `<path d="${d}" fill="none" stroke="${q.c}" stroke-width="2.4" stroke-linejoin="round"/>`;
  }
  host.innerHTML = `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" tabindex="0" aria-label="${esc(o.label)}">${s}<line class="cur" y1="${T}" y2="${H - B}" stroke="#1c2b27"/></svg><p class="meta ro" aria-live="polite"></p>`;
  const svg = host.firstChild,
    cur = svg.querySelector('.cur'),
    ro = host.lastChild;
  let at = last;
  const show = (i) => {
    at = Math.max(first, Math.min(last, i));
    cur.setAttribute('x1', X(at));
    cur.setAttribute('x2', X(at));
    ro.textContent =
      `${mon(M[at])}: ` +
      series.map((q) => `${q.n} ${q.v[at] == null ? 'no clear scene' : q.v[at].toFixed(o.d + 1) + (o.u || '')}`).join(' · ');
  };
  const pos = (e) => {
    const r = svg.getBoundingClientRect();
    return first + Math.round(((((e.clientX - r.left) / r.width) * W - L) / (W - L - R)) * (last - first));
  };
  svg.onpointermove = (e) => show(pos(e));
  svg.onclick = (e) => {
    show(pos(e));
    o.pick?.(M[at]);
  };
  svg.onkeydown = (e) => {
    const k = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
    if (k) {
      e.preventDefault();
      show(at + k);
      o.pick?.(M[at]);
    }
  };
  show(last);
}
const sig = (id) => D.signals[id];
const col = (id, k, j) => (sig(id)?.[k] || []).map((x) => (x ? x[j] : null));
const events = (p) =>
  [
    p.start && { date: p.start, label: 'Registry start' },
    p.completed
      ? { date: p.completed, label: 'Registry completion', low: 1 }
      : p.due && p.due < '2027' && { date: p.due, label: 'Registry end date', low: 1 },
  ].filter(Boolean);
function delta(v, from = 0) {
  const i = v.findIndex((x, k) => x != null && k >= from);
  if (i < 0) return null;
  const a = mean(v.slice(i, i + 12)),
    z = v.findLastIndex((x) => x != null),
    b = mean(v.slice(Math.max(0, z - 11), z + 1));
  return a == null || b == null ? null : { a, b, from: M[i], d: b - a };
}
function aligned(h, a) {
  const W = 1000,
    H = 280,
    L = 52,
    T = 16,
    B = 34,
    ks = a.month,
    lo = Math.min(...a.q1) - 0.5,
    hi = Math.max(...a.q3) + 0.5,
    X = (k) => L + ((k - ks[0]) / (ks.at(-1) - ks[0])) * (W - L - 14),
    Y = (v) => T + ((hi - v) / (hi - lo)) * (H - T - B);
  let s = '';
  for (let v = Math.ceil(lo / 2) * 2; v <= hi; v += 2)
    s += `<line x1="${L}" x2="${W - 14}" y1="${Y(v)}" y2="${Y(v)}" stroke="${v ? '#e9e1d1' : '#8b978f'}"/><text x="${L - 8}" y="${Y(v) + 4}" text-anchor="end">${v > 0 ? '+' : ''}${v}</text>`;
  ks.forEach((k) => {
    if (k % 12 === 0) s += `<text x="${X(k)}" y="${H - 10}" text-anchor="middle">${k ? (k > 0 ? '+' : '') + k / 12 + 'y' : 'start'}</text>`;
  });
  const line = (v) => v.map((y, i) => (i ? 'L' : 'M') + X(ks[i]).toFixed(1) + ' ' + Y(y).toFixed(1)).join('');
  s += `<path d="${line(a.q3)}${a.q1
    .map((y, i) => [X(ks[i]), Y(y)])
    .reverse()
    .map((p) => 'L' + p.join(' '))
    .join(
      '',
    )}Z" fill="#17695a" opacity=".16"/><path d="${line(a.med)}" fill="none" stroke="#17695a" stroke-width="3"/><line x1="${X(0)}" x2="${X(0)}" y1="${T}" y2="${H - B}" stroke="#7a2e00" stroke-dasharray="5 4"/>`;
  h.innerHTML = `<div class="legend"><span><i style="background:#17695a"></i>Middle project (median), dB</span><span><i style="background:#17695a44;height:10px"></i>Middle half of projects</span></div><svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Median radar change after registry start">${s}</svg>`;
}
function years(h, F) {
  const c = {};
  F.forEach((p) => {
    const d = p.completed || p.due;
    if (!d || (p.completed === '' && p.status === 'FINISHED')) return;
    const y = d.slice(0, 4);
    (c[y] ??= [0, 0])[p.status === 'FINISHED' ? 0 : 1]++;
  });
  const ys = Object.keys(c).sort(),
    mx = Math.max(...ys.map((y) => c[y][0] + c[y][1])),
    w = 560 / ys.length;
  h.innerHTML = `<div class="legend"><span><i style="background:#17695a;height:10px"></i>Completed</span><span><i style="background:#e0b070;height:10px"></i>Registry end date</span></div><svg class="chart" viewBox="0 0 560 250" role="img" aria-label="Projects by completion year">${ys
    .map((y, i) => {
      const [a, b] = c[y],
        u = 190 / mx;
      return `<rect x="${i * w + 4}" width="${w - 8}" y="${215 - a * u}" height="${a * u}" fill="#17695a"/><rect x="${i * w + 4}" width="${w - 8}" y="${213 - (a + b) * u}" height="${Math.max(0, b * u)}" fill="#e0b070"/><text x="${i * w + w / 2}" y="${207 - (a + b) * u}" text-anchor="middle">${a + b}</text><text x="${i * w + w / 2}" y="234" text-anchor="middle">${"'" + y.slice(2)}</text>`;
    })
    .join('')}</svg>`;
}
