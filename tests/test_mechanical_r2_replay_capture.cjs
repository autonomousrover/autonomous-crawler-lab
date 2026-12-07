const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const {spawnSync} = require('node:child_process');
const fs = require('node:fs');
const fsp = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const {test} = require('node:test');

const driverPath = path.resolve(__dirname, '../tools/dispatch-mechanical-r2/replay_capture.cjs');
const driver = fs.existsSync(driverPath) ? require(driverPath) : {};
const origin = 'http://127.0.0.1:8878';
const sourceCommit = '1'.repeat(40);
const body = Buffer.from('recorded evidence');
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const rawPath = 'research/evidence/stage-058/attempt01/report.json';
const asset = (path, bytes = body) => ({path, bytes: bytes.length, sha256: sha(bytes)});

function api(name) {
  const callable = driver[name];
  assert.equal(typeof callable, 'function', 'Missing replay capture driver API: ' + name);
  return callable;
}

function makeRoute(url, {headers = {'x-source-commit': sourceCommit}, content = body, status = 200} = {}) {
  const observed = {fetches: [], aborts: 0, disposals: 0, fulfilled: []};
  const route = {
    request: () => ({url: () => url, method: () => 'GET'}),
    fetch: async options => {
      observed.fetches.push(options);
      return {
        status: () => status, url: () => url, headers: () => headers,
        body: async () => content, dispose: async () => { observed.disposals++; },
      };
    },
    fulfill: async options => { observed.fulfilled.push(options); },
    abort: async () => { observed.aborts++; },
  };
  return {route, observed};
}

test('the replay transport fulfills only exact source-header and body matches', async () => {
  const createVerifiedRoute = api('createVerifiedRoute');
  const verified = [];
  const handler = createVerifiedRoute({origin, sourceCommit, assets: [asset(rawPath)], verified});
  const {route, observed} = makeRoute(origin + '/' + rawPath);
  await handler(route);
  assert.equal(observed.fetches[0].maxRedirects, 0);
  assert.equal(observed.disposals, 1);
  assert.equal(observed.aborts, 0);
  assert.deepEqual(observed.fulfilled[0].body, body);
  assert.deepEqual(verified, [asset(rawPath)]);
});

test('an incorrect source header, tampered body or redirect fails before fulfillment', async () => {
  const createVerifiedRoute = api('createVerifiedRoute');
  for (const [options, error] of [
    [{headers: {'x-source-commit': '2'.repeat(40)}}, /source commit/i],
    [{content: Buffer.from(body).fill(0)}, /hash|bytes/i],
    [{status: 302, headers: {location: 'https://outside.invalid/'}}, /redirect|HTTP 302/i],
  ]) {
    const verified = [], failures = [];
    const handler = createVerifiedRoute({origin, sourceCommit, assets: [asset(rawPath)], verified, failures});
    const {route, observed} = makeRoute(origin + '/' + rawPath, options);
    await handler(route);
    assert.equal(observed.fetches.length, 1);
    assert.equal(observed.fulfilled.length, 0);
    assert.equal(observed.aborts, 1);
    assert.equal(observed.disposals, 1);
    assert.deepEqual(verified, []);
    assert.equal(failures.length, 1);
    assert.match(String(failures[0]), error);
  }
});

test('the replay transport never fetches external or noncanonical path aliases', async () => {
  const createVerifiedRoute = api('createVerifiedRoute');
  const handler = createVerifiedRoute({origin, sourceCommit, assets: [asset(rawPath)], verified: [], failures: []});
  assert.throws(() => createVerifiedRoute({origin, sourceCommit,
    assets: [asset('../' + rawPath)], verified: [], failures: []}), /path|escape/i);
  for (const url of [
    'https://outside.invalid/' + rawPath,
    origin + '/favicon.ico',
    origin + '/unused/../' + rawPath,
    origin + '/%2e%2e/' + rawPath,
    origin + '/' + rawPath + '?unexpected=1',
  ]) {
    const {route, observed} = makeRoute(url);
    await handler(route);
    assert.equal(observed.aborts, 1, url);
    assert.deepEqual(observed.fetches, [], url);
  }
});

