const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { test } = require('node:test');
const vm = require('node:vm');

const app = fs.readFileSync(path.join(__dirname, '../web/mechanical-r2/app.js'), 'utf8');
const nominal = 'nominal-selected';
const tolerance = 'worst-supplier-print-tolerance';
const service = 'service-extraction';
const comparator = 'commercial-comparator';

function viewer({ realGeometry = false } = {}) {
  class Element {
    children = [];
    dataset = {};
    textContent = '';
    value = '';
    append(...children) { this.children.push(...children); }
    replaceChildren(...children) {
      this.children = children;
      this.value = children[0]?.value ?? this.value;
    }
    addEventListener(name, listener) { this['on' + name] = listener; }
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
  const geometries = [];
  let readModel, failingGeometry;
  class Geometry {
    attributes = {};
    disposalCount = 0;
    constructor() {
      if (geometries.length === failingGeometry) {
        failingGeometry = undefined;
        throw Error('Synthetic geometry allocation failed');
      }
      geometries.push(this);
    }
    setAttribute(name, value) { this.attributes[name] = value; }
    setIndex(index) { this.index = index; }
    computeVertexNormals() { this.attributes.normal = { values: [0, 0, 1] }; }
    computeBoundingBox() { this.boundingBox = new Box(); }
    dispose() { this.disposalCount++; }
  }
  class Box {
    min = { z: 0 };
    max = { z: 1 };
    clone() { return new Box(); }
    translate() { return this; }
    union() {}
    isEmpty() { return false; }
  }
  const meshRecord = (id, group, layer) => ({
    id, group, layer, role: 'printed',
    vertices: [[0, 0, 0], [1, 0, 0], [0, 1, 0]],
    triangles: [[0, 1, 2]],
    bounds_mm: [[0, 0, 0], [1, 1, 0]],
    ...(group === 'battery' ? { mpn: 'GEA352S60X6GT', reference: 'BT1' } : {}),
  });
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
      [comparator]: { report: 'comparator.json', pass: false, checks: {} },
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
    THREE: {
      REVISION: 'test',
      BufferGeometry: Geometry,
      Float32BufferAttribute: class { constructor(values) { this.array = new Float32Array(values); } },
      Box3: Box,
      MeshStandardMaterial: class {
        disposalCount = 0;
        emissive = { value: 0, set: value => { this.emissive.value = value; } };
        dispose() { this.disposalCount++; }
      },
      Mesh: class {
        position = { z: 0 };
        constructor(geometry, material) { this.geometry = geometry; this.material = material; }
      },
    },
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
    realGeometry,
    observeModel: reader => { readModel = reader; },
    recordCall: (...args) => calls.push(args),
  };

  // Stub WebGL and record inputs while exercising the real startup and DOM handlers.
  const browserHarness = String.raw`
    if (realGeometry) {
      initialize = () => {
        scene = { add() {}, remove() {} };
        clip = {};
      };
      reset = () => {};
      observeModel(() => ({ model, groups, selected }));
    } else {
      initialize = () => {};
      build = records => {
        model = records.map(userData => ({ userData }));
        groups = Object.fromEntries(records.map(record => [record.group, { checked: true }]));
      };
      preset = name => recordCall('preset', name);
      inspect = id => recordCall('inspect', id);
    }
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
    objects: [meshRecord('battery/BT1', 'battery', 0), meshRecord('frame/base', 'frame', 2)],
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
  return { element, calls, errors, requests, startup, tick, finishMesh, start, select, clickBattery,
    counts, geometries, modelState: () => readModel(), meshRecord,
    failGeometryBuildAfter: successful => { failingGeometry = geometries.length + successful; } };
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

test('shared-mesh cases reuse geometry while resetting view and inspection state', async () => {
  const v = viewer({ realGeometry: true });
  await v.start();
  assert.equal(v.errors.length, 0);
  const initial = Array.from(v.modelState().model);
  assert.deepEqual(initial.map(item => item.userData.id), ['battery/BT1', 'frame/base']);
  const attributes = initial.map(item => [item.geometry.attributes.position,
    item.geometry.index, item.geometry.attributes.normal]);

  for (const [key, report, errors] of [[nominal, 'nominal.json', 1],
                                      [tolerance, 'tolerance.json', 2],
                                      [service, 'service.json', 3]]) {
    v.element('item').value = 'battery/BT1';
    v.element('item').onchange({ target: v.element('item') });
    const group = v.modelState().groups.battery;
    group.checked = false;
    group.onchange();
    v.element('section').value = '20';
    v.element('explode').value = '50';
    const load = v.select(key);
    v.requests.get(report).shift().resolve({ pairs: { errors: Array(errors) } });
    assert.equal(await load, true);
    assert.match(v.element('status').textContent, new RegExp('^Recorded case · ' + key + ' ·'));
    assert.equal(v.counts()['Native pair-query errors'], errors);
    assert.equal(v.element('outcome').dataset.pass, key === service);
    assert.equal(v.element('section').value, '100');
    assert.equal(v.element('explode').value, '0');
    const state = v.modelState();
    assert.equal(state.groups.battery.checked, true);
    assert.equal(state.selected?.userData.id, key === service ? 'battery/BT1' : undefined);
    assert.equal(state.model[0].material.emissive.value, key === service ? 0x57330c : 0);
    const properties = v.element('properties').children.map(child => child.textContent);
    assert.equal(properties.includes('GEA352S60X6GT'), key === service);
    assert.equal(v.geometries.length, initial.length, 'Shared case should not build new geometry');
    for (const [i, object] of Array.from(state.model).entries()) {
      assert.equal(object.geometry.attributes.position, attributes[i][0]);
      assert.equal(object.geometry.index, attributes[i][1]);
      assert.equal(object.geometry.attributes.normal, attributes[i][2]);
      assert.equal(object.geometry.disposalCount, 0);
      assert.equal(object.material.disposalCount, 0);
    }
  }

  const load = v.select(comparator);
  v.requests.get('comparator.json').shift().resolve({});
  v.requests.get('cases/' + comparator + '.mesh.json.gz').shift().resolve({
    objects: [v.meshRecord('comparison/hammond', 'comparison', 1)],
  });
  assert.equal(await load, true);
  assert.deepEqual(Array.from(v.modelState().model, item => item.userData.id),
    ['battery/BT1', 'comparison/hammond']);
  assert.equal(v.geometries.length, initial.length + 2);
  for (const object of initial) {
    assert.equal(object.geometry.disposalCount, 1);
    assert.equal(object.material.disposalCount, 1);
  }
  assert.equal(v.modelState().selected, undefined);
  assert.equal(v.errors.length, 0);
});

test('returning to the nominal case restores geometry after a partial comparator build', async () => {
  const v = viewer({ realGeometry: true });
  await v.start();
  const nominalObjects = Array.from(v.modelState().model);
  assert.deepEqual(nominalObjects.map(item => item.userData.id), ['battery/BT1', 'frame/base']);

  v.failGeometryBuildAfter(1);
  const failed = v.select(comparator);
  v.requests.get('comparator.json').shift().resolve({});
  v.requests.get('cases/' + comparator + '.mesh.json.gz').shift().resolve({
    objects: [v.meshRecord('comparison/hammond', 'comparison', 1)],
  });
  assert.equal(await failed, false);
  assert.match(v.element('status').textContent, /Synthetic geometry allocation failed/);
  assert.equal(Object.hasOwn(v.element('outcome').dataset, 'pass'), false);
  assert.deepEqual(Array.from(v.modelState().model, item => item.userData.id), ['battery/BT1']);
  const partial = v.modelState().model[0];
  for (const object of nominalObjects) assert.equal(object.geometry.disposalCount, 1);

  const recovered = v.select(nominal);
  v.requests.get('nominal.json').shift().resolve({ pairs: { errors: [] } });
  assert.equal(await recovered, true);
  assert.deepEqual(Array.from(v.modelState().model, item => item.userData.id),
    ['battery/BT1', 'frame/base'], 'Recovered nominal must rebuild the complete scene');
  assert.equal(partial.geometry.disposalCount, 1);
  assert.equal(partial.material.disposalCount, 1);
  assert.equal(v.modelState().groups.frame.checked, true);
  assert.match(v.element('status').textContent, /^Recorded case · nominal-selected ·/);
  assert.equal(v.element('outcome').dataset.pass, false);
  assert.equal(v.counts()['Native pair-query errors'], 0);
  assert.equal(v.errors.length, 1);
});
