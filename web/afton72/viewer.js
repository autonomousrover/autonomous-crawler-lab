/* A dependency-free replay of recorded evidence. No model is executed here. */
'use strict';
(() => {
  const $ = id => document.getElementById(id);
  const NS = 'http://www.w3.org/2000/svg';
  const initialRun = new URLSearchParams(location.search).get('run') === 'initial';
  const resultDirectory = initialRun ? '../../results/afton72/' : '../../results/afton72-v2/';
  const source = resultDirectory + 'viewer-data.json';
  document.querySelectorAll('[data-raw-json]').forEach(link => { link.href = source; });
  $('run-notice').textContent = initialRun ? 'Incomplete package 037: manifest export failed. Retained numerical outputs are displayed for inspection; this package has no exported exact per-step ledger. Final audited package 038 is the default view.' : 'Final audited package 038 · Exact per-step ledgers support the summary totals. Initial package 037 remains available via ?run=initial as an incomplete export.';
  if (initialRun) $('run-notice').classList.add('error');
  const fixed = (v, digits = 1) => Number.isFinite(v) ? v.toLocaleString('en-US', { maximumFractionDigits: digits, minimumFractionDigits: digits }) : '—';
  const elapsed = seconds => Number.isFinite(seconds) ? `${fixed(seconds / 3600, 2)} h` : '—';
  const humanState = state => String(state ?? 'Unknown state').replace(/[_-]/g, ' ');
  let data, activeCase, trace = [], index = 0, playing = false, frame, lastFrame, replayTime = 0;
  let charts = [];
  const svg = (tag, attrs = {}, text) => {
    const node = document.createElementNS(NS, tag);
    for (const [key, val] of Object.entries(attrs)) node.setAttribute(key, val);
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const textNode = (tag, text, cls) => {
    const node = document.createElement(tag);
    node.textContent = text;
    if (cls) node.className = cls;
    return node;
  };
  function maxOf(values, fallback = 1) {
    let maximum = -Infinity;
    for (const value of values) if (Number.isFinite(value) && value > maximum) maximum = value;
    return maximum > 0 ? maximum : fallback;
  }
  function chart(target, series, options = {}) {
    const root = $(target);
    root.querySelectorAll(':scope > g').forEach(node => node.remove());
    const width = 760, height = 280, left = 53, right = options.dual ? 64 : 20, top = 22, bottom = 42;
    const minT = trace[0].t_s, maxT = trace[trace.length - 1].t_s;
    const x = t => left + (t - minT) / Math.max(1, maxT - minT) * (width - left - right);
    const scales = series.map(s => maxOf(trace.map(row => s.value(row))) * 1.08);
    if (!options.dual) scales.fill(maxOf(scales));
    const y = (value, seriesIndex) => height - bottom - value / scales[seriesIndex] * (height - top - bottom);
    const group = svg('g');
    root.append(group);
    for (let tick = 0; tick <= 4; tick++) {
      const fraction = tick / 4;
      const yy = height - bottom - fraction * (height - top - bottom);
      group.append(svg('line', { x1: left, y1: yy, x2: width - right, y2: yy, class: 'grid' }));
      group.append(svg('text', { x: left - 9, y: yy + 4, 'text-anchor': 'end' }, fixed(scales[0] * fraction, 0)));
      if (options.dual) group.append(svg('text', { x: width - right + 9, y: yy + 4 }, fixed(scales[1] * fraction, 1)));
      const tt = minT + fraction * (maxT - minT);
      group.append(svg('text', { x: x(tt), y: height - 20, 'text-anchor': 'middle' }, fixed(tt / 3600, 0)));
    }
    group.append(svg('text', { x: left, y: 12 }, options.leftUnit || 'W'));
    if (options.dual) group.append(svg('text', { x: width - right + 9, y: 12 }, options.rightUnit));
    group.append(svg('text', { x: (left + width - right) / 2, y: height - 2, 'text-anchor': 'middle' }, 'Elapsed time · h'));
    series.forEach((s, si) => {
      let path = '', penDown = false;
      trace.forEach(row => {
        const value = s.value(row);
        if (!Number.isFinite(value)) { penDown = false; return; }
        path += `${penDown ? 'L' : 'M'}${x(row.t_s).toFixed(2)},${y(value, si).toFixed(2)} `;
        penDown = true;
      });
      group.append(svg('path', { d: path, class: `line ${s.cls}` }));
    });
    const cursor = svg('line', { y1: top, y2: height - bottom, class: 'cursor' });
    group.append(cursor);
    const dots = series.map(s => {
      const dot = svg('circle', { r: 4, fill: s.color, stroke: '#fffef8', 'stroke-width': 2 });
      group.append(dot);
      return dot;
    });
    return row => {
      cursor.setAttribute('x1', x(row.t_s)); cursor.setAttribute('x2', x(row.t_s));
      series.forEach((s, si) => {
        const value = s.value(row);
        dots[si].style.display = Number.isFinite(value) ? '' : 'none';
        if (Number.isFinite(value)) {
          dots[si].setAttribute('cx', x(row.t_s)); dots[si].setAttribute('cy', y(value, si));
        }
      });
    };
  }
  function routeChart() {
    const root = $('route-chart');
    root.querySelectorAll(':scope > g').forEach(node => node.remove());
    const route = (Array.isArray(data.route) ? data.route : []).filter(p => Number.isFinite(p.s_m) && Number.isFinite(p.z_m));
    if (!route.length) return () => {};
    const group = svg('g'); root.append(group);
    const left = 58, right = 22, top = 25, bottom = 42, width = 1000, height = 260;
    const routeLength = maxOf(route.map(p => p.s_m));
    let minZ = Infinity, maxZ = -Infinity;
    for (const point of route) { minZ = Math.min(minZ, point.z_m); maxZ = Math.max(maxZ, point.z_m); }
    const padding = Math.max(3, (maxZ - minZ) * .15); minZ -= padding; maxZ += padding;
    const x = s => left + Math.max(0, Math.min(routeLength, s)) / routeLength * (width - left - right);
    const y = z => height - bottom - (z - minZ) / (maxZ - minZ) * (height - bottom - top);
    for (let tick = 0; tick <= 4; tick++) {
      const fraction = tick / 4, z = minZ + fraction * (maxZ - minZ), s = fraction * routeLength;
      group.append(svg('line', { x1: left, x2: width - right, y1: y(z), y2: y(z), class: 'grid' }));
      group.append(svg('text', { x: left - 9, y: y(z) + 4, 'text-anchor': 'end' }, fixed(z, 0)));
      group.append(svg('text', { x: x(s), y: height - 21, 'text-anchor': 'middle' }, fixed(s, 1)));
    }
    group.append(svg('text', { x: left, y: 12 }, 'Elevation · m'));
    group.append(svg('text', { x: width / 2, y: height - 2, 'text-anchor': 'middle' }, 'Route distance · m'));
    const line = route.map((p, i) => `${i ? 'L' : 'M'}${x(p.s_m).toFixed(2)},${y(p.z_m).toFixed(2)}`).join(' ');
    group.append(svg('path', { d: `${line} L${x(route[route.length - 1].s_m)},${height - bottom} L${x(route[0].s_m)},${height - bottom} Z`, fill: '#e5ead8' }));
    group.append(svg('path', { d: line, fill: 'none', stroke: '#698b5b', 'stroke-width': 2 }));
    const locator = svg('line', { y1: top, y2: height - bottom, class: 'cursor' }); group.append(locator);
    const marker = svg('g');
    marker.append(svg('circle', { r: 10, fill: '#23664e', stroke: '#fffef8', 'stroke-width': 3 }));
    marker.append(svg('circle', { r: 3, fill: '#fffef8' }));
    group.append(marker);
    return row => {
      const s = Math.max(0, Math.min(routeLength, row.distance_m || 0));
      let lo = 0, hi = route.length - 1;
      while (lo < hi) { const mid = Math.floor((lo + hi) / 2); if (route[mid].s_m < s) lo = mid + 1; else hi = mid; }
      const b = route[lo], a = route[Math.max(0, lo - 1)];
      const fraction = (s - a.s_m) / Math.max(1e-9, b.s_m - a.s_m);
      const z = a.z_m + (b.z_m - a.z_m) * fraction;
      marker.setAttribute('transform', `translate(${x(s)},${y(z)})`);
      locator.setAttribute('x1', x(s)); locator.setAttribute('x2', x(s));
      $('route-position').textContent = `${fixed(s, 1)} / ${fixed(routeLength, 1)} m · ${fixed(z, 0)} m elevation`;
    };
  }
  function updateSample(nextIndex) {
    index = Math.max(0, Math.min(trace.length - 1, nextIndex));
    const row = trace[index];
    if (!row) return;
    $('timeline').value = row.t_s;
    $('elapsed').textContent = elapsed(row.t_s);
    $('timeline').setAttribute('aria-valuetext', `${elapsed(row.t_s)} elapsed, ${humanState(row.state)}, battery ${fixed(row.battery_wh)} watt-hours`);
    $('clock').textContent = row.time || elapsed(row.t_s);
    $('state-badge').textContent = humanState(row.state);
    const labels = ['Battery', 'Route progress', 'Solar input', 'Requested load'];
    const values = [`${fixed(row.battery_wh)} Wh`, `${fixed(row.distance_m, 1)} m`, `${fixed(row.solar_w)} W`, `${fixed(row.load_w)} W`];
    $('instant-values').replaceChildren(...values.map((value, i) => {
      const item = document.createElement('div'); item.append(textNode('span', labels[i]), textNode('strong', value)); return item;
    }));
    $('route-state').textContent = `Recorded state: ${humanState(row.state)} · traveled ${fixed(row.distance_m, 1)} m`;
    $('climbing-values').textContent = `Cumulative ascent: ${fixed(row.elevation_gain_m)} m · Motor load: ${fixed(row.motor_w)} W`;
    $('power-caption').textContent = `At this sample: solar ${fixed(row.solar_w)} W · compute ${fixed(row.compute_w)} W · motor ${fixed(row.motor_w)} W · requested load ${fixed(row.load_w)} W · panel irradiance ${fixed(row.poa_w_m2, 0)} W/m². Requested load includes bus demand plus internal capacitor charging and requested capacitor output; it is not delivered power.`;
    charts.forEach(update => update(row));
    document.querySelectorAll('#events tr[data-time]').forEach(tr => tr.classList.toggle('selected', Number(tr.dataset.time) <= row.t_s));
  }
  function nearestIndex(t) {
    let lo = 0, hi = trace.length - 1;
    while (lo < hi) { const mid = Math.floor((lo + hi) / 2); if (trace[mid].t_s < t) lo = mid + 1; else hi = mid; }
    if (lo > 0 && Math.abs(trace[lo - 1].t_s - t) < Math.abs(trace[lo].t_s - t)) return lo - 1;
    return lo;
  }
  function stop() {
    playing = false; cancelAnimationFrame(frame); $('play').textContent = 'Play replay'; $('play').setAttribute('aria-pressed', 'false');
  }
  function tick(now) {
    if (!playing) return;
    const duration = trace[trace.length - 1].t_s - trace[0].t_s;
    replayTime += Math.min(250, now - lastFrame) / 1000 * duration / 60 * Number($('speed').value);
    lastFrame = now;
    updateSample(nearestIndex(replayTime));
    if (replayTime >= trace[trace.length - 1].t_s) { updateSample(trace.length - 1); stop(); return; }
    frame = requestAnimationFrame(tick);
  }
  function summary() {
    const s = activeCase.summary || {};
    const metrics = [
      ['Distance traveled', `${fixed(s.distance_m, 1)} m`, s.route_complete ? 'Recorded route complete' : 'Recorded route incomplete'],
      ['Cumulative ascent', `${fixed(s.elevation_gain_m, 0)} m`, 'Integrated positive elevation gain'],
      ['Solar energy', `${fixed(s.solar_wh)} Wh`, 'Integrated recorded solar input'],
      ['Delivered load energy', `${fixed(s.load_wh)} Wh`, 'Exact delivered bus loads plus actual capacitor output'],
      ['Final battery', `${fixed(s.final_battery_wh)} Wh`, 'Stored energy at last sample'],
      ['Unserved energy', `${fixed(s.unserved_wh)} Wh`, 'Demand the model could not supply'],
      ['Shutdowns / restarts', `${fixed(s.shutdown_count, 0)} / ${fixed(s.restart_count, 0)}`, 'Recorded power-state transitions'],
      ['Compute awake', `${fixed(s.awake_hours, 2)} h`, 'Boot + run + shutdown; low energy interrupts requests'],
      ['Energy residual', `${fixed(s.energy_residual_wh, 5)} Wh`, 'Maximum absolute model energy-accounting residual']
    ];
    $('summary').replaceChildren(...metrics.map(([label, value, note]) => {
      const item = textNode('div', '', 'metric');
      item.append(textNode('div', label, 'label'), textNode('div', value, 'value'), textNode('div', note, 'note'));
      return item;
    }));
  }
  function detailedSummary() {
    const s = activeCase.summary || {};
    const phases = s.phase_hours;
    $('phase-hours').textContent = phases
      ? `Exact compute phases: ${['boot', 'run', 'shutdown', 'off'].map(phase => `${phase} ${fixed(phases[phase], 3)} h`).join(' · ')}. “Always awake” is the requested policy, not continuous achieved uptime.`
      : 'Exact phase-hour summaries and per-step ledgers were not exported in incomplete package 037. Inspect final audited package 038 for compute_phase; sparse display samples cannot establish uptime.';
    const flags = [['shutdown_integrity', 'Shutdown integrity'], ['reserve_admission_failed', 'Reserve admission failed'], ['parking_failure', 'Parking failure'], ['traction_failure', 'Traction failure']];
    $('integrity-flags').replaceChildren(...flags.flatMap(([key, label]) => [textNode('dt', label), textNode('dd', typeof s[key] === 'boolean' ? String(s[key]) : 'Not recorded')]));
    const labels = { controller_bus_w: 'Controller · bus', compute_bus_w: 'Compute · bus', carrier_bus_w: 'Carrier · bus', reserve_leakage_bus_w: 'Reserve leakage · bus', pi_bleed_bus_w: 'Pi bleed · bus', esc_bec_bus_w: 'ESC / BEC · bus', steering_bus_w: 'Steering · bus', holding_bus_w: 'Parking hold · bus', motor_bus_w: 'Motor · bus', compute_from_cap_output_wh: 'Compute · actual capacitor output' };
    const components = s.components_wh || {};
    const rows = Object.entries(components).map(([key, value]) => {
      const tr = document.createElement('tr');
      tr.append(textNode('td', labels[key] || humanState(key)), textNode('td', fixed(value, 6)));
      return tr;
    });
    const total = document.createElement('tr'); total.className = 'component-total';
    total.append(textNode('td', 'Total delivered load'), textNode('td', fixed(s.load_wh, 6))); rows.push(total);
    $('components').replaceChildren(...rows);
    $('bound-values').textContent = `Optimistic full-route bound: ${fixed(data.energy_bound?.electrical_work_wh, 3)} Wh. Selected case motor-bus input: ${fixed(components.motor_bus_w, 3)} Wh over ${fixed(s.distance_m, 1)} m${s.route_complete ? ' (recorded route complete)' : ' (recorded route incomplete)'}.`;
  }
  function events() {
    const recorded = Array.isArray(activeCase.events) ? activeCase.events : [];
    $('event-context').textContent = `${recorded.length} recorded events. Shaded rows have occurred by the selected replay time.`;
    const rows = recorded.map(event => {
      const tr = document.createElement('tr'); tr.dataset.time = event.t_s;
      tr.append(textNode('td', elapsed(event.t_s)), textNode('td', humanState(event.event)), textNode('td', `${fixed(event.distance_m, 1)} m`), textNode('td', `${fixed(event.battery_wh)} Wh`));
      if (event.time) tr.firstChild.title = event.time;
      return tr;
    });
    if (!rows.length) { const row = document.createElement('tr'); const cell = textNode('td', 'No state-transition events recorded for this case.'); cell.colSpan = 4; row.append(cell); rows.push(row); }
    $('events').replaceChildren(...rows);
  }
  function selectCase() {
    stop();
    activeCase = data.cases.find(c => c.id === $('case-select').value);
    trace = Array.isArray(activeCase.trace) ? activeCase.trace.filter(row => Number.isFinite(row.t_s)).sort((a, b) => a.t_s - b.t_s) : [];
    if (!trace.length) throw new Error('The selected case has no recorded trace samples.');
    summary(); events(); detailedSummary();
    $('steps-link').href = resultDirectory + encodeURIComponent(activeCase.id) + (initialRun ? '.csv' : '-steps.csv.gz');
    $('steps-link').textContent = initialRun ? `Sparse display samples · ${activeCase.id} CSV ↗` : `Exact steps · ${activeCase.id} CSV.gz ↗`;
    $('timeline').min = trace[0].t_s; $('timeline').max = trace[trace.length - 1].t_s; $('timeline').step = 'any';
    $('timeline').disabled = trace.length < 2; $('play').disabled = trace.length < 2;
    $('range-start').textContent = elapsed(trace[0].t_s); $('range-end').textContent = elapsed(trace[trace.length - 1].t_s);
    charts = [
      chart('power-chart', [{ value: r => r.solar_w, cls: 'solar-line', color: '#bf7810' }, { value: r => r.load_w, cls: 'load-line', color: '#b95535' }]),
      chart('energy-chart', [{ value: r => r.battery_wh, cls: 'battery-line', color: '#23664e' }, { value: r => r.distance_m, cls: 'distance-line', color: '#497f9e' }], { dual: true, leftUnit: 'Wh', rightUnit: 'm' }),
      routeChart()
    ];
    replayTime = trace[0].t_s; updateSample(0);
    $('load-status').className = 'notice loaded';
    $('load-status').textContent = `Recorded evidence loaded · ${data.cases.length} cases · ${trace.length.toLocaleString('en-US')} samples in ${activeCase.label || activeCase.id}. Replay only; no new simulation.`;
    $('power-svg-desc').textContent = `Solar input and requested electrical load for ${activeCase.label || activeCase.id}, covering ${elapsed(trace[0].t_s)} to ${elapsed(trace[trace.length - 1].t_s)}. Read the selected sample values above and exact integration steps in the linked CSV.gz.`;
    $('energy-svg-desc').textContent = `Battery energy on the left axis in watt-hours; accumulated distance on the right axis in meters. ${activeCase.label || activeCase.id}. Current sample values appear above; complete data are linked as raw JSON.`;
  }
  $('play').addEventListener('click', () => {
    if (playing) { stop(); return; }
    if (index === trace.length - 1) { replayTime = trace[0].t_s; updateSample(0); }
    else replayTime = trace[index].t_s;
    playing = true; lastFrame = performance.now(); $('play').textContent = 'Pause replay'; $('play').setAttribute('aria-pressed', 'true'); frame = requestAnimationFrame(tick);
  });
  $('timeline').addEventListener('input', () => { stop(); replayTime = Number($('timeline').value); updateSample(nearestIndex(replayTime)); });
  document.addEventListener('visibilitychange', () => { if (document.hidden) stop(); });
  $('case-select').addEventListener('change', () => { try { selectCase(); } catch (error) { fail(error); } });
  const descriptions = { mission: 'The full recorded mission: power, progress and state transitions on one timeline.', power: 'Electrical supply and demand from the same recorded case. Compare solar input, load, final storage and unserved energy.', climbing: 'The recorded terrain profile and progress. Watch cumulative ascent and instantaneous motor load as the rover advances or stops.' };
  document.querySelectorAll('.views [data-view]').forEach(button => button.addEventListener('click', () => {
    document.body.dataset.view = button.dataset.view;
    document.querySelectorAll('.views [data-view]').forEach(item => { const selected = item === button; item.classList.toggle('active', selected); item.setAttribute('aria-pressed', String(selected)); });
    $('view-description').textContent = descriptions[button.dataset.view];
  }));
  function fail(error) {
    stop(); $('play').disabled = true; $('timeline').disabled = true;
    $('load-status').className = 'notice error';
    $('load-status').textContent = `Replay unavailable: ${error.message} Serve this repository over HTTP and confirm the selected results package contains viewer-data.json. The raw evidence link remains available.`;
  }
  fetch(source).then(response => {
    if (!response.ok) throw new Error(`Evidence request returned HTTP ${response.status}.`);
    return response.json();
  }).then(loaded => {
    data = loaded;
    if (!Array.isArray(data.cases) || !data.cases.length) throw new Error('No recorded cases found in the evidence file.');
    $('case-select').replaceChildren(...data.cases.map(c => { const option = document.createElement('option'); option.value = c.id; option.textContent = c.label || c.id; return option; }));
    $('case-select').disabled = false;
    $('scope-text').textContent = typeof data.scope === 'string' ? data.scope : 'Recorded uncalibrated mission simulation.';
    if (Array.isArray(data.assumptions) && data.assumptions.length) $('assumptions').replaceChildren(...data.assumptions.map(item => textNode('li', item)));
    selectCase();
  }).catch(fail);
})();