function fixtureReplay(stageNumber) {
  const stage = 'mechanical-replay-fixture-' + stageNumber;
  const base = 'research/evidence/' + stage + '/visualization/';
  const raw = 'research/evidence/' + stage + '/attempt01/raw.json';
  const native_run = 12000000 + Number(stageNumber);
  const data = {
    stage, native_run, eligible_final_verdict: false,
    rows: [
      {unit: 'Reference', state: 'Recorded', finding: 'Raw reference result'},
      {unit: 'Persistent', state: 'Unresolved', finding: 'Accepted volume is null'},
    ],
    raw_sources: [{label: 'raw.json', href: '../attempt01/raw.json', sha256: sha(body)}],
  };
  const inputs = new Map([
    [base + 'replay.html', Buffer.from('recorded page')],
    [base + 'data.json', Buffer.from(JSON.stringify(data))],
    [base + 'summary.svg', Buffer.from('<svg/>')],
    [raw, body],
  ]);
  return {
    spec: {
      stage, native_run, desktop_png: stageNumber + '-desktop.png',
      representative_filter: 'Persistent', expected_rows: 2,
      viewer_inputs: [...inputs].slice(0, 3).map(([name, bytes]) => asset(name, bytes)),
      raw_fetch_inputs: [asset(raw, body)],
    }, data, inputs,
  };
}

const desktop = {width: 1440, height: 1040};
const mobile = {width: 390, height: 844};

function pngHeader(width, height) {
  // Synthetic PNG header fixture only. The hosted capture must write genuine Playwright PNG bytes.
  const bytes = Buffer.from('89504e470d0a1a0a0000000d494844520000000000000000080200000000000000', 'hex');
  bytes.writeUInt32BE(width, 16);
  bytes.writeUInt32BE(height, 20);
  return bytes;
}

function fakeBrowser(fixtures, {badPng, overflow = false, externalNavigation = false, badState} = {}) {
  const inputBytes = new Map(fixtures.flatMap(x => [...x.inputs]));
  const seen = {launch: [], contexts: [], interactions: [], screenshots: [], browserClosed: 0};
  function newContext(options) {
    const record = {options, closed: false, handler: null};
    seen.contexts.push(record);
    let active, current, filter = '';
    async function request(url) {
      const relative = new URL(url).pathname.slice(1);
      const response = makeRoute(url, {content: inputBytes.get(relative)});
      await record.handler(response.route);
      assert.equal(response.observed.fulfilled.length, 1, url);
    }
    const page = {
      async goto(url) {
        current = externalNavigation ? 'https://outside.invalid/' : url;
        active = fixtures.find(x => url.endsWith(x.spec.viewer_inputs[0].path));
        assert.ok(active);
        await request(url);
        await request(origin + '/' + active.spec.viewer_inputs[1].path);
      },
      url: () => current,
      async close() {},
      async waitForFunction() {},
      async evaluate(_fn, {urls}) {
        await Promise.all(urls.map(request));
      },
      locator(selector) {
        assert.equal(selector, '#observation');
        return {selectOption: async value => {filter = value;seen.interactions.push(value);}};
      },
      async screenshot(options) {
        assert.ok(active);
        seen.screenshots.push(options);
        if (badPng === active.spec.stage) return Buffer.alloc(0);
        const png = pngHeader(desktop.width, desktop.height + 120);
        await fsp.writeFile(options.path, png, {flag: 'wx'});
        return png;
      },
    };
    record.readState = () => {
      const rows = active.data.rows.filter(row => !filter || row.unit === filter);
      const width = options.viewport.width;
      const snapshot = {
        ready: true, nativeRunHref: 'https://github.com/pwdel/autonomous-crawler-lab/actions/runs/' + active.spec.native_run,
        rows, filter, tableVisible: true, width,
        scrollWidth: overflow && width === mobile.width ? width + 1 : width,
        rawLinks: active.data.raw_sources.map(x => ({href: new URL(x.href, current).href, sha256: x.sha256})),
        summaryHref: new URL('summary.svg', current).href,
      };
      return badState ? badState(snapshot) : snapshot;
    };
    return {
      route: async (_glob, handler) => {record.handler = handler;},
      newPage: async () => page,
      close: async () => {record.closed = true;},
    };
  }
  return {
    seen,
    chromium: {launch: async options => {
      seen.launch.push(options);
      return {version: () => '161.0.8206.0', newContext, close: async () => {seen.browserClosed++;}};
    }},
    readState: async () => seen.contexts.at(-1).readState(),
  };
}

