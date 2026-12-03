/* Recorded evidence viewer. This file executes no mission or battery model. */
'use strict';
(() => {
  const $ = id => document.getElementById(id);
  const SOURCE = '../../results/pi-wake-battery/viewer-data.json';
  const NS = 'http://www.w3.org/2000/svg';
  const format = (value, digits = 1) => Number.isFinite(value) ? value.toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits }) : '—';
  const human = value => String(value ?? 'not recorded').replace(/[_-]/g, ' ');
  const describe = value => typeof value === 'object' && value !== null ? JSON.stringify(value) : String(value ?? 'not recorded');
  const elapsed = seconds => {
    if (!Number.isFinite(seconds)) return '—';
    const days = Math.floor(seconds / 86400);
    return `${days ? `${days}d ` : ''}${format((seconds % 86400) / 3600, 2)}h`;
  };
  const residual = value => Number.isFinite(value) && value !== 0 && Math.abs(value) < .00001 ? value.toExponential(2) : format(value, 6);
  const phases = { off: '#d5dece', isolated: '#d5dece', boot: '#d7ac5f', booting: '#d7ac5f', run: '#55805a', work: '#55805a', shutdown: '#b97b65' };
  const filterSpec = [['pack-filter', 'pack_id', 'All packs'], ['policy-filter', 'policy', 'All policies'], ['course-filter', 'course', 'All courses'], ['initial-filter', 'initial_mode', 'All initial modes'], ['environment-filter', 'environment', 'All environments']];
  let data, cohort = [], selected, trace = [], sampleIndex = 0, charts = [], playing = false, animation, previousFrame = 0, replayTime = 0;
  const element = (tag, text, cls) => { const node = document.createElement(tag); if (text !== undefined) node.textContent = text; if (cls) node.className = cls; return node; };
  const svg = (tag, attributes = {}, text) => {
    const node = document.createElementNS(NS, tag);
    Object.entries(attributes).forEach(([key, value]) => node.setAttribute(key, value));
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const packFor = item => (data.batteries || []).find(pack => pack.id === item.pack_id) || {};
  const caseName = item => item.label || `${item.pack_id} · ${human(item.policy)} · ${human(item.course)} · ${human(item.initial_mode)} · ${human(item.environment)}`;
  const limit = values => { let max = 0; for (const value of values) if (Number.isFinite(value)) max = Math.max(max, value); return max > 0 ? max * 1.08 : 1; };
  function makeChart(id, series, leftUnit, rightUnit) {
    const root = $(id); root.querySelectorAll(':scope > g').forEach(node => node.remove());
    const group = svg('g'); root.append(group);
    const width = 1000, height = id === 'energy-chart' ? 260 : 250, left = 60, right = 63, top = 24, bottom = 43;
    const first = trace[0].t_s, last = trace[trace.length - 1].t_s;
    const scales = [0, 1].map(axis => limit(series.filter(item => item.axis === axis).flatMap(item => trace.map(item.value))));
    const x = value => left + (value - first) / Math.max(1, last - first) * (width - left - right);
    const y = (value, axis) => height - bottom - value / scales[axis] * (height - top - bottom);
    const days = last > 96 * 3600;
    for (let tick = 0; tick <= 4; tick++) {
      const fraction = tick / 4, yy = top + fraction * (height - bottom - top), tt = first + fraction * (last - first);
      group.append(svg('line', { x1: left, x2: width - right, y1: yy, y2: yy, class: 'grid' }));
      group.append(svg('text', { x: left - 9, y: yy + 4, 'text-anchor': 'end' }, format(scales[0] * (1 - fraction), 1)));
      group.append(svg('text', { x: width - right + 10, y: yy + 4 }, format(scales[1] * (1 - fraction), 1)));
      group.append(svg('text', { x: x(tt), y: height - 22, 'text-anchor': 'middle' }, format(tt / (days ? 86400 : 3600), 1)));
    }
    group.append(svg('text', { x: left, y: 12 }, leftUnit));
    group.append(svg('text', { x: width - right + 8, y: 12 }, rightUnit));
    group.append(svg('text', { x: width / 2, y: height - 3, 'text-anchor': 'middle' }, `Elapsed time · ${days ? 'days' : 'hours'}`));
    series.forEach(item => {
      let path = '', connected = false;
      trace.forEach(row => {
        const value = item.value(row);
        if (!Number.isFinite(value)) { connected = false; return; }
        path += `${connected ? 'L' : 'M'}${x(row.t_s).toFixed(2)},${y(value, item.axis).toFixed(2)} `;
        connected = true;
      });
      group.append(svg('path', { d: path, fill: 'none', stroke: item.color, 'stroke-width': 2, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }));
    });
    const cursor = svg('line', { y1: top, y2: height - bottom, class: 'cursor' }); group.append(cursor);
    const dots = series.map(item => { const dot = svg('circle', { r: 3.5, fill: item.color, stroke: '#fffef8', 'stroke-width': 1.5 }); group.append(dot); return dot; });
    return row => {
      cursor.setAttribute('x1', x(row.t_s)); cursor.setAttribute('x2', x(row.t_s));
      series.forEach((item, index) => { const value = item.value(row); dots[index].style.display = Number.isFinite(value) ? '' : 'none'; if (Number.isFinite(value)) { dots[index].setAttribute('cx', x(row.t_s)); dots[index].setAttribute('cy', y(value, item.axis)); } });
    };
  }
  function phaseChart() {
    const root = $('phase-chart'); root.querySelectorAll(':scope > g').forEach(node => node.remove());
    const group = svg('g'); root.append(group);
    const first = trace[0].t_s, last = trace[trace.length - 1].t_s, span = Math.max(1, last - first);
    const x = time => 60 + (time - first) / span * 877;
    trace.forEach((row, index) => {
      const next = trace[Math.min(index + 1, trace.length - 1)], color = phases[row.pi_phase] || '#afb8b0';
      const rect = svg('rect', { x: x(row.t_s), y: 21, width: Math.max(.1, x(next.t_s) - x(row.t_s)), height: 31, fill: color });
      rect.append(svg('title', {}, `${elapsed(row.t_s)} · ${human(row.pi_phase)}`)); group.append(rect);
    });
    for (let tick = 0; tick <= 4; tick++) { const time = first + tick / 4 * span; group.append(svg('text', { x: x(time), y: 80, 'text-anchor': 'middle' }, elapsed(time))); }
    const cursor = svg('line', { y1: 12, y2: 61, class: 'cursor' }); group.append(cursor);
    return row => { cursor.setAttribute('x1', x(row.t_s)); cursor.setAttribute('x2', x(row.t_s)); };
  }
  function stop() { playing = false; cancelAnimationFrame(animation); $('play').textContent = 'Play replay'; $('play').setAttribute('aria-pressed', 'false'); }
  function nearest(time) {
    let lo = 0, hi = trace.length - 1;
    while (lo < hi) { const middle = Math.floor((lo + hi) / 2); if (trace[middle].t_s < time) lo = middle + 1; else hi = middle; }
    return lo > 0 && Math.abs(trace[lo - 1].t_s - time) < Math.abs(trace[lo].t_s - time) ? lo - 1 : lo;
  }
  function updateSample(index) {
    sampleIndex = Math.max(0, Math.min(trace.length - 1, index));
    const row = trace[sampleIndex]; if (!row) return;
    $('time').value = row.t_s; $('elapsed').textContent = elapsed(row.t_s);
    $('time').setAttribute('aria-valuetext', `${elapsed(row.t_s)}, Pi ${human(row.pi_phase)}, ${format(row.tasks_completed, 0)} useful tasks completed, battery ${format(row.battery_wh)} watt-hours`);
    const values = [['Stored battery', `${format(row.battery_wh, 2)} Wh`], ['Distance', `${format(row.distance_m, 1)} m`], ['Pi phase', human(row.pi_phase)], ['Useful tasks completed', format(row.tasks_completed, 0)]];
    $('current').replaceChildren(...values.map(([label, value]) => { const node = element('div'); node.append(element('span', label), element('strong', value)); return node; }));
    $('state').textContent = `Recorded state: ${human(row.state)} · elevation gained ${format(row.elevation_gain_m, 1)} m · solar ${format(row.solar_w, 2)} W · requested bus load ${format(row.load_w, 2)} W. Requested power is distinct from delivered load energy.`;
    charts.forEach(update => update(row));
    document.querySelectorAll('#events tr[data-time]').forEach(rowNode => rowNode.classList.toggle('past', Number(rowNode.dataset.time) <= row.t_s));
  }
  function animate(now) {
    if (!playing) return;
    replayTime += Math.min(250, now - previousFrame) / 1000 * (trace[trace.length - 1].t_s - trace[0].t_s) / 60 * Number($('speed').value);
    previousFrame = now; updateSample(nearest(replayTime));
    if (replayTime >= trace[trace.length - 1].t_s) { updateSample(trace.length - 1); stop(); return; }
    animation = requestAnimationFrame(animate);
  }
  function renderSummary() {
    const s = selected.summary || {}, pack = packFor(selected);
    const metrics = [
      ['Distance / ascent', `${format(s.distance_m, 1)} m / ${format(s.elevation_gain_m, 1)} m`, s.route_complete ? `Recorded course complete in ${format(s.completion_h, 2)} h` : `Course incomplete${s.failure_reason ? `: ${human(s.failure_reason)}` : ''}`],
      ['Tasks completed / requested', `${format(s.tasks_completed, 0)} / ${format(s.tasks_requested, 0)}`, `On time ${format(s.tasks_on_time, 0)} · deferred ${format(s.tasks_deferred, 0)} · missed ${format(s.tasks_missed, 0)} · failed ${format(s.tasks_failed, 0)}`],
      ['On-time service', `${format(s.service_fraction * 100, 1)}%`, `Service target ${format(data.service_requirements?.minimum_fraction * 100, 0)}% · model selection gate ${typeof s.selection_gate_met === 'boolean' ? (s.selection_gate_met ? 'met' : 'unmet') : 'not recorded'}; not hardware acceptance`],
      ['Initial stored energy', `${format(s.initial_wh, 3)} Wh`, `Initial mode: ${human(selected.initial_mode)}`],
      ['Final battery', `${format(s.final_battery_wh, 3)} Wh`, `Pack usable capacity ${format(pack.usable_wh, 2)} Wh`],
      ['Solar harvested', `${format(s.solar_wh, 2)} Wh`, 'Integrated modeled solar input'],
      ['Delivered load', `${format(s.load_wh, 2)} Wh`, 'Delivered energy; not the integral of sparse power samples'],
      ['Controller powered time', `${format(s.controller_hours, 2)} h`, 'Powered availability does not guarantee valid GNSS'],
      ['Controller awake', `${format(s.controller_awake_hours, 2)} h`, 'Separate from Pi boot / work / shutdown time'],
      ['Wait / longest wait', `${format(s.wait_hours, 2)} / ${format(s.max_wait_hours, 2)} h`, `Waits of 48–72 h: ${format(s.waits_48_72h, 0)}. Waiting retains costs.`],
      ['Initial / solar energy used', `${format(s.initial_energy_consumed_wh, 2)} / ${format(s.solar_energy_consumed_wh, 2)} Wh`, 'Recorded attribution; inspect model convention'],
      ['Losses / spill', `${format(s.loss_wh, 2)} / ${format(s.spill_wh, 2)} Wh`, `Unserved load ${format(s.unserved_wh, 4)} Wh`],
      ['Energy residual', `${residual(s.energy_residual_wh)} Wh`, 'Numerical ledger consistency, not physical calibration']
    ];
    $('summary').replaceChildren(...metrics.map(([label, value, note]) => { const node = element('div', undefined, 'metric'); node.append(element('div', label, 'label'), element('div', value, 'value'), element('div', note, 'note')); return node; }));
    const ph = s.phase_hours || {};
    $('phases').textContent = `Exact Pi phase hours: boot ${format(ph.boot, 3)} · run ${format(ph.run, 3)} · shutdown ${format(ph.shutdown, 3)} · off ${format(ph.off, 3)}. Pi off periods may occur while the controller is awake.`;
    $('extra-summary').replaceChildren(record(s, 'All recorded selected-case summary fields'));
  }
  function renderEvents() {
    const events = Array.isArray(selected.events) ? selected.events : [];
    $('events').replaceChildren(...events.map(event => { const row = element('tr'); row.dataset.time = event.t_s; row.append(...[elapsed(event.t_s), human(event.event), format(event.battery_wh, 3), format(event.distance_m, 1)].map(value => element('td', value))); return row; }));
    if (!events.length) { const row = element('tr'), cell = element('td', 'No events recorded for this case.'); cell.colSpan = 4; row.append(cell); $('events').append(row); }
  }
  function selectCase(id) {
    stop(); selected = cohort.find(item => item.id === id) || cohort[0]; if (!selected) return;
    $('case-select').value = selected.id;
    const pack = packFor(selected);
    $('pack-note').textContent = `${pack.manufacturer || 'Manufacturer not recorded'} ${pack.part_number || pack.id || selected.pack_id} · nominal ${format(pack.nominal_wh, 2)} Wh · usable ${format(pack.usable_wh, 2)} Wh · pack ${format(pack.mass_g, 1)} g · total rover ${format(pack.total_mass_kg ?? selected.summary?.total_mass_kg, 3)} kg`;
    $('course-note').textContent = /synthetic|endurance/i.test(String(selected.course)) ? 'SYNTHETIC ENDURANCE COURSE: this separately modeled course is not an extended surveyed Afton route. Energy and position remain continuous; no downhill reset is implied.' : 'REAL AFTON SEGMENT: modeled travel stops at the surveyed endpoint. Physical climbing and field navigation are not demonstrated by this replay.';
    trace = Array.isArray(selected.trace) ? selected.trace.filter(row => Number.isFinite(row.t_s)).sort((a, b) => a.t_s - b.t_s) : [];
    renderSummary(); renderEvents();
    $('case-ledger').href = `../../results/pi-wake-battery/${encodeURIComponent(selected.id)}-steps.csv.gz`;
    $('case-event-link').href = `../../results/pi-wake-battery/${encodeURIComponent(selected.id)}-events.json`;
    document.querySelectorAll('#comparison-body tr[data-id]').forEach(row => row.classList.toggle('selected', row.dataset.id === selected.id));
    $('play').disabled = trace.length < 2; $('time').disabled = trace.length < 2;
    if (!trace.length) { $('state').textContent = 'No replay trace recorded for this case. Summary and raw artifacts remain available.'; charts = []; ['energy-chart', 'progress-chart', 'phase-chart'].forEach(id => $(id).querySelectorAll(':scope > g').forEach(node => node.remove())); $('current').replaceChildren(element('p', 'No trace samples recorded.')); return; }
    $('time').min = trace[0].t_s; $('time').max = trace[trace.length - 1].t_s; $('time').step = 'any';
    $('start').textContent = elapsed(trace[0].t_s); $('end').textContent = elapsed(trace[trace.length - 1].t_s);
    charts = [
      makeChart('energy-chart', [{ axis: 0, value: r => r.battery_wh, color: '#236b50' }, { axis: 0, value: r => r.cap_wh, color: '#8970a9' }, { axis: 1, value: r => r.solar_w, color: '#b77815' }, { axis: 1, value: r => r.load_w, color: '#b65135' }], 'Wh', 'W'),
      makeChart('progress-chart', [{ axis: 0, value: r => r.distance_m, color: '#397ca2' }, { axis: 1, value: r => r.tasks_completed, color: '#4b7441' }], 'm', 'tasks'), phaseChart()
    ];
    replayTime = trace[0].t_s; updateSample(0);
  }
  function renderComparison() {
    $('comparison-caption').textContent = `${cohort.length} cases matching the filters. Initial energy and useful tasks remain visible alongside distance.`;
    $('comparison-body').replaceChildren(...cohort.map(item => {
      const s = item.summary || {}, pack = packFor(item), row = element('tr'); row.dataset.id = item.id;
      const first = element('td'), button = element('button', caseName(item), 'case-link'); button.type = 'button'; button.addEventListener('click', () => { selectCase(item.id); showView('replay'); }); first.append(button); row.append(first);
      const cells = [item.pack_id, human(item.course), human(item.initial_mode), format(s.initial_wh, 3), format(pack.total_mass_kg ?? s.total_mass_kg, 3), format(s.distance_m, 1), `${s.route_complete ? 'Yes' : 'No'} / ${format(s.completion_h, 2)}`, `${format(s.tasks_completed, 0)} / ${format(s.tasks_requested, 0)}`, `${format(s.tasks_on_time, 0)} / ${format(s.service_fraction * 100, 1)}%`, typeof s.selection_gate_met === 'boolean' ? (s.selection_gate_met ? 'Met · model only' : 'Unmet') : '—', `${format(s.tasks_deferred, 0)} / ${format(s.tasks_failed, 0)}`, format(s.controller_hours, 2), format(s.phase_hours?.run, 2), `${format(s.wait_hours, 2)} / ${format(s.max_wait_hours, 2)}`, format(s.solar_wh, 2), format(s.load_wh, 2), format(s.initial_energy_consumed_wh, 2), format(s.solar_energy_consumed_wh, 2), format(s.unserved_wh, 4), residual(s.energy_residual_wh)];
      row.append(...cells.map(value => element('td', value))); return row;
    }));
    if (!cohort.length) { const row = element('tr'), cell = element('td', 'No recorded cases match these filters. Reset filters to inspect available cases.'); cell.colSpan = 21; row.append(cell); $('comparison-body').append(row); }
  }
  function applyFilters() {
    stop(); const previous = selected?.id;
    cohort = data.cases.filter(item => filterSpec.every(([id, field]) => !$(id).value || String(item[field] ?? '') === $(id).value));
    $('cohort-count').textContent = `${cohort.length} / ${data.cases.length} recorded cases`;
    $('case-select').replaceChildren(...cohort.map(item => { const option = element('option', caseName(item)); option.value = item.id; return option; }));
    $('case-select').disabled = !cohort.length; renderComparison();
    if (cohort.length) { $('replay-content').hidden = false; $('no-case').hidden = true; selectCase(previous); }
    else { $('play').disabled = true; $('time').disabled = true; $('replay-content').hidden = true; $('no-case').hidden = false; }
  }
  function record(value, title) {
    const node = element('article', undefined, 'record'); node.append(element('h4', title)); const dl = element('dl');
    if (value && typeof value === 'object' && !Array.isArray(value)) Object.entries(value).forEach(([key, field]) => { dl.append(element('dt', human(key)), element('dd', describe(field))); });
    else dl.append(element('dt', 'Recorded value'), element('dd', describe(value)));
    node.append(dl); return node;
  }
  function records(id, values, titleField) {
    const entries = Array.isArray(values) ? values : values && typeof values === 'object' ? Object.entries(values).map(([id, value]) => ({ id, value })) : [];
    if (!entries.length) { $(id).replaceChildren(element('p', 'No records supplied in this evidence package.')); return; }
    $(id).replaceChildren(...entries.map((entry, index) => record(entry, entry?.[titleField] || entry?.id || `Record ${index + 1}`)));
  }
  function showView(view) {
    document.querySelectorAll('.tabs [data-view]').forEach(button => { const active = button.dataset.view === view; button.classList.toggle('active', active); button.setAttribute('aria-pressed', String(active)); });
    document.querySelectorAll('.view').forEach(section => { section.hidden = !section.classList.contains(`${view}-view`); });
  }
  const links = [
    ['Replay data JSON', SOURCE], ['Integrated case summaries JSON', '../../results/pi-wake-battery/summary.json'], ['Comparison CSV', '../../results/pi-wake-battery/comparison.csv'], ['Mission producing manifest', '../../results/pi-wake-battery/manifest.json'], ['Study protocol / configuration', '../../configs/pi-wake-battery/protocol.json'], ['Battery candidate inputs', '../../configs/pi-wake-battery/packs.json'], ['A · Policy fault records', '../../results/pi-wake-control/faults.json'], ['A · Policy producing manifest', '../../results/pi-wake-control/manifest.json'], ['B · Battery / mass screen', '../../results/battery-mass-screen/screen.json'], ['B · Screening producing manifest', '../../results/battery-mass-screen/manifest.json'], ['A · Pi wake control notebook', '../../research/notebooks/pi-wake-control-039.md'], ['B · Battery and mass notebook', '../../research/notebooks/battery-mass-screen-040.md'], ['C · Combined mission notebook', '../../research/notebooks/pi-battery-mission-041.md']
  ];
  $('raw-links').replaceChildren(...links.map(([label, url]) => { const li = element('li'), a = element('a', label); a.href = url; li.append(a); return li; }));
  $('play').addEventListener('click', () => { if (playing) { stop(); return; } if (sampleIndex === trace.length - 1) { replayTime = trace[0].t_s; updateSample(0); } else replayTime = trace[sampleIndex].t_s; playing = true; previousFrame = performance.now(); $('play').textContent = 'Pause replay'; $('play').setAttribute('aria-pressed', 'true'); animation = requestAnimationFrame(animate); });
  $('time').addEventListener('input', () => { stop(); replayTime = Number($('time').value); updateSample(nearest(replayTime)); });
  $('case-select').addEventListener('change', () => selectCase($('case-select').value));
  filterSpec.forEach(([id]) => $(id).addEventListener('change', () => { if (data) applyFilters(); }));
  $('reset').addEventListener('click', () => { filterSpec.forEach(([id]) => { $(id).value = ''; }); if (data) applyFilters(); });
  document.querySelectorAll('.tabs [data-view]').forEach(button => button.addEventListener('click', () => showView(button.dataset.view)));
  document.addEventListener('visibilitychange', () => { if (document.hidden) stop(); });
  fetch(SOURCE).then(response => { if (!response.ok) throw new Error(`Evidence request returned HTTP ${response.status}`); return response.json(); }).then(loaded => {
    data = loaded; if (!Array.isArray(data.cases) || !data.cases.length) throw new Error('No recorded cases in this package');
    filterSpec.forEach(([id, field, allLabel]) => { const values = [...new Set(data.cases.map(item => String(item[field] ?? '')))].filter(Boolean).sort(); const all = element('option', allLabel); all.value = ''; $(id).replaceChildren(all, ...values.map(value => { const option = element('option', human(value)); option.value = value; return option; })); });
    $('model-scope').textContent = data.scope || 'Recorded uncalibrated mission model.';
    if (Array.isArray(data.assumptions)) $('assumptions').replaceChildren(...data.assumptions.map(value => element('li', describe(value))));
    const service = data.service_requirements || {};
    $('requirements').textContent = `Declared service: ${service.task || 'see raw protocol'} · deadline ${format(service.deadline_s, 0)} s · minimum on-time fraction ${format(service.minimum_fraction * 100, 0)}% · horizon ${format(service.horizon_h, 0)} h · real route ${format(service.route_m, 1)} m · control reserve ${format(service.control_reserve_h, 0)} h. A model selection gate is conditional evidence, not hardware acceptance.`;
    records('faults', data.policy_faults, 'id'); records('battery-screen', data.battery_screen, 'pack_id');
    $('battery-inputs').replaceChildren(...(data.batteries || []).map(pack => record(pack, `${pack.manufacturer || ''} ${pack.part_number || pack.id}`.trim())));
    applyFilters(); $('status').className = 'notice loaded'; $('status').textContent = `Recorded evidence loaded · ${data.cases.length} cases · ${(data.batteries || []).length} battery configurations. Use cohort filters to compare common work requirements. Replay only; no new simulation.`;
  }).catch(error => { stop(); $('status').className = 'notice error'; $('status').textContent = `Replay unavailable: ${error.message}. Serve this repository over HTTP and confirm results/pi-wake-battery/viewer-data.json exists. The raw evidence link remains available; no model results are invented here.`; });
})();
