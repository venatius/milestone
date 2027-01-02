/* ---- dated images ---- */
/* A Play button that steps a range slider. Returns a function that stops it. */
function player(b, range, count, step, ms) {
  let t = 0;
  const stop = () => {
    clearInterval(t);
    t = 0;
    b.textContent = 'Play';
    b.setAttribute('aria-pressed', false);
  };
  b.onclick = () => {
    if (t) return stop();
    b.textContent = 'Pause';
    b.setAttribute('aria-pressed', true);
    if (+range.value === count - 1) step(+range.min);
    t = setInterval(() => {
      if (!b.isConnected) return clearInterval(t);
      const n = +range.value + 1;
      if (n >= count) return stop();
      step(n);
    }, ms);
  };
  return stop;
}
/* Timeline of one place, from Sentinel-2 frames or the sharp Esri photos. */
function growth(host, box, title) {
  const m = D.frames[box],
    w = D.wide[box];
  if (!m) {
    host.innerHTML = '';
    return;
  }
  let sharp = false;
  const paint = () => {
    const s = sharp ? w : m,
      n = s.dates.length;
    host.innerHTML = `${w ? `<div class="chips switch" role="group" aria-label="Image type"><button class="chip" data-s="0" aria-pressed="${!sharp}">Every month</button><button class="chip" data-s="1" aria-pressed="${sharp}">Sharp photos</button></div>` : ''}<div class="photo" role="img" style="--ar:${s.width}/${s.height}"><span class="stamp" aria-hidden="true"></span></div><div class="row playbar"><button class="btn" data-p aria-pressed="false">Play</button><input type="range" min="0" max="${n - 1}" value="${n - 1}" aria-label="Date of the image of ${esc(title)}"></div><p class="meta note-s"></p>`;
    const ph = host.querySelector('.photo'),
      rg = host.querySelector('input'),
      st = ph.querySelector('.stamp');
    host.querySelector('.note-s').textContent = sharp
      ? `${n} dated photos, ${day(s.dates[0].date)} to ${day(s.dates.at(-1).date)}. Published by Esri World Imagery Wayback, from Vantor (formerly Maxar and DigitalGlobe).`
      : `${n} Sentinel-2 images, ${day(s.dates[0])} to ${day(s.dates.at(-1))}. Each pixel is 10 m, so buildings look blurry.${w ? ` "Sharp photos" has ${w.dates.length} closer dates.` : ''} Cloudy months are left out. Contains modified Copernicus Sentinel data.`;
    const show = (i) => {
      const d = s.dates[i],
        text = sharp ? day(d.date) + (d.also?.length ? `, parts taken ${d.also.map(day).join(' and ')}` : '') : day(d);
      rg.value = i;
      rg.setAttribute('aria-valuetext', text);
      ph.setAttribute('aria-label', `${title}, satellite image of ${text}`);
      st.textContent = text;
      if (sharp) ph.style.background = `url('${IMG}${d.file}') center/cover`;
      else ph.style.cssText = `--ar:${s.width}/${s.height};` + sheet({ file: s.file, columns: s.columns, count: n }, i);
    };
    const play = host.querySelector('[data-p]'),
      stop = player(play, rg, n, show, sharp ? 900 : 220);
    if (sharp) play.addEventListener('click', () => s.dates.forEach((d) => (new Image().src = IMG + d.file)), { once: true });
    rg.oninput = () => {
      stop();
      show(+rg.value);
    };
    const c = host.querySelector('.chips');
    if (c)
      c.onclick = (e) => {
        const b = e.target.closest('[data-s]');
        if (!b) return;
        stop();
        sharp = b.dataset.s === '1';
        paint();
        host.querySelector(`[data-s="${+sharp}"]`).focus();
      };
    show(n - 1);
  };
  paint();
}
/* The photos of one project: two dates side by side, or one date at a time. Returns a function that shows the photo closest before a month. */
function viewer(host, p) {
  const s = p.frames,
    n = s.dates.length,
    before = Math.max(
      0,
      Math.min(
        s.dates.findLastIndex((d) => d.date < p.start),
        n - 2,
      ),
    ),
    link = (k, text, cls = '') => `<a${cls} href="${esc(s.dates[k].url)}" target="_blank" rel="noopener">${text}</a>`;
  if (!PHOTOS) {
    host.innerHTML = `<p class="muted">This copy does not include the photo files, because Esri's terms do not let us share them. Each date opens on Esri's own site.</p><div class="row photobar">${link(before, 'Earlier photo: ' + day(s.dates[before].date), ' class="btn alt"')}${link(n - 1, 'Latest photo: ' + day(s.dates[n - 1].date), ' class="btn alt"')}</div><details class="numbers"><summary>All ${n} photo dates</summary><ul class="links">${s.dates.map((d, k) => `<li>${link(k, day(d.date))} <span class="muted">${esc(d.satellite || d.provider || '')}</span></li>`).join('')}</ul></details>`;
    return null;
  }
  let at = [before, n - 1],
    pair = true,
    near = !!s.close,
    stop = () => {};
  host.innerHTML = `<div class="row photobar"><div class="chips switch" role="group" aria-label="Photos to show"><button class="chip" data-pair="1">Two dates</button><button class="chip" data-pair="0">One date</button></div><div class="chips switch" role="group" aria-label="Zoom">${s.close ? '<button class="chip" data-near="1">Close up</button>' : ''}<button class="chip" data-near="0">Wider view</button></div></div><div data-photos></div><p class="meta note-s"></p>`;
  const box = host.querySelector('[data-photos]');
  const draw = () => {
    const v = near ? s.close : s;
    box.querySelectorAll('figure').forEach((f) => {
      const k = at[+f.dataset.side],
        d = s.dates[k],
        ph = f.querySelector('.photo');
      ph.style.cssText = sheet({ file: v.file, columns: s.columns, count: n }, k);
      ph.setAttribute('aria-label', `${p.name}, satellite photo of ${day(d.date)}, ${v.span} m across`);
      f.querySelector('.stamp').textContent = day(d.date);
      f.querySelector('.target').style.width = `${((2 * p.radius) / v.span) * 100}%`;
      f.querySelector('figcaption').innerHTML =
        `${esc(d.satellite || d.provider || 'Satellite not listed')}${near && !s.close.sharp[k] ? ', softer image' : ''} · ${link(k, 'Open on Esri Wayback')}`;
      const pick = f.querySelector('select');
      if (pick) pick.value = k;
    });
    host.querySelectorAll('[data-pair]').forEach((b) => b.setAttribute('aria-pressed', (b.dataset.pair === '1') === pair));
    host.querySelectorAll('[data-near]').forEach((b) => b.setAttribute('aria-pressed', (b.dataset.near === '1') === near));
    if (!pair) {
      const range = box.querySelector('input');
      range.value = at[1];
      range.setAttribute('aria-valuetext', day(s.dates[at[1]].date));
      const strip = box.querySelector('.dates');
      strip.querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', +b.dataset.k === at[1]));
      const on = strip.children[at[1]];
      strip.scrollLeft = on.offsetLeft - strip.offsetLeft - strip.clientWidth / 2 + on.offsetWidth / 2;
    }
    host.querySelector('.note-s').textContent =
      `${v.span} m across. The yellow ring marks the measured area, not a plot boundary. Published by Esri World Imagery Wayback, from Vantor (formerly Maxar and DigitalGlobe).`;
  };
  /* Shows photo k on one side. In a pair, the earlier photo stays before the later one. */
  const go = (k, side = 1) => {
    at[side] = k;
    if (pair && at[0] >= at[1]) {
      if (side) at[0] = Math.max(0, k - 1);
      else at[1] = Math.min(n - 1, k + 1);
      if (at[0] === at[1]) at = [at[0] ? n - 2 : 0, at[0] ? n - 1 : 1];
    }
    draw();
  };
  const build = () => {
    stop();
    const figure = (side, name) =>
      `<figure data-side="${side}">${name ? `<label>${name}<select class="field">${s.dates.map((d, k) => `<option value="${k}">${day(d.date)}</option>`).join('')}</select></label>` : ''}<div class="photo" role="img"><span class="stamp" aria-hidden="true"></span><i class="target"></i></div><figcaption class="meta"></figcaption></figure>`;
    box.innerHTML = pair
      ? `<div class="photo-pair">${figure(0, 'Earlier photo')}${figure(1, 'Later photo')}</div>`
      : `<div class="photo-one">${figure(1)}<div class="row playbar"><button class="btn" data-p aria-pressed="false">Play</button><input type="range" min="0" max="${n - 1}" aria-label="Photo date"></div></div><div class="dates" role="group" aria-label="Photo date">${s.dates.map((d, k) => `<button data-k="${k}">${day(d.date)}</button>`).join('')}</div>`;
    box.querySelectorAll('select').forEach((x) => (x.onchange = () => go(+x.value, +x.closest('figure').dataset.side)));
    if (!pair) {
      const range = box.querySelector('input');
      stop = player(box.querySelector('[data-p]'), range, n, go, 900);
      range.oninput = () => {
        stop();
        go(+range.value);
      };
      box.querySelector('.dates').onclick = (e) => {
        const b = e.target.closest('button');
        if (!b) return;
        stop();
        go(+b.dataset.k);
      };
    }
    if (pair) go(at[1]);
    else draw();
  };
  host.querySelector('.photobar').onclick = (e) => {
    const b = e.target.closest('button');
    if (!b) return;
    if (b.dataset.near) {
      near = b.dataset.near === '1';
      draw();
    } else {
      pair = b.dataset.pair === '1';
      build();
    }
  };
  build();
  return (month) => {
    stop();
    go(
      Math.max(
        0,
        s.dates.findLastIndex((d) => d.date <= month + '-31'),
      ),
    );
  };
}
