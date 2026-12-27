// The visible construction stage on a project page. The names and definitions repeat settings.py, and a test checks that they match.
const STAGES = {
  'cleared ground': 'open ground, no structure visible',
  'structure rising': 'foundations or an unfinished building visible',
  'visually complete': 'finished roof and outside, no visible work',
  'unsure': 'blurred, hidden or between stages',
};
milestone.show('stages', (box, records, project, tools) => {
  const rows = [...records].sort((a, b) => (b.photo_date || '').localeCompare(a.photo_date || ''));
  const when = r => r.photo_date ? tools.day(r.photo_date) : 'Photo date unknown';
  const name = r => r.stage == null ? 'Not enough data' : r.stage === 'unsure' ? 'Unsure' : tools.esc(r.stage[0].toUpperCase() + r.stage.slice(1));
  const why = r => r.stage == null ? 'There is too little satellite data before this photo to suggest a stage.' : r.stage === 'unsure' ? 'The satellite signals do not point clearly to one stage.' : `This means: ${tools.esc(STAGES[r.stage] || 'no definition')}.`;
  const score = r => r.confidence == null ? 'none' : Number(r.confidence).toFixed(2);
  const last = rows[0];
  box.innerHTML = `<p><b>${name(last)}</b> · provisional · photo date ${when(last)} · confidence ${score(last)}</p>
    <p style="margin-top:8px">${why(last)}</p>
    ${rows.length > 1 ? `<details style="margin-top:10px"><summary>Earlier photo dates</summary><table><thead><tr><th scope="col">Photo date</th><th scope="col">Stage (provisional)</th><th scope="col">Confidence</th></tr></thead><tbody>${rows.slice(1).map(r => `<tr><td>${when(r)}</td><td>${name(r)}</td><td>${score(r)}</td></tr>`).join('')}</tbody></table></details>` : ''}
    <p class="muted" style="margin-top:10px">A model suggests this from monthly radar and optical signals up to the photo date. The signals come from a circle around the project point, not the outline. Confidence is the model's own score from 0 to 1, not a proven chance of being right. This is a visible stage only, not official progress.</p>`;
});
