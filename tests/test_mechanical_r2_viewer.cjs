const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { test } = require('node:test');
const vm = require('node:vm');

const app = fs.readFileSync(path.join(__dirname, '../web/mechanical-r2/app.js'), 'utf8');
const nominal = 'nominal-selected';
const tolerance = 'worst-supplier-print-tolerance';
const service = 'service-extraction';

function viewer() {
  class Element {
    children = [];
    dataset = {};
    textContent = '';
    value = '';
    append(...children) { this.children.push(...children); }
    replaceChildren(...children) { this.children = children; }
    add(option) {
      if (!this.children.length) this.value = option.value;
      this.append(option);
    }
    focus() { this.focused = true; }
    scrollIntoView() {}
  }

  const elements = new Map();
  const element = id => {
    if (!elements.has(id)) elements.set(id, new Element());
    return elements.get(id);
  };
  const calls = [];
  const requests = new Map();
  const errors = [];
  const summary = {
    stage: '056',
    limits: [],
    reference_count: 1,
    station_count: 1,
    outside_envelopes: {},
    cases: {
      [nominal]: { report: 'nominal.json', pass: false, checks: {}, collisions: 3, invalid: 0 },
      [tolerance]: { report: 'tolerance.json', pass: false, checks: {} },
      [service]: { report: 'service.json', pass: true, checks: {} },
    },
  };
  const fixtures = {
    'report.json': summary,
    'inventory.json': { BT1: { instances: ['battery/BT1'] } },
    'cut-schedule.json': {},
    'unit-schedule.json': {},
    'manifest.json': { run_id: '056-run-01', stage_id: '056' },
  };
  const context = {
    URL,
    THREE: { REVISION: 'test' },
    Option: class { constructor(text, value) { this.value = value; } },
    document: {
      getElementById: element,
      createElement: () => new Element(),
      createDocumentFragment: () => new Element(),
      querySelectorAll: () => [],
    },
    console: { error: error => errors.push(error) },
    requests,
    fixtures,
    recordCall: (...args) => calls.push(args),
  };

  // Stub WebGL and record inputs while exercising the real startup and DOM handlers.
  const browserHarness = String.raw`
    initialize = () => {};
    build = records => {
      model = records.map(userData => ({ userData }));
      groups = Object.fromEntries(records.map(record => [record.group, { checked: true }]));
    };
    preset = name => recordCall('preset', name);
    inspect = id => recordCall('inspect', id);
    get = name => {
      if (Object.hasOwn(fixtures, name)) return Promise.resolve(fixtures[name]);
      return new Promise((resolve, reject) => {
        if (!requests.has(name)) requests.set(name, []);
        requests.get(name).push({ resolve, reject });
      });
    };
  `;
  const script = app
    .replace(/^import .*;\n/gm, '')
    .replace('import.meta.url', "'https://viewer.test/web/mechanical-r2/app.js'")
    .replace('\ntry{\n const [report,inventory', '\n' + browserHarness + '\ntry{\n const [report,inventory');
  const startup = vm.runInNewContext('(async () => {\n' + script + '\n})()', context);

  const tick = () => new Promise(resolve => setImmediate(resolve));
  const finishMesh = () => requests.get('mesh.json.gz').shift().resolve({
    objects: [{ id: 'battery/BT1', group: 'battery' }, { id: 'frame/base', group: 'frame' }],
  });
  async function start() {
    await tick();
    finishMesh();
    await tick();
    requests.get('nominal.json').shift().resolve({ pairs: { errors: Array(245) } });
    await startup;
  }
  function select(key) {
    element('case').value = key;
    return element('case').onchange?.();
  }
  function clickBattery() {
    return element('rows').children[0].children[0].children[0].children[0].onclick();
  }
  function counts() {
    const children = element('counts').children;
    return Object.fromEntries(children.filter((_, i) => i % 2 === 0)
      .map((label, i) => [label.textContent, children[2 * i + 1].textContent]));
  }
  return { element, calls, errors, requests, startup, tick, finishMesh, start, select, clickBattery, counts };
}

test('a startup selection supersedes initial loading while the base mesh is pending', async () => {
  const v = viewer();
  await v.tick();
  v.select(service);
  assert.equal(v.requests.get('service.json')?.length, 1);
  v.requests.get('service.json').shift().resolve({});
  v.finishMesh();
  v.requests.get('nominal.json').shift().resolve({ pairs: { errors: Array(245) } });
  await v.startup;
  await v.tick();
  assert.match(v.element('status').textContent, /^Recorded case · service-extraction ·/);
  assert.equal(v.element('outcome').dataset.pass, true);
});

test('a stale report rejection leaves the newer case visible', async () => {
  const v = viewer();
  await v.start();
  assert.equal(v.element('record-identity').textContent, 'Engineering record / 056-run-01');
  assert.match(v.element('origin').textContent, /^056 · /);
  assert.equal(v.counts()['Native pair-query errors'], 245);
  assert.equal(v.counts()['Unintended overlaps'], 3);
  assert.equal(v.counts()['Invalid solids'], 0);
  const old = v.select(tolerance);
  const newer = v.select(service);
  v.requests.get('service.json').shift().resolve({});
  await newer;
  v.requests.get('tolerance.json').shift().reject(Error('stale request'));
  await old;
  assert.match(v.element('status').textContent, /^Recorded case · service-extraction ·/);
  assert.equal(v.element('outcome').dataset.pass, true);
  assert.equal(Object.hasOwn(v.counts(), 'Native pair-query errors'), false);
  assert.equal(v.errors.length, 0);
});

test('inventory waits for a pending nominal case before isolating an object', async () => {
  const v = viewer();
  await v.start();
  const pending = v.select(nominal);
  v.calls.length = 0;
  const clicked = v.clickBattery();
  await v.tick();
  assert.equal(v.calls.length, 0);
  assert.equal(v.requests.get('nominal.json').length, 1);
  v.requests.get('nominal.json').shift().resolve({ pairs: { errors: [] } });
  await pending;
  await clicked;
  assert.deepEqual(v.calls.at(-1), ['inspect', 'battery/BT1']);
  assert.equal(v.element('item').focused, true);
  assert.equal(v.counts()['Native pair-query errors'], 0);
});

test('inventory ignores its pending nominal request after another case is selected', async () => {
  const v = viewer();
  await v.start();
  const alternate = v.select(service);
  v.requests.get('service.json').shift().resolve({});
  await alternate;
  const clicked = v.clickBattery();
  const newer = v.select(tolerance);
  v.requests.get('tolerance.json').shift().resolve({});
  await newer;
  v.calls.length = 0;
  v.requests.get('nominal.json').shift().resolve({ pairs: { errors: [] } });
  await clicked;
  assert.deepEqual(v.calls, []);
  assert.equal(v.element('item').focused, undefined);
  assert.match(v.element('status').textContent, /^Recorded case · worst-supplier-print-tolerance ·/);
});