async function harness(options, callback) {
  const directory = await fsp.mkdtemp(path.join(os.tmpdir(), 'replay-capture-contract-'));
  try {
    const stage = path.join(directory, 'stage');
    await fsp.mkdir(stage);
    const outputDirectory = path.join(stage, 'fresh-capture');
    const fixtures = options.fixtures || [fixtureReplay('058')];
    const fake = fakeBrowser(fixtures, options);
    const browserEnvironment = {TMPDIR: '/tmp/r2-fixture/scratch', TMP: '/tmp/r2-fixture/scratch',
      TEMP: '/tmp/r2-fixture/scratch'};
    const setup = {
      origin, sourceCommit, outputDirectory, outputParent: stage, browserEnvironment,
      chromium: fake.chromium, executablePath: '/reviewed/chromium',
      readState: fake.readState,
      manifest: {desktop_viewport: desktop,
        mobile_overflow_only: {stage_suffix: '063', ...mobile}, replays: fixtures.map(x => x.spec)},
    };
    await callback(setup, fake.seen);
  } finally {
    await fsp.rm(directory, {recursive: true, force: true});
  }
}

test('capture verifies the displayed run, visible raw links and filter/reset before the full-page image', async () => {
  const capture = api('captureReplays');
  await harness({}, async (setup, seen) => {
    const audit = await capture(setup);
    assert.equal(audit.status, 'passed');
    assert.deepEqual(seen.interactions, ['Persistent', '']);
    assert.equal(seen.screenshots[0].fullPage, true);
    assert.equal(seen.screenshots[0].path, path.join(setup.outputDirectory, '058-desktop.png'));
    assert.equal(audit.captures.length, 1);
    assert.deepEqual(audit.captures[0].dimensions, {width: 1440, height: 1160});
    assert.deepEqual(audit.captures[0].viewport, desktop);
    assert.equal(audit.captures[0].sha256, sha(await fsp.readFile(seen.screenshots[0].path)));
    assert.equal(audit.verifiedAssets.length, 4);
    assert.equal(seen.launch[0].headless, true);
    assert.equal(seen.launch[0].chromiumSandbox, true);
    assert.deepEqual(seen.launch[0].env, setup.browserEnvironment);
    assert.equal(seen.contexts[0].options.serviceWorkers, 'block');
    assert.equal(seen.contexts[0].closed, true);
    assert.equal(seen.browserClosed, 1);
  });
});

test('incorrect visible run, raw link or filtered row and off-origin navigation prevent capture', async () => {
  const capture = api('captureReplays');
  const cases = [
    [{badState: row => ({...row, nativeRunHref: row.nativeRunHref + 'x'})}, /run/i],
    [{badState: row => ({...row, ready: false})}, /ready|status|replay/i],
    [{badState: row => ({...row, rawLinks: []})}, /raw|link/i],
    [{badState: row => ({...row, rawLinks: row.rawLinks.map(link => ({...link, sha256: '0'.repeat(64)}))})},
      /hash|raw|link/i],
    [{badState: row => row.filter ? {...row, rows: [{unit: 'Wrong'}]} : row}, /filter|row/i],
    [{externalNavigation: true}, /origin|navigation|URL/i],
  ];
  for (const [options, diagnostic] of cases) {
    await harness(options, async (setup, seen) => {
      await assert.rejects(capture(setup), diagnostic);
      assert.equal(seen.screenshots.length, 0);
      assert.equal(seen.browserClosed, 1);
    });
  }
});

test('capture rejects missing PNG, preserves earlier output and refuses overwrite or destination escape', async () => {
  const capture = api('captureReplays');
  const first = fixtureReplay('058'), second = fixtureReplay('059');
  await harness({fixtures: [first, second], badPng: second.spec.stage}, async (setup, seen) => {
    await assert.rejects(capture(setup), /PNG|ENOENT|screenshot/i);
    const auditPath = path.join(setup.outputDirectory, 'capture-audit.json');
    const failed = await fsp.readFile(auditPath, 'utf8');
    const audit = JSON.parse(failed);
    assert.equal(audit.status, 'failed');
    assert.deepEqual(audit.captures.map(x => x.path), ['058-desktop.png']);
    assert.ok(await fsp.stat(path.join(setup.outputDirectory, '058-desktop.png')));
    assert.equal(seen.contexts.every(x => x.closed), true);
    assert.equal(seen.browserClosed, 1);
    await assert.rejects(capture(setup), /EEXIST|already exists/i);
    assert.equal(await fsp.readFile(auditPath, 'utf8'), failed);
    const outside = path.resolve(setup.outputParent, '../escape');
    await assert.rejects(capture({...setup, outputDirectory: outside}), /destination|outside/i);
    await assert.rejects(fsp.stat(outside), /ENOENT/);
    assert.equal(seen.launch.length, 1);
  });
});

