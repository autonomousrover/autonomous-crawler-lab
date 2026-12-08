const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const {createHash} = require('node:crypto');
const fs = require('node:fs/promises');
const http = require('node:http');
const path = require('node:path');
const vm = require('node:vm');
const {chromium} = require('playwright-core');
const {installVerifiedRoutes} = require('../tools/capture_mechanical_r2_system.cjs');

const digest = bytes => createHash('sha256').update(bytes).digest('hex');

async function checkCleanupFaults() {
  const script = await fs.readFile(path.resolve(__dirname, '../tools/capture_mechanical_r2_system.cjs'), 'utf8');
  const captureError = Error('Capture setup failed');
  const auditError = Error('Exclusive audit write failed');
  const module = {exports: {}};
  let auditAttempted = false, browserClosed = false;
  const dependencies = {
    'node:fs/promises': {
      mkdir: async () => {},
      writeFile: async (_path, data, options) => {
        assert.equal(options.flag, 'wx');
        assert.match(JSON.parse(data).error, /Capture setup failed/);
        auditAttempted = true;
        throw auditError;
      },
    },
    'node:child_process': {execFileSync: () => 'fixture-commit'},
    'playwright-core': {chromium: {launch: async () => ({
      newContext: async () => { throw captureError; },
      close: async () => { browserClosed = true; },
    })}},
  };
  const requireFixture = name => dependencies[name] || require(name);
  const capture = vm.runInNewContext(script + '\nmain', {
    require: requireFixture, module, URL,
    process: {argv: ['node', 'capture', 'http://127.0.0.1/index.html', '.tools/mock-capture', 'mock-browser'], cwd: process.cwd},
  });
  const observed = await capture().catch(error => error);
  assert.ok(auditAttempted);
  assert.ok(browserClosed, 'Chromium must close even when the audit write fails');
  assert.deepEqual(Array.from(observed.errors), [captureError, auditError]);

  let handler, aborted = false;
  const context = {route: async (_pattern, callback) => { handler = callback; }};
  const transport = await installVerifiedRoutes(context, 'http://127.0.0.1', 'fixture-commit', process.cwd());
  const disposalError = Error('API response disposal failed');
  await handler({
    request: () => ({url: () => 'http://127.0.0.1/redirect'}),
    fetch: async () => ({status: () => 302, dispose: async () => { throw disposalError; }}),
    abort: async () => { aborted = true; },
  });
  assert.ok(aborted);
  assert.match(transport.failures[0].message, /Unexpected redirect/);
  assert.equal(transport.cleanupFailures[0], disposalError);
  console.log('Verified Chromium closes after audit write failure and response disposal preserves the request failure.');
}

async function main() {
  const executable = process.argv[2];
  assert.ok(executable, 'Pass the headless Chromium executable');
  await checkCleanupFaults();
  const fixture = await fs.mkdtemp(path.resolve('.tools', 'capture-transport-'));
  const large = Buffer.alloc(65 * 1024 * 1024 + 17, 0xa7);
  const bom = Buffer.from([0xef, 0xbb, 0xbf, 0x00, 0xff, 0x61]);
  const files = new Map([
    ['/index.html', Buffer.from('<!doctype html><title>Transport test</title>')],
    ['/large.bin', large],
    ['/bom.bin', bom],
    ['/tampered.bin', bom],
    ['/redirect.bin', bom],
  ]);
  let browser, server, external;
  const listen = async server => {
    await new Promise((resolve, reject) => {
      server.once('error', reject);
      server.listen(0, '127.0.0.1', resolve);
    });
    return 'http://127.0.0.1:' + server.address().port;
  };
  try {
    const git = (...args) => execFileSync('git', args, {
      cwd: fixture, env: {...process.env, GIT_NO_LAZY_FETCH: '1'}, stdio: ['ignore', 'pipe', 'pipe'],
    });
    git('init', '-q');
    for (const [url, bytes] of files) await fs.writeFile(path.join(fixture, url.slice(1)), bytes);
    git('add', '.');
    const tree = git('write-tree').toString().trim();
    const commit = git(
      '-c', 'user.name=Transport Fixture', '-c', 'user.email=fixture@example.invalid',
      'commit-tree', tree, '-m', 'Synthetic transport fixture',
    ).toString().trim();
    let externalHits = 0;
    external = http.createServer((_request, response) => {
      externalHits++;
      response.end('unexpected');
    });
    const externalOrigin = await listen(external);
    server = http.createServer((request, response) => {
      const relative = new URL(request.url, 'http://127.0.0.1').pathname;
      if (relative === '/redirect.bin') {
        response.writeHead(302, {location: externalOrigin + '/followed'});
        response.end();
        return;
      }
      const bytes = relative === '/tampered.bin' ? Buffer.from([0xef, 0xbb, 0xbf, 0x00, 0xfe, 0x61]) : files.get(relative);
      response.writeHead(bytes ? 200 : 404, {'content-type': relative === '/index.html' ? 'text/html' : 'application/octet-stream'});
      response.end(bytes);
    });
    const origin = await listen(server);
    browser = await chromium.launch({executablePath: executable, headless: true, chromiumSandbox: true});
    const context = await browser.newContext({serviceWorkers: 'block'});
    const transport = await installVerifiedRoutes(context, origin, commit, fixture);
    const page = await context.newPage();
    await page.goto(origin + '/index.html');
    for (const [url, expected] of [['/large.bin', large], ['/bom.bin', bom]]) {
      const received = await page.evaluate(async url => {
        const response = await fetch(url);
        if (!response.ok) throw Error('Unexpected response status ' + response.status);
        const bytes = await response.arrayBuffer();
        const hash = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes));
        return {bytes: bytes.byteLength, sha256: [...hash].map(byte => byte.toString(16).padStart(2, '0')).join('')};
      }, url);
      const sha256 = digest(expected);
      assert.deepEqual(received, {bytes: expected.length, sha256});
      assert.ok(transport.served.some(proof => proof.path === url.slice(1) && proof.sha256 === sha256));
      console.log(url, received.bytes, received.sha256);
    }
    for (const url of ['/tampered.bin', '/redirect.bin', externalOrigin + '/direct']) {
      await assert.rejects(page.evaluate(url => fetch(url).then(response => response.arrayBuffer()), url), /Failed to fetch/);
    }
    assert.equal(externalHits, 0);
    assert.deepEqual(transport.badResponses, []);
    assert.equal(transport.failures.length, 2);
    assert.match(transport.failures[0].message, /Served bytes differ from committed source: tampered.bin/);
    assert.match(transport.failures[1].message, /redirect/i);
    assert.equal(transport.served.length, 3);
    console.log('Verified 3 committed responses. Blocked tampered bytes, redirect, and direct cross-origin request.');
  } finally {
    try {
      if (browser) await browser.close();
    } finally {
      for (const listener of [server, external]) {
        if (!listener) continue;
        await new Promise(resolve => {
          listener.close(resolve);
          listener.closeAllConnections();
        });
      }
      await fs.rm(fixture, {recursive: true, force: true});
    }
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
