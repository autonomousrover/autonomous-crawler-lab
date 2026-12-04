/* Recorded evidence viewer. This file executes no mission or battery model. */
'use strict';
(() => {
  const $ = id => document.getElementById(id);
  const SOURCE = '../../results/piwake-view/viewer-data.json';
  const policyGuide = window.PiPolicyGuide;
  const PRIMARY_STUDY = 'pi-battery-mission-041';
  const SECONDARY_STUDY = 'pi-service-priority-042';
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
  const caseName = item => `${item.source_study || PRIMARY_STUDY} · ${item.label || `${item.pack_id} · ${policyGuide.label(item.policy)} · ${human(item.course)} · ${human(item.initial_mode)} · ${human(item.environment)}`}`;
  const requirementsFor = item => data.studies?.find(study => study.id === item?.source_study)?.service_requirements || data.service_requirements || {};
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
      const color = phases[row.pi_phase] || '#afb8b0';
      const rect = svg('rect', { x: x(row.t_s) - 1.5, y: 21, width: 3, height: 31, fill: color });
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
  function renderPolicy() {
    const info=policyGuide.describe(selected);
    $('policy-heading').textContent=info.label;
    const pack=packFor(selected);
    $('policy-pack').textContent=`Selected battery: ${pack.manufacturer || ''} ${pack.part_number || selected.pack_id} · ${format(selected.summary?.usable_wh,3)} Wh modeled usable energy. Percentages below refer to this usable-energy model, not a measured battery-voltage gauge.`;
    const rules=info.available ? [['Turns the Pi on',info.on],['Turns the Pi off',info.off],['Waits or skips a boot',info.delay],['How this affects driving',info.motor]] : [['Recorded rules',info.on],['Source requirement',info.off]];
    $('policy-rules').replaceChildren(...rules.map(([label,text])=>{const node=element('div');node.append(element('h3',label),element('p',text));return node;}));
    $('policy-capacity').textContent=info.capacity_note || '';
    $('policy-capacity').classList.toggle('unreachable',info.available && !info.wake_reachable);
  }
  function renderSummary() {
    const s = selected.summary || {}, pack = packFor(selected);
    const synthetic = /synthetic|endurance/i.test(String(selected.course));
    const service = requirementsFor(selected);
    const metrics = [
      ['Distance / ascent', `${format(s.distance_m, 1)} m / ${format(s.elevation_gain_m, 1)} m`, synthetic ? 'Synthetic horizon; no surveyed endpoint or route-completion gate' : s.route_complete ? `Recorded course complete in ${format(s.completion_h, 2)} h` : `Course incomplete${s.failure_reason ? `: ${human(s.failure_reason)}` : ''}`],
      ['Tasks completed / requested', `${format(s.tasks_completed, 0)} / ${format(s.tasks_requested, 0)}`, `On time ${format(s.tasks_on_time, 0)} · deferred ${format(s.tasks_deferred, 0)} · missed ${format(s.tasks_missed, 0)} · failed ${format(s.tasks_failed, 0)}`],
      ['On-time service', `${format(s.service_fraction * 100, 1)}%`, `Service target ${format(service.minimum_fraction * 100, 0)}% · model selection gate ${synthetic ? 'not applicable to synthetic course' : typeof s.selection_gate_met === 'boolean' ? (s.selection_gate_met ? 'met' : 'unmet') : 'not recorded'}; not hardware acceptance`],
      ['Initial stored energy', `${format(s.initial_wh, 3)} Wh`, `Initial mode: ${human(selected.initial_mode)}`],
      ['Final battery', `${format(s.final_battery_wh, 3)} Wh`, `Pack usable capacity ${format(selected.summary?.usable_wh ?? pack.usable_wh, 2)} Wh`],
      ['Solar harvested', `${format(s.solar_wh, 2)} Wh`, 'Integrated modeled solar input'],
      ['Delivered load', `${format(s.load_wh, 2)} Wh`, 'Delivered energy; not the integral of sparse power samples'],
      ['Controller powered time', `${format(s.controller_hours, 2)} h`, `Fully unavailable intervals ${format(s.controller_unavailable_hours, 2)} h; powered time does not guarantee valid GNSS`],
      ['Controller awake', `${format(s.controller_awake_hours, 2)} h`, 'Separate from Pi boot / work / shutdown time'],
      ['Wait / longest wait', `${format(s.wait_hours, 2)} / ${format(s.max_wait_hours, 2)} h`, `Recovered waits ≥48 h: ${format(s.recovered_waits_ge48h, 0)} · open at horizon ${format(s.censored_wait_hours, 2)} h. Energy-admission waits only.`],
      ['Initial / solar bus delivery', `${format(s.initial_energy_consumed_wh, 2)} / ${format(s.solar_energy_consumed_wh, 2)} Wh`, 'Both measured at delivered bus boundary before capacitor-charging loss; storage losses are separate'],
      ['Initial storage drawn', `${format(s.initial_storage_draw_wh, 3)} Wh`, 'Storage depletion includes conversion losses; distinct from initial-origin bus delivery'],
      ['Control / recovery reserve', `${format(s.control_reserve_wh, 3)} Wh`, selected.policy === 'fixed_soc' ? 'Reference only for this policy: its wake/off decisions use 70% / 20% battery thresholds.' : 'Protected control/recovery energy before a Pi task is admitted; hardware protection remains unqualified'],
      ['Shutdown / retained failures', s.shutdown_integrity === true ? 'Shutdown intact' : s.shutdown_integrity === false ? 'Shutdown failed' : 'Not recorded', `Parking failure ${describe(s.parking_failure)} · traction failure ${describe(s.traction_failure)} · reserve admission failed ${describe(s.reserve_admission_failed)}`],
      ['Losses / spill', `${format(s.loss_wh, 2)} / ${format(s.spill_wh, 2)} Wh`, `Unserved load ${format(s.unserved_wh, 4)} Wh`],
      ['Energy residual', `${residual(s.energy_residual_wh)} Wh`, 'Numerical ledger consistency, not physical calibration']
    ];
    $('summary').replaceChildren(...metrics.map(([label, value, note]) => { const node = element('div', undefined, 'metric'); node.append(element('div', label, 'label'), element('div', value, 'value'), element('div', note, 'note')); return node; }));
    const ph = s.phase_hours || {};
    $('phases').textContent = `Exact Pi phase hours: boot ${format(ph.boot, 3)} · run ${format(ph.run, 3)} · shutdown ${format(ph.shutdown, 3)} · off ${format(ph.off, 3)}. Pi off periods may occur while the controller is awake. Off means physical isolation; other phase durations count fully served phases. Energy-admission waits count below-admission periods while the Pi is off (including nights), not all physical idle time after completion. Recovered waits end when energy permits admission; an open interval at the horizon is censored. ${s.wait_definition || ''}`;
    $('extra-summary').replaceChildren(record(s, 'All recorded selected-case summary fields'));
  }
  function renderEvents() {
    const events = Array.isArray(selected.events) ? selected.events : [];
    $('event-excerpt-note').textContent = `Showing ${events.length} retained original events of ${format(selected.display_sampling?.original_events, 0)}. When thinned, these are the first 30 and last 20 events; omitted transitions are not inferred. The exact full event log is linked above.`;
    $('events').replaceChildren(...events.map(event => { const row = element('tr'); row.dataset.time = event.t_s; row.append(...[elapsed(event.t_s), human(event.event), format(event.battery_wh, 3), format(event.distance_m, 1)].map(value => element('td', value))); return row; }));
    if (!events.length) { const row = element('tr'), cell = element('td', 'No events recorded for this case.'); cell.colSpan = 4; row.append(cell); $('events').append(row); }
  }
  function selectCase(id) {
    stop(); selected = cohort.find(item => item.id === id) || cohort.find(item => item.id === 'gens2200_service_first_afton_lowharvest_recovery') || cohort[0]; if (!selected) return;
    $('case-select').value = selected.id;
    const pack = packFor(selected);
    $('pack-note').textContent = `${pack.manufacturer || 'Manufacturer not recorded'} ${pack.part_number || pack.id || selected.pack_id} · nominal ${format(pack.nominal_wh, 2)} Wh · usable ${format(selected.summary?.usable_wh ?? pack.usable_wh, 2)} Wh · pack ${format(pack.mass_g, 1)} g · total rover ${format(pack.total_mass_kg ?? selected.summary?.total_mass_kg, 3)} kg`;
    $('course-note').textContent = /synthetic|endurance/i.test(String(selected.course)) ? 'SYNTHETIC ENDURANCE COURSE: this separately modeled course is not an extended surveyed Afton route. Energy and position remain continuous; no downhill reset is implied.' : 'REAL AFTON SEGMENT: movement ends at 187.5 m; power and observation accounting continue while parked for the rest of the 21 days. Physical climbing and field navigation are not demonstrated by this replay.';
    trace = Array.isArray(selected.trace) ? selected.trace.filter(row => Number.isFinite(row.t_s)).sort((a, b) => a.t_s - b.t_s) : [];
    renderPolicy(); renderSummary(); renderEvents();
    const rawBase = selected.raw_base || '../../results/pi-wake-battery/';
    $('case-ledger').href = rawBase + encodeURIComponent(selected.id) + '-steps.csv.gz';
    $('case-event-link').href = rawBase + encodeURIComponent(selected.id) + '-events.json';
    $('selected-study').textContent = `Selected source: ${selected.source_study || PRIMARY_STUDY}. ${selected.policy === 'service_first' ? 'Service-first policy withholds motor permission while pending tasks await energy.' : 'This policy is retained for comparison, including unmet common service requirements.'} C mission cases use ideal GNSS and periodic common service; diagnostic trigger and GNSS fault evidence belongs to separate study A.`;
    if (selected.policy === 'fixed_soc') $('selected-study').textContent += ' Retained comparator defect: 15 late tasks across 12 records resume partial work after power isolation without a checkpoint model. Total completed-work and progress claims are conditional; on-time selections are unaffected. See the continuity findings and independent audit.';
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
      const cells = [item.pack_id, human(item.course), human(item.initial_mode), format(s.initial_wh, 3), format(s.initial_storage_draw_wh, 3), format(pack.total_mass_kg ?? s.total_mass_kg, 3), format(s.distance_m, 1),  /synthetic|endurance/i.test(String(item.course)) ? 'Synthetic horizon' : `${s.route_complete ? 'Yes' : 'No'} / ${format(s.completion_h, 2)}`, `${format(s.tasks_completed, 0)} / ${format(s.tasks_requested, 0)}`, `${format(s.tasks_on_time, 0)} / ${format(s.service_fraction * 100, 1)}%`, /synthetic|endurance/i.test(String(item.course)) ? 'Not a route gate' : typeof s.selection_gate_met === 'boolean' ? (s.selection_gate_met ? 'Met · model only' : 'Unmet') : '—', `${format(s.tasks_deferred, 0)} / ${format(s.tasks_failed, 0)}`, format(s.controller_hours, 2), format(s.phase_hours?.run, 2), `${format(s.wait_hours, 2)} / ${format(s.max_wait_hours, 2)}`, format(s.solar_wh, 2), format(s.load_wh, 2), format(s.initial_energy_consumed_wh, 2), format(s.solar_energy_consumed_wh, 2), format(s.unserved_wh, 4), residual(s.energy_residual_wh)];
      row.append(...cells.map(value => element('td', value))); return row;
    }));
    if (!cohort.length) { const row = element('tr'), cell = element('td', 'No recorded cases match these filters. Reset filters to inspect available cases.'); cell.colSpan = 22; row.append(cell); $('comparison-body').append(row); }
  }
  function applyFilters() {
    stop(); const previous = selected?.id;
    cohort = data.cases.filter(item => filterSpec.every(([id, field]) => !$(id).value || String(item[field] ?? '') === $(id).value));
    $('cohort-count').textContent = `${cohort.length} / ${data.cases.length} recorded cases`;
    $('case-select').replaceChildren(...cohort.map(item => { const option = element('option', caseName(item)); option.value = item.id; return option; }));
    $('case-select').disabled = !cohort.length; $('policy-help').hidden = !cohort.length; renderComparison();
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
    $(id).replaceChildren(...entries.map((entry, index) => {
      if (id === 'battery-screen') return record({
        'Nominal / assumed usable energy': `${format(entry.nominal_wh, 2)} / ${format(entry.usable_wh, 2)} Wh`,
        'Pack mass used / added adapter': `${format(entry.pack_mass_g, 1)} / ${format(entry.incremental_mass_g, 1)} g${entry.pack_id === 'redcat750' ? ' (baseline pack mass is an allocation, not measured)' : ''}`,
        'New total / added rover mass': `${format(entry.total_mass_kg, 3)} kg / ${format(entry.mass_delta_g, 1)} g`,
        'Route motor / additional motor energy': `${format(entry.motor_wh, 3)} / ${format(entry.motor_penalty_wh, 3)} Wh`,
        'Optimistic motor bound range': `${entry.energy_bound_range_wh.map(v => format(v, 3)).join('–')} Wh`,
        'Shared input current screen': `${format(entry.simultaneous_nominal_input_current_a, 2)} A at nominal 7.4 V; sag and installed current path unqualified`,
        'Qualification': entry.qualification
      }, `${entry.manufacturer} ${entry.part_number}`);
      if (id === 'faults') {
        const node = record({'Final state':human(entry.state), 'Expected host contract met':entry.contract_met ? 'Yes' : 'No', 'Useful task completed':entry.useful_task_completed ? 'Yes' : 'No', 'Decision':entry.decision?.reason || 'See recorded transition log'}, human(entry.case || entry.id));
        const details=element('details'), summary=element('summary','Exact recorded signals and transitions');details.append(summary,element('pre',JSON.stringify(entry,null,2)));node.append(details);return node;
      }
      return record(entry, entry?.[titleField] || entry?.id || `Record ${index + 1}`);
    }));
  }
  function showView(view) {
    document.querySelectorAll('.tabs [data-view]').forEach(button => { const active = button.dataset.view === view; button.classList.toggle('active', active); button.setAttribute('aria-pressed', String(active)); });
    document.querySelectorAll('.view').forEach(section => { section.hidden = !section.classList.contains(`${view}-view`); });
  }
  const links = [
    ['Compact combined display data JSON', SOURCE], ['Integrated case summaries JSON', '../../results/pi-wake-battery/summary.json'], ['Comparison CSV', '../../results/pi-wake-battery/comparison.csv'], ['Mission producing manifest', '../../results/pi-wake-battery/manifest.json'], ['Study protocol / configuration', '../../configs/pi-wake-battery/protocol.json'], ['Battery candidate inputs', '../../configs/pi-wake-battery/packs.json'], ['Independent audit', '../../research/evidence/piwake-final-audit.md'], ['Later solar-cycle diagnostics', '../../research/evidence/piwake-cycle-analysis.json'], ['Retained continuity-defect inventory', '../../research/evidence/piwake-continuity-findings.json'], ['A · Policy fault records', '../../results/pi-wake-control/faults.json'], ['A · Policy producing manifest', '../../results/pi-wake-control/manifest.json'], ['B · Battery / mass screen', '../../results/battery-mass-screen/screen.json'], ['B · Screening producing manifest', '../../results/battery-mass-screen/manifest.json'], ['A · Pi wake control notebook', '../../research/notebooks/pi-wake-control-039.md'], ['B · Battery and mass notebook', '../../research/notebooks/battery-mass-screen-040.md'], ['C041 · Combined mission notebook', '../../research/notebooks/pi-battery-mission-041.md'], ['042 · Service-first comparison CSV', '../../results/pi-service-priority/comparison.csv'], ['042 · Service-first summaries JSON', '../../results/pi-service-priority/summary.json'], ['042 · Producing manifest', '../../results/pi-service-priority/manifest.json'], ['042 · Preregistered configuration', '../../configs/pi-wake-battery/service-priority.json'], ['042 · Service-first notebook', '../../research/notebooks/pi-service-priority-042.md']
  ];
  $('raw-links').replaceChildren(...links.map(([label, url]) => { const li = element('li'), a = element('a', label); a.href = url; li.append(a); return li; }));
  $('play').addEventListener('click', () => { if (playing) { stop(); return; } if (sampleIndex === trace.length - 1) { replayTime = trace[0].t_s; updateSample(0); } else replayTime = trace[sampleIndex].t_s; playing = true; previousFrame = performance.now(); $('play').textContent = 'Pause replay'; $('play').setAttribute('aria-pressed', 'true'); animation = requestAnimationFrame(animate); });
  $('time').addEventListener('input', () => { stop(); replayTime = Number($('time').value); updateSample(nearest(replayTime)); });
  $('case-select').addEventListener('change', () => selectCase($('case-select').value));
  filterSpec.forEach(([id]) => $(id).addEventListener('change', () => { if (data) applyFilters(); }));
  $('reset').addEventListener('click', () => { filterSpec.forEach(([id]) => { $(id).value = ''; }); if (data) applyFilters(); });
  document.querySelectorAll('.tabs [data-view]').forEach(button => button.addEventListener('click', () => showView(button.dataset.view)));
  document.addEventListener('visibilitychange', () => { if (document.hidden) stop(); });
  fetch(SOURCE).then(response => {
    if (!response.ok) throw new Error(`Compact evidence request returned HTTP ${response.status}`);
    return response.json();
  }).then(loaded => {
    data = loaded; if (!Array.isArray(data.cases) || !data.cases.length) throw new Error('No recorded cases in this package');
    if (new Set(data.cases.map(item => item.id)).size !== data.cases.length) throw new Error('Case IDs collide across studies');
    if (![PRIMARY_STUDY, SECONDARY_STUDY].every(id => data.cases.some(item => item.source_study === id))) throw new Error('Compact publication must contain both completed studies');
    filterSpec.forEach(([id, field, allLabel]) => { const values = [...new Set(data.cases.map(item => String(item[field] ?? '')))].filter(Boolean).sort(); const all = element('option', allLabel); all.value = ''; $(id).replaceChildren(all, ...values.map(value => { const option = element('option', field === 'policy' ? policyGuide.label(value) : human(value)); option.value = value; return option; })); });
    $('model-scope').textContent = data.scope || 'Recorded uncalibrated mission model.';
    if (Array.isArray(data.assumptions)) $('assumptions').replaceChildren(...data.assumptions.map(value => element('li', describe(value))));
    const service = data.service_requirements || {};
    $('requirements').textContent = `Declared service: ${service.task || 'see raw protocol'} · deadline ${format(service.deadline_s, 0)} s · minimum on-time fraction ${format(service.minimum_fraction * 100, 0)}% · horizon ${format(service.horizon_h, 0)} h · real route ${format(service.route_m, 1)} m · control reserve ${format(service.control_reserve_h, 0)} h. A model selection gate is conditional evidence, not hardware acceptance.`;
    $('dataset-info').replaceChildren(...(data.studies || []).map(study => { const li = element('li'); const link = element('a', study.id + ' · exact original dataset'); link.href = study.source; li.append(link, element('span', ` · recorded service: ${describe(study.service_requirements)}`)); return li; }));
    for (const source of data.raw_sources || []) { const li = element('li'); const link = element('a', `${source.study} · exact full original JSON (large download)`); link.href = source.viewer_data_url; li.append(link); $('raw-links').append(li); }
    if (data.raw_catalog_url) { const li = element('li'), link = element('a', 'Complete battery catalog at the immutable producing revision'); link.href = data.raw_catalog_url; li.append(link); $('raw-links').append(li); }
    $('sampling-note').textContent = `Display derivative · at most ${format(data.display_derivative?.trace_limit, 0)} original samples and 50 event excerpts per case. No interpolation, rounding, summary recalculation or model rerun. Lines connect retained points as reading guides; short phases, peaks and transitions may be absent. Exact complete summaries and immutable raw logs remain authoritative. Raw evidence source ${data.raw_source_commit || 'not recorded'}.`;
    records('faults', data.policy_faults, 'id'); records('battery-screen', data.battery_screen, 'pack_id');
    $('battery-inputs').replaceChildren(...(data.batteries || []).map(pack => record(pack, `${pack.manufacturer || ''} ${pack.part_number || pack.id}`.trim())));
    applyFilters(); $('status').className = 'notice loaded'; $('status').textContent = `Compact C041 + 042 display loaded · ${data.cases.length} cases · ${(data.batteries || []).length} battery configurations. Use cohort filters to compare common work requirements. Replay only; no new simulation.`;
  }).catch(error => { stop(); $('status').className = 'notice error'; $('status').textContent = `Replay unavailable: ${error.message}. Serve this repository over HTTP and confirm results/piwake-view/viewer-data.json exists. The compact artifact must include both completed studies; exact large source records are linked as downloads. The raw evidence link remains available; no model results are invented here.`; });
})();