test('PNG header validates full-page dimensions and rejects truncated or incorrect PNG data', () => {
  const readPngDimensions = api('readPngDimensions');
  const dimensions = {width: 1440, height: 1160};
  assert.deepEqual(readPngDimensions(pngHeader(1440, 1160), desktop), dimensions);
  assert.throws(() => readPngDimensions(Buffer.from('not a PNG'), desktop), /PNG/i);
  assert.throws(() => readPngDimensions(pngHeader(1439, 1160), desktop), /dimension|width/i);
  assert.throws(() => readPngDimensions(pngHeader(1440, 1039), desktop), /dimension|height/i);
});

test('063 checks mobile filter/reset and rejects horizontal overflow without a second PNG', async () => {
  const capture = api('captureReplays');
  const fixtures = [fixtureReplay('063')];
  await harness({fixtures}, async (setup, seen) => {
    const result = await capture(setup);
    assert.equal(result.status, 'passed');
    assert.deepEqual(seen.contexts.map(x => x.options.viewport), [desktop, mobile]);
    assert.deepEqual(seen.interactions, ['Persistent', '', 'Persistent', '']);
    assert.equal(seen.screenshots.length, 1);
  });
  await harness({fixtures, overflow: true}, async (setup, seen) => {
    await assert.rejects(capture(setup), /overflow|mobile/i);
    assert.equal(seen.screenshots.length, 1);
    assert.equal(seen.contexts.every(x => x.closed), true);
    assert.equal(seen.browserClosed, 1);
  });
});


test('the real capture CLI loads only the admitted playwright-core package', async () => {
  const directory = await fsp.mkdtemp(path.join(os.tmpdir(), 'replay-cli-contract-'));
  try {
    const packageRoot = path.join(directory, 'node_modules', 'playwright-core');
    await fsp.mkdir(packageRoot, {recursive: true});
    await fsp.writeFile(path.join(packageRoot, 'package.json'), JSON.stringify({
      name: 'playwright-core', version: '1.65.2', main: 'index.cjs',
    }));
    const sentinel = 'Pinned playwright-core launch sentinel';
    await fsp.writeFile(path.join(packageRoot, 'index.cjs'),
      'exports.chromium={launch:async()=>{throw Error(' + JSON.stringify(sentinel) + ');}};');
    const preload = path.join(directory, 'pinned-loader.cjs');
    await fsp.writeFile(preload, `
const Module = require('node:module');
const load = Module._load;
Module._load = function(request, ...args) {
  if (request === 'playwright' || request.startsWith('playwright/')) {
    throw Object.assign(Error('Unadmitted playwright package'), {code: 'MODULE_NOT_FOUND'});
  }
  if (request === 'playwright-core' || request === 'playwright-core/package.json') {
    return load.call(this, require('node:path').join(__dirname, 'node_modules', 'playwright-core',
      request.endsWith('package.json') ? 'package.json' : 'index.cjs'), ...args);
  }
  return load.call(this, request, ...args);
};
`);
    const manifestPath = path.join(directory, 'replay-plan.json');
    const output = path.join(directory, 'fresh-audit');
    await fsp.writeFile(manifestPath, JSON.stringify({
      desktop_viewport: desktop, mobile_overflow_only: {stage_suffix: '063', ...mobile},
      replays: [fixtureReplay('058').spec],
    }));
    const result = spawnSync(process.execPath, ['--require', preload, driverPath, origin,
      output, '/reviewed/chromium', manifestPath, sourceCommit], {
      cwd: directory, env: {...process.env, NODE_PATH: path.join(directory, 'node_modules'), NODE_OPTIONS: ''},
      encoding: 'utf8', timeout: 5000,
    });
    assert.ifError(result.error);
    assert.equal(result.status, 1);
    assert.match(result.stderr, new RegExp(sentinel));
    assert.doesNotMatch(result.stderr, /MODULE_NOT_FOUND|Unadmitted playwright package/);
    const audit = JSON.parse(await fsp.readFile(path.join(output, 'capture-audit.json')));
    assert.equal(audit.status, 'failed');
    assert.equal(audit.tools.playwright, '1.65.2');
    assert.match(audit.error, new RegExp(sentinel));
    assert.deepEqual(audit.captures, []);
    assert.deepEqual(await fsp.readdir(output), ['capture-audit.json']);
  } finally {
    await fsp.rm(directory, {recursive: true, force: true});
  }
});
