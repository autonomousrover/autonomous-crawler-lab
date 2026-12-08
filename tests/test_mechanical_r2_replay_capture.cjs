const assert = require('node:assert/strict');
const {createHash, webcrypto} = require('node:crypto');
const {runInNewContext} = require('node:vm');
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

function fakeBrowser(fixtures, {badPng, overflow = false, externalNavigation = false, badState,
  proofDefect, proofDefectViewport} = {}) {
  const inputBytes = new Map(fixtures.flatMap(x => [...x.inputs]));
  const seen = {launch: [], contexts: [], interactions: [], screenshots: [], browserClosed: 0};
  function newContext(options) {
    const record = {options, closed: false, handler: null, requests: []};
    seen.contexts.push(record);
    let active, current, filter = '';
    const viewportName = options.viewport.width === mobile.width ? 'mobile' : 'desktop';
    const defect = !proofDefectViewport || proofDefectViewport === viewportName ? proofDefect : undefined;
    const idle = () => ({state: 'idle', bytes: null, sha256: null, visible: true,
      text: 'Ready to re-fetch the original gzip.'});
    let proof = idle();
    async function request(url, fromClick = false) {
      const relative = new URL(url).pathname.slice(1);
      let content = inputBytes.get(relative);
      if (fromClick && defect === 'tampered-response') content = Buffer.from('tampered');
      if (fromClick && defect === 'near-eof-tamper') {
        content = Buffer.from(content);
        content[content.length - 2] ^= 1;
      }
      const response = makeRoute(url, {content});
      await record.handler(response.route);
      record.requests.push({path: relative, fromClick});
      if (!fromClick) assert.equal(response.observed.fulfilled.length, 1, url);
    }
    async function clickProof() {
      seen.interactions.push('#verify-proof');
      const expected = active.spec.interactive_proof;
      proof = {state: 'verifying', bytes: null, sha256: null, visible: true, text: 'Fetching'};
      if (defect !== 'no-request') await request(origin + '/' + expected.path, true);
      if (defect === 'duplicate-request') await request(origin + '/' + expected.path, true);
      proof = {
        state: defect === 'failed-status' ? 'failed' : 'verified',
        bytes: String(expected.bytes + Number(defect === 'wrong-bytes')),
        sha256: defect === 'wrong-hash' ? '0'.repeat(64) : expected.sha256,
        visible: defect !== 'invisible',
        text: defect === 'forged-text' ? 'Already verified' :
          (active.spec.stage === 'mechanical-pcb8-local-trim-070'
            ? 'Verified original attempted manifest · ' : 'Verified original clip census · ')
          + expected.bytes + ' bytes · SHA-256 ' + expected.sha256,
      };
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
        await Promise.all(urls.map(url => request(url)));
      },
      locator(selector) {
        if (active?.spec.interactive_proof) {
          if (selector === '#reset') return {isVisible: async () => true, click: async () => {
            seen.interactions.push('#reset');
            if (defect !== 'bad-reset') filter = '';
            proof = defect === 'uncleared-reset' ? {...idle(), bytes: '7202'} : idle();
          }};
          if (selector === '#verify-proof') return {isVisible: async () => true, click: clickProof};
          if (selector === '#proof-status') return {
            isVisible: async () => proof.visible,
            textContent: async () => proof.text,
            getAttribute: async key => ({'data-state': proof.state, 'data-bytes': proof.bytes,
              'data-sha256': proof.sha256})[key] ?? null,
          };
        }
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
      manifest: {...(options.mode ? {mode: options.mode} : {}), desktop_viewport: desktop,
        mobile_overflow_only: {stage_suffix: options.mobileSuffix || '063', ...mobile},
        replays: fixtures.map(x => x.spec)},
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

const topologyCaptureMode = 'capture-pcb8-topology069-attempt01';

function topologyFixture(mode = topologyCaptureMode) {
  const manifest = JSON.parse(fs.readFileSync(path.resolve(
    __dirname, '../configs/dispatch/' + mode + '-manifest.json')));
  const [spec] = manifest.replays;
  const inputs = new Map([...spec.viewer_inputs, ...spec.raw_fetch_inputs].map(row => [
    row.path, fs.readFileSync(path.resolve(__dirname, '..', row.path)),
  ]));
  return {spec, inputs, data: JSON.parse(inputs.get(spec.viewer_inputs[1].path))};
}

test('069 exercises the real reset and proof button contract in each synthetic browser context', async () => {
  const capture = api('captureReplays');
  const fixture = topologyFixture();
  const expected = {...fixture.spec.interactive_proof, status: 'verified', verified_requests: 1};
  await harness({fixtures: [fixture], mode: topologyCaptureMode, mobileSuffix: '069'}, async (setup, seen) => {
    const audit = await capture(setup);
    assert.equal(audit.status, 'passed');
    assert.deepEqual(seen.interactions, ['Failed E5 criterion', '#reset', '#verify-proof',
      'Failed E5 criterion', '#reset', '#verify-proof']);
    assert.deepEqual(seen.contexts.map(x => x.options.viewport), [desktop, mobile]);
    for (const ctx of seen.contexts) {
      assert.equal(ctx.requests.filter(x => x.fromClick).length, 1);
      assert.equal(ctx.requests.find(x => x.fromClick).path, expected.path);
      assert.ok(ctx.requests.some(x => !x.fromClick && x.path === expected.path));
      assert.equal(ctx.closed, true);
    }
    assert.deepEqual(audit.controls.map(x => [x.mobile, x.reset_method, x.interactive_proof]),
      [[false, 'button', expected], [true, 'button', expected]]);
    assert.equal(seen.screenshots.length, 1);
    assert.equal(audit.captures[0].path, '069-desktop.png');
    assert.equal(seen.browserClosed, 1);
  });
});

test('069 rejects proof control defects and stale or forged verification even after static prefetch', async () => {
  const capture = api('captureReplays');
  const fixtures = [topologyFixture()];
  for (const proofDefect of ['bad-reset', 'uncleared-reset', 'no-request', 'duplicate-request',
    'wrong-bytes', 'wrong-hash', 'invisible', 'forged-text', 'failed-status', 'tampered-response']) {
    await harness({fixtures, mode: topologyCaptureMode, mobileSuffix: '069', proofDefect}, async (setup, seen) => {
      await assert.rejects(capture(setup), /proof|reset|census|replay bytes/i);
      assert.equal(seen.screenshots.length, 0, proofDefect);
      const audit = JSON.parse(await fsp.readFile(path.join(setup.outputDirectory, 'capture-audit.json')));
      assert.equal(audit.status, 'failed', proofDefect);
      assert.equal(seen.browserClosed, 1);
      assert.equal(seen.contexts.every(x => x.closed), true);
    });
  }
});

test('069 cannot reuse the desktop proof in the independent mobile context', async () => {
  const capture = api('captureReplays');
  const fixtures = [topologyFixture()];
  await harness({fixtures, mode: topologyCaptureMode, mobileSuffix: '069',
    proofDefect: 'no-request', proofDefectViewport: 'mobile'}, async (setup, seen) => {
    await assert.rejects(capture(setup), /proof|census/i);
    assert.equal(seen.screenshots.length, 1);
    const audit = JSON.parse(await fsp.readFile(path.join(setup.outputDirectory, 'capture-audit.json')));
    assert.equal(audit.status, 'failed');
    assert.deepEqual(audit.controls.map(x => x.mobile), [false]);
    assert.equal(audit.captures.length, 1);
    const [retained] = audit.captures;
    assert.equal(retained.path, '069-desktop.png');
    const png = await fsp.readFile(path.join(setup.outputDirectory, retained.path));
    assert.deepEqual(png, pngHeader(desktop.width, desktop.height + 120));
    assert.equal(retained.bytes, png.length);
    assert.equal(retained.sha256, sha(png));
    assert.equal(seen.contexts.every(x => x.closed), true);
  });
});

const localTrimCaptureMode = 'capture-pcb8-local-trim070-attempt01';

test('070 exercises the real reset and proof button contract in each synthetic browser context', async () => {
  const capture = api('captureReplays');
  const fixture = topologyFixture(localTrimCaptureMode);
  const expected = {...fixture.spec.interactive_proof, status: 'verified', verified_requests: 1};
  await harness({fixtures: [fixture], mode: localTrimCaptureMode, mobileSuffix: '070'}, async (setup, seen) => {
    const audit = await capture(setup);
    assert.equal(audit.status, 'passed');
    assert.deepEqual(seen.interactions, ['E6 exact UV closure', '#reset', '#verify-proof',
      'E6 exact UV closure', '#reset', '#verify-proof']);
    assert.deepEqual(seen.contexts.map(x => x.options.viewport), [desktop, mobile]);
    for (const ctx of seen.contexts) {
      assert.equal(ctx.requests.filter(x => x.fromClick).length, 1);
      assert.equal(ctx.requests.find(x => x.fromClick).path, expected.path);
      assert.ok(ctx.requests.some(x => !x.fromClick && x.path === expected.path));
      assert.equal(ctx.closed, true);
    }
    assert.deepEqual(audit.controls.map(x => [x.mobile, x.reset_method, x.interactive_proof]),
      [[false, 'button', expected], [true, 'button', expected]]);
    assert.equal(seen.screenshots.length, 1);
    assert.equal(audit.captures[0].path, '070-desktop.png');
    assert.equal(seen.browserClosed, 1);
  });
});

test('070 rejects proof control defects and stale or forged verification even after static prefetch', async () => {
  const capture = api('captureReplays');
  const fixtures = [topologyFixture(localTrimCaptureMode)];
  for (const proofDefect of ['bad-reset', 'uncleared-reset', 'no-request', 'duplicate-request',
    'wrong-bytes', 'wrong-hash', 'invisible', 'forged-text', 'failed-status', 'near-eof-tamper']) {
    await harness({fixtures, mode: localTrimCaptureMode, mobileSuffix: '070', proofDefect}, async (setup, seen) => {
      await assert.rejects(capture(setup), /proof|reset|census|replay bytes/i);
      assert.equal(seen.screenshots.length, 0, proofDefect);
      const audit = JSON.parse(await fsp.readFile(path.join(setup.outputDirectory, 'capture-audit.json')));
      assert.equal(audit.status, 'failed', proofDefect);
      assert.equal(seen.browserClosed, 1);
      assert.equal(seen.contexts.every(x => x.closed), true);
    });
  }
});

test('070 cannot reuse the desktop proof in the independent mobile context', async () => {
  const capture = api('captureReplays');
  const fixtures = [topologyFixture(localTrimCaptureMode)];
  await harness({fixtures, mode: localTrimCaptureMode, mobileSuffix: '070',
    proofDefect: 'no-request', proofDefectViewport: 'mobile'}, async (setup, seen) => {
    await assert.rejects(capture(setup), /proof|census/i);
    assert.equal(seen.screenshots.length, 1);
    const audit = JSON.parse(await fsp.readFile(path.join(setup.outputDirectory, 'capture-audit.json')));
    assert.equal(audit.status, 'failed');
    assert.deepEqual(audit.controls.map(x => x.mobile), [false]);
    assert.equal(audit.captures.length, 1);
    const [retained] = audit.captures;
    assert.equal(retained.path, '070-desktop.png');
    const png = await fsp.readFile(path.join(setup.outputDirectory, retained.path));
    assert.deepEqual(png, pngHeader(desktop.width, desktop.height + 120));
    assert.equal(retained.bytes, png.length);
    assert.equal(retained.sha256, sha(png));
    assert.equal(seen.contexts.every(x => x.closed), true);
  });
});

test('070 frozen viewer re-fetches and hashes the full attempted manifest from its proof handler', async () => {
  const fixture = topologyFixture(localTrimCaptureMode);
  const [page] = fixture.spec.viewer_inputs;
  const html = fixture.inputs.get(page.path);
  assert.equal(sha(html), page.sha256);
  const source = html.toString().match(/<script type="module">([\s\S]*?)<\/script>/)[1];
  const calls = [], digestLengths = [], elements = new Map();
  const element = () => ({
    dataset: {}, listeners: new Map(), value: '', hidden: true,
    addEventListener(name, callback) { this.listeners.set(name, callback); },
    append() {}, add() {}, replaceChildren() {}, focus() {},
  });
  const getElementById = id => {
    if (!elements.has(id)) elements.set(id, element());
    return elements.get(id);
  };
  const base = path.posix.dirname(page.path);
  let corrupt = false;
  await runInNewContext('(async () => {' + source + '})()', {
    document: {getElementById, createElement: element},
    Option: class {}, TextDecoder,
    fetch: async (url, options) => {
      calls.push({url, cache: options.cache, redirect: options.redirect});
      const body = Buffer.from(fixture.inputs.get(path.posix.normalize(path.posix.join(base, url))));
      if (corrupt) body[body.length - 2] ^= 1;
      return {ok: true, arrayBuffer: async () =>
        body.buffer.slice(body.byteOffset, body.byteOffset + body.byteLength)};
    },
    crypto: {subtle: {digest: (algorithm, bytes) => {
      assert.equal(algorithm, 'SHA-256');
      digestLengths.push(bytes.byteLength);
      return webcrypto.subtle.digest(algorithm, bytes);
    }}},
  });
  assert.match(getElementById('status').textContent, /8 of 8 observations/);
  const status = getElementById('proof-status');
  const click = getElementById('verify-proof').listeners.get('click');
  const reset = getElementById('reset').listeners.get('click');
  assert.equal(typeof click, 'function');
  for (const changed of [false, true]) {
    reset();
    assert.deepEqual(status.dataset, {state: 'idle'});
    corrupt = changed;
    calls.length = digestLengths.length = 0;
    await click();
    assert.deepEqual(calls, [{url: '../attempt01/attempted-manifest.json.gz', cache: 'no-store', redirect: 'error'}]);
    assert.deepEqual(digestLengths, [47775]);
    if (changed) {
      assert.deepEqual(status.dataset, {state: 'failed'});
      assert.match(status.textContent, /^Proof failed · Raw evidence integrity mismatch/);
    } else {
      const {sha256} = fixture.spec.interactive_proof;
      assert.deepEqual(status.dataset, {state: 'verified', bytes: '47775', sha256});
      assert.equal(status.textContent, 'Verified original attempted manifest · 47775 bytes · SHA-256 ' + sha256);
    }
  }
});
