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
  const last = rows[0], place = project.match === 'good' ? '' : ' · approximate location';
  const stages = rows.map(r => r.stage).reverse(), done = stages.indexOf('visually complete');   // oldest first
  const backwards = done >= 0 && stages.includes('cleared ground', done);
  const warnings = [];
  if (project.status === 'FINISHED' && ['cleared ground', 'structure rising'].includes(last.stage)) {
    warnings.push(project.completed > last.photo_date ? 'DLD lists this project as finished, but the latest photo is from before its completion date.'
      : 'DLD lists this project as finished, but the model suggests an earlier stage. The suggested stage may be wrong.');
  }
  if (last.stage === 'visually complete') {
    // The 6 of 17 comes from the final test in README.md.
    warnings.push('This building may still be under construction. In our small test, 6 of the 17 photos the model called visually complete were labelled as still going up.');
    if (project.status === 'ACTIVE') warnings.push('DLD still lists this project as active.');
  }
  if (project.status === 'ACTIVE' && project.percent === 0 && ['structure rising', 'visually complete'].includes(last.stage)) warnings.push('DLD reports 0% progress. The signals may come from a neighbouring building.');
  if (backwards) warnings.push('The suggested stages go backwards, so at least one of them may be wrong.');
  // An active project should not open with the word complete, so the disagreement comes first.
  const clash = last.stage === 'visually complete' && project.status === 'ACTIVE';
  box.innerHTML = `<p><b>${clash ? 'The model and DLD disagree' : name(last)}</b>${clash ? ' · model says ' + tools.esc(last.stage) : ''} · provisional · photo date ${when(last)} · confidence ${score(last)}${place}</p>
    ${warnings.map(w => `<p style="margin-top:8px">${w}</p>`).join('')}
    <p style="margin-top:8px">${why(last)}</p>
    ${place ? '<p style="margin-top:8px">The location of this project is approximate, so the signals may come from a neighbouring site.</p>' : ''}
    <p style="margin-top:8px">This model often misses buildings that are still going up.</p>
    ${rows.length > 1 ? `<details style="margin-top:10px"><summary>Earlier photo dates</summary><table><thead><tr><th scope="col">Photo date</th><th scope="col">Stage (provisional)</th><th scope="col">Confidence</th></tr></thead><tbody>${rows.slice(1).map(r => `<tr><td>${when(r)}</td><td>${name(r)}</td><td>${score(r)}</td></tr>`).join('')}</tbody></table></details>` : ''}
    <p class="muted" style="margin-top:10px">A model suggests this from monthly radar and optical signals up to the photo date. The signals come from a circle around the project point, not the outline. Confidence is the model's own score from 0 to 1, not a proven chance of being right. It describes what may be visible from above. It is not official progress and does not show that work has started, finished or been approved.</p>`;
});
