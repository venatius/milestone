// Draws this feature on one project page.
//   box      the empty place on the page to fill
//   records  this feature's records for the project (always at least one)
//   project  the DLD record: number, name, status, start, due, floors, point and more
//   tools    esc() makes text safe to show, day() writes a date, num() writes a number
milestone.show('example', (box, records, project, tools) => {
  const r = records[0];
  box.innerHTML = r.planned_days == null
    ? '<p>DLD does not give both dates for this project.</p>'
    : `<p>Planned to take <b>${tools.num(r.planned_days)} days</b>, from ${tools.day(r.start)} to ${tools.day(r.due)}.</p>`;
});
