/* ---- timeline of Sentinel-2 frames ---- */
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
    host.innerHTML = `${w ? `<div class="chips" role="group" aria-label="Image type" style="margin-bottom:12px"><button class="chip" data-s="0" aria-pressed="${!sharp}">Every month</button><button class="chip" data-s="1" aria-pressed="${sharp}">Sharp photos</button></div>` : ''}<div class="photo" style="--ar:${s.width}/${s.height}"><span class="stamp"></span></div><div class="row" style="margin-top:12px;flex-wrap:nowrap"><button class="btn" data-p aria-pressed="false">Play</button><input type="range" min="0" max="${n - 1}" value="${n - 1}" aria-label="${esc(title)} date"></div><p class="meta" style="margin-top:8px"></p>`;
    const ph = host.querySelector('.photo'),
      rg = host.querySelector('input'),
      st = ph.firstChild,
      note = host.querySelector('p.meta');
    note.textContent = sharp
      ? `${n} dated captures, ${day(s.dates[0].date)} to ${day(s.dates.at(-1).date)}. Published by Esri World Imagery Wayback, from Vantor (formerly Maxar and DigitalGlobe).`
      : `${n} Sentinel-2 scenes, ${day(s.dates[0])} to ${day(s.dates.at(-1))}. Each pixel is 10 m, so buildings look blurry.${w ? ` Sharp photos has ${w.dates.length} closer dates.` : ''} Cloudy months are left out. Contains modified Copernicus Sentinel data.`;
    const show = (i) => {
      rg.value = i;
      if (sharp) {
        ph.style.background = `url('${IMG}${s.dates[i].file}') center/cover`;
        st.textContent = day(s.dates[i].date) + (s.dates[i].also?.length ? `, parts taken ${s.dates[i].also.map(day).join(' and ')}` : '');
      } else {
        ph.style.cssText = `--ar:${s.width}/${s.height};` + sheet({ file: s.file, columns: s.columns, count: n }, i);
        st.textContent = day(s.dates[i]);
      }
    };
    const stop = player(host.querySelector('[data-p]'), rg, n, show, sharp ? 900 : 220);
    if (sharp)
      host.querySelector('[data-p]').addEventListener(
        'click',
        () =>
          s.dates.forEach((d) => {
            new Image().src = IMG + d.file;
          }),
        { once: true },
      );
    rg.oninput = () => {
      stop();
      show(+rg.value);
    };
    const c = host.querySelector('.chips');
    if (c)
      c.onclick = (e) => {
        const b = e.target.closest('[data-s]');
        if (b) {
          stop();
          sharp = b.dataset.s === '1';
          paint();
        }
      };
    show(n - 1);
  };
  paint();
}
