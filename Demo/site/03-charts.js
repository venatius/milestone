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
