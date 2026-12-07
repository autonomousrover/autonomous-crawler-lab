/* Capture committed diagnostic replays. The hosted caller owns admission,
 * loopback serving, the Chromium process group, and its short scratch alias. */
const fs = require('node:fs/promises');
const path = require('node:path');
const {createHash} = require('node:crypto');
const {isDeepStrictEqual} = require('node:util');

const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const runHref = id => 'https://github.com/pwdel/autonomous-crawler-lab/actions/runs/' + id;
const pngMagic = Buffer.from('89504e470d0a1a0a', 'hex');
const favicon = '/favicon.ico';
const topologyMode = 'capture-pcb8-topology069-attempt01';
const topologyStage = 'mechanical-pcb8-topology-069';
const topologyProof = {
  path: 'research/evidence/' + topologyStage + '/attempt01/band-0-entire-tray-intersection-census.json.gz',
  bytes: 7202,
  sha256: 'c0511ee90f3d5ff74b77cfba2abfb6b1cbfaa892f8e22b0dcc7943b94d8edb9a',
};
const localTrimMode = 'capture-pcb8-local-trim070-attempt01';
const localTrimStage = 'mechanical-pcb8-local-trim-070';
const localTrimProof = {
  path: 'research/evidence/' + localTrimStage + '/attempt01/attempted-manifest.json.gz',
  bytes: 47775,
  sha256: '4aab7a1d26886ce8cb11a9528a702addddf0a178a1510e2c9f751b1511ef4760',
};
const proofIdle = 'Ready to re-fetch the original gzip.';

function requireLoopback(origin) {
  const url = new URL(origin);
  if (url.protocol !== 'http:' || url.hostname !== '127.0.0.1' || url.origin !== origin) {
    throw Error('Expected a canonical HTTP loopback origin');
  }
}

function requireAssetPath(file) {
  if (typeof file !== 'string' || !file.startsWith('research/evidence/') ||
      !file.split('/').every(part => /^[A-Za-z0-9_.-]+$/.test(part) && part !== '.' && part !== '..')) {
    throw Error('Invalid replay asset path: ' + file);
  }
}

function assetIndex(assets) {
  const index = new Map();
  for (const record of assets) {
    requireAssetPath(record.path);
    if (!Number.isSafeInteger(record.bytes) || record.bytes < 1 || record.bytes > 2 * 1024 * 1024 ||
        !/^[a-f0-9]{64}$/.test(record.sha256)) throw Error('Invalid replay asset record: ' + record.path);
    const asset = {path: record.path, bytes: record.bytes, sha256: record.sha256};
    if (index.has(asset.path) && !isDeepStrictEqual(asset, index.get(asset.path))) {
      throw Error('Conflicting replay asset records: ' + asset.path);
    }
    index.set(asset.path, asset);
  }
  return index;
}

function createVerifiedRoute({origin, sourceCommit, assets, verified, failures = [], bodies = new Map(), proofRequests}) {
  requireLoopback(origin);
  if (!/^[a-f0-9]{40}$/.test(sourceCommit)) throw Error('Invalid replay source commit');
  const index = assetIndex(assets);
  return async route => {
    const request = route.request(), url = request.url();
    const prefix = origin + '/';
    const asset = url.startsWith(prefix) ? index.get(url.slice(prefix.length)) : undefined;
    if (!asset || request.method() !== 'GET') {
      if (url !== origin + favicon) failures.push(Error('Unlisted replay request URL: ' + url));
      await route.abort();
      return;
    }
    const tracksProof = proofRequests && proofRequests.path === asset.path;
    let settleProof;
    const pending = tracksProof ? new Promise(resolve => { settleProof = resolve; }) : null;
    if (tracksProof) proofRequests.pending.add(pending);
    let response;
    try {
      response = await route.fetch({maxRedirects: 0});
      const status = response.status();
      if (status !== 200 || response.url() !== url) {
        throw Error('Unexpected redirect or HTTP ' + status + ' for ' + asset.path);
      }
      const headers = response.headers();
      if (headers['x-source-commit'] !== sourceCommit) {
        throw Error('Incorrect replay source commit for ' + asset.path);
      }
      const bytes = await response.body();
      if (bytes.length !== asset.bytes || sha(bytes) !== asset.sha256) {
        throw Error('Replay bytes or hash differ for ' + asset.path);
      }
      // Playwright returns decoded bytes. Fulfillment supplies the actual length.
      delete headers['content-encoding'];
      delete headers['content-length'];
      delete headers['transfer-encoding'];
      // The browser can finish its digest before the fulfillment promise settles.
      if (tracksProof) proofRequests.verified++;
      await route.fulfill({status, headers, body: bytes});
      if (!verified.some(row => row.path === asset.path)) verified.push(asset);
      if (asset.path.endsWith('/visualization/data.json')) bodies.set(asset.path, bytes);
    } catch (error) {
      failures.push(error);
      await route.abort().catch(() => {});
    } finally {
      if (response) await response.dispose().catch(error => failures.push(error));
      if (tracksProof) {
        proofRequests.pending.delete(pending);
        settleProof();
      }
    }
  };
}

function readPngDimensions(bytes, viewport) {
  if (bytes.length < 33 || !bytes.subarray(0, 8).equals(pngMagic) ||
      bytes.readUInt32BE(8) !== 13 || bytes.toString('ascii', 12, 16) !== 'IHDR') {
    throw Error('Missing or invalid PNG header');
  }
  const width = bytes.readUInt32BE(16), height = bytes.readUInt32BE(20);
  if (width !== viewport.width || height < viewport.height || height > 16_384) {
    throw Error('Unexpected PNG dimensions: ' + width + ' × ' + height);
  }
  return {width, height};
}

async function readState(page) {
  return page.evaluate(() => {
    const status = document.querySelector('#status').textContent;
    const ready = /^Verified replay data · \d+ of \d+ observations(?: · \d+ raw files verified)?$/.test(status);
    const table = document.querySelector('#results table');
    return {
      ready,
      nativeRunHref: document.querySelector('header a').href,
      rows: [...document.querySelectorAll('#rows tr')].map(row => {
        const [unit, state, finding] = [...row.cells].map(cell => cell.textContent);
        return {unit, state, finding};
      }),
      filter: document.querySelector('#observation').value,
      tableVisible: table.getClientRects().length > 0,
      width: innerWidth,
      scrollWidth: document.documentElement.scrollWidth,
      rawLinks: [...document.querySelectorAll('#sources li')].map(item => ({
        href: item.querySelector('a').href, sha256: item.querySelector('code').textContent,
      })),
      summaryHref: document.querySelector('#results a[href="summary.svg"]').href,
    };
  });
}

function replayPlan(replay, mode) {
  const dir = 'research/evidence/' + replay.stage + '/visualization/';
  const viewer = new Map(replay.viewer_inputs.map(row => [row.path, row]));
  const paths = ['replay.html', 'data.json', 'summary.svg'].map(name => dir + name);
  if (viewer.size !== 3 || !paths.every(name => viewer.has(name)) ||
      !/^\d{3}-desktop\.png$/.test(replay.desktop_png) ||
      !Number.isSafeInteger(replay.native_run) || !Number.isSafeInteger(replay.expected_rows) ||
      replay.expected_rows < 1 || !replay.representative_filter) throw Error('Invalid manifest replay: ' + replay.stage);
  if (mode === topologyMode) {
    if (replay.stage !== topologyStage || replay.native_run !== 47899067762 ||
        replay.desktop_png !== '069-desktop.png' || replay.expected_rows !== 7 ||
        replay.representative_filter !== 'Failed E5 criterion' ||
        !isDeepStrictEqual(replay.interactive_proof, topologyProof) ||
        !isDeepStrictEqual(replay.raw_fetch_inputs[0], topologyProof)) {
      throw Error('Unexpected 069 interactive proof plan');
    }
  } else if (mode === localTrimMode) {
    if (replay.stage !== localTrimStage || replay.native_run !== 47936545214 ||
        replay.desktop_png !== '070-desktop.png' || replay.expected_rows !== 8 ||
        replay.representative_filter !== 'E6 exact UV closure' ||
        !isDeepStrictEqual(replay.interactive_proof, localTrimProof) ||
        !isDeepStrictEqual(replay.raw_fetch_inputs[0], localTrimProof)) {
      throw Error('Unexpected 070 interactive proof plan');
    }
  } else if ([topologyStage, localTrimStage].includes(replay.stage) || Object.hasOwn(replay, 'interactive_proof')) {
    throw Error('Interactive proof is only allowed for the exact pinned capture modes');
  }
  const [page, data, figure] = paths;
  return {page, data, figure, ...replay, assets: assetIndex([...replay.viewer_inputs, ...replay.raw_fetch_inputs])};
}

function checkLinks(state, data, replay, pageUrl, origin) {
  const expected = replay.raw_fetch_inputs.map(row => ({href: origin + '/' + row.path, sha256: row.sha256}));
  const fromData = data.raw_sources.map(row => ({href: new URL(row.href, pageUrl).href, sha256: row.sha256}));
  if (!isDeepStrictEqual(fromData, expected) || !isDeepStrictEqual(state.rawLinks, expected) ||
      state.summaryHref !== origin + '/' + replay.figure) throw Error('Replay raw links or displayed hashes differ');
  return [state.summaryHref, ...expected.map(row => row.href)];
}

async function requireIdleProof(page) {
  const status = page.locator('#proof-status');
  if (!await status.isVisible() || await status.getAttribute('data-state') !== 'idle' ||
      await status.getAttribute('data-bytes') !== null || await status.getAttribute('data-sha256') !== null ||
      await status.textContent() !== proofIdle) {
    throw Error('Interactive proof status did not start idle with cleared attributes');
  }
}

async function settleProofRequests(proofRequests, failures) {
  await Promise.all(proofRequests.pending);
  if (failures.length) throw failures[0];
}

async function verifyInteractiveProof(page, expected, proofRequests, failures, stage) {
  await settleProofRequests(proofRequests, failures);
  const before = proofRequests.verified;
  const button = page.locator('#verify-proof');
  if (!await button.isVisible()) throw Error('Interactive proof button is not visible');
  await button.click({timeout: 10000});
  await page.waitForFunction(() => {
    const status = document.querySelector('#proof-status');
    return status && ['verified', 'failed'].includes(status.dataset.state);
  }, undefined, {timeout: 10000});
  await settleProofRequests(proofRequests, failures);
  const status = page.locator('#proof-status');
  const labelPrefix = stage === localTrimStage ? 'Verified original attempted manifest' : 'Verified original clip census';
  const label = labelPrefix + ' · ' + expected.bytes + ' bytes · SHA-256 ' + expected.sha256;
  if (!await status.isVisible() || await status.getAttribute('data-state') !== 'verified' ||
      await status.getAttribute('data-bytes') !== String(expected.bytes) ||
      await status.getAttribute('data-sha256') !== expected.sha256 || await status.textContent() !== label) {
    throw Error('Interactive proof status differs from verified evidence bytes');
  }
  if (proofRequests.verified - before !== 1) {
    throw Error('Interactive proof click did not produce exactly one fresh verified evidence GET');
  }
  return {...expected, status: 'verified', verified_requests: 1};
}

async function verifyReplay({page, replay, origin, observe, bodies, failures, proofRequests, viewport, mobile}) {
  const pageUrl = origin + '/' + replay.page;
  await page.goto(pageUrl);
  const requireLocation = () => {
    if (page.url() !== pageUrl) throw Error('Unexpected replay navigation URL: ' + page.url());
  };
  requireLocation();
  await page.waitForFunction(() => {
    const status = document.querySelector('#status');
    return status && (status.textContent.startsWith('Verified replay data') ||
      status.textContent.startsWith('Unable to display replay'));
  });
  if (failures.length) throw failures[0];
  const first = await observe(page);
  if (!first.ready || !first.tableVisible) throw Error('Replay did not reach ready status with a visible table');
  if (first.nativeRunHref !== runHref(replay.native_run)) throw Error('Incorrect historical native run link');
  const rawData = bodies.get(replay.data);
  if (!rawData) throw Error('Verified replay data was not fetched');
  const data = JSON.parse(rawData);
  if (data.stage !== replay.stage || data.native_run !== replay.native_run ||
      data.eligible_final_verdict !== false || data.rows.length !== replay.expected_rows) {
    throw Error('Unexpected recorded replay identity or row count');
  }
  if (first.filter !== '' || !isDeepStrictEqual(first.rows, data.rows)) throw Error('Unexpected initial replay rows');
  const urls = checkLinks(first, data, replay, pageUrl, origin);
  await page.evaluate(async ({urls}) => {
    for (const url of urls) {
      const response = await fetch(url, {redirect: 'error'});
      if (!response.ok) throw Error('Replay evidence HTTP ' + response.status);
      await response.arrayBuffer();
    }
  }, {urls});
  if (proofRequests) await requireIdleProof(page);
  const select = page.locator('#observation');
  const filter = replay.representative_filter;
  const expected = data.rows.filter(row => row.unit === filter);
  if (expected.length !== 1) throw Error('Representative replay filter lacks one exact row');
  await select.selectOption(filter);
  const filtered = await observe(page);
  if (!filtered.ready || filtered.filter !== filter || !isDeepStrictEqual(filtered.rows, expected)) {
    throw Error('Replay filter yielded an incorrect visible row');
  }
  if (proofRequests) {
    const button = page.locator('#reset');
    if (!await button.isVisible()) throw Error('069 reset button is not visible');
    await button.click({timeout: 10000});
    await requireIdleProof(page);
  } else {
    await select.selectOption('');
  }
  const reset = await observe(page);
  if (!reset.ready || reset.filter !== '' || !isDeepStrictEqual(reset.rows, data.rows)) {
    throw Error('Replay reset did not restore all rows');
  }
  if (mobile && [first, filtered, reset].some(state =>
    !state.tableVisible || state.width !== viewport.width || state.scrollWidth > state.width)) {
    throw Error('Mobile overflow or hidden replay table');
  }
  const controls = {ready: true, filter, reset: true, native_run: replay.native_run, rows: data.rows.length};
  if (proofRequests) {
    controls.reset_method = 'button';
    controls.interactive_proof = await verifyInteractiveProof(
      page, replay.interactive_proof, proofRequests, failures, replay.stage);
    if (mobile) {
      const verified = await observe(page);
      if (!verified.tableVisible || verified.width !== viewport.width || verified.scrollWidth > verified.width) {
        throw Error('Mobile overflow after 069 interactive proof');
      }
    }
  }
  requireLocation();
  if (failures.length) throw failures[0];
  return controls;
}

async function captureReplays({
  origin, sourceCommit, outputDirectory, outputParent, browserEnvironment,
  chromium, executablePath, manifest, readState: observe = readState, playwrightVersion = null,
}) {
  requireLoopback(origin);
  if (!/^[a-f0-9]{40}$/.test(sourceCommit)) throw Error('Invalid replay source commit');
  const out = path.resolve(outputDirectory), parent = await fs.realpath(outputParent);
  const physicalParent = await fs.realpath(path.dirname(out));
  if (!path.join(physicalParent, path.basename(out)).startsWith(parent + path.sep)) {
    throw Error('Replay destination is outside its owned stage');
  }
  const replays = manifest.replays.map(replay => replayPlan(replay, manifest.mode));
  if ((manifest.mode === topologyMode && (replays.length !== 1 ||
      manifest.mobile_overflow_only.stage_suffix !== '069')) ||
      (manifest.mode === localTrimMode && (replays.length !== 1 ||
      manifest.mobile_overflow_only.stage_suffix !== '070')) || !replays.length || replays.length > 7 ||
      new Set(replays.map(replay => replay.desktop_png)).size !== replays.length) {
    throw Error('Unexpected capture plan or duplicate screenshot paths');
  }
  const allAssets = assetIndex(replays.flatMap(replay => [...replay.assets.values()]));
  await fs.mkdir(out);
  const audit = {
    status: 'failed', source: {repository: 'https://github.com/pwdel/autonomous-crawler-lab', commit: sourceCommit},
    mode: 'Recorded diagnostic replays; no new native execution',
    isolation: 'Fresh headless Chromium contexts with sandbox enabled, service workers blocked and commit-pinned loopback responses only',
    started_at: new Date().toISOString(),
    tools: {platform: process.platform, arch: process.arch, node: process.versions.node, playwright: playwrightVersion},
    captures: [], controls: [], verifiedAssets: [],
  };
  let browser, failure;
  async function inContext(replay, viewport, mobile) {
    const context = await browser.newContext({viewport, serviceWorkers: 'block'});
    const valid = [], failures = [], bodies = new Map();
    const proofRequests = replay.interactive_proof && {
      path: replay.interactive_proof.path, verified: 0, pending: new Set(),
    };
    try {
      await context.route('**/*', createVerifiedRoute({origin, sourceCommit, assets: replay.assets.values(),
        verified: valid, failures, bodies, proofRequests}));
      if (context.routeWebSocket) await context.routeWebSocket('**/*', socket => socket.close());
      const page = await context.newPage();
      page.on?.('pageerror', error => failures.push(error));
      const controls = await verifyReplay({page, replay, origin, observe, bodies, failures,
        proofRequests, viewport, mobile});
      const paths = new Set(valid.map(row => row.path));
      if ([...replay.assets.keys()].some(name => !paths.has(name))) throw Error('Incomplete verified replay byte closure');
      if (!mobile) {
        const file = path.join(out, replay.desktop_png);
        await page.screenshot({path: file, fullPage: true});
        const bytes = await fs.readFile(file);
        const dimensions = readPngDimensions(bytes, viewport);
        if (failures.length) throw failures[0];
        if (page.url() !== origin + '/' + replay.page) throw Error('Unexpected screenshot navigation URL');
        audit.captures.push({
          stage: replay.stage, native_run: replay.native_run, source_path: replay.page, url: page.url(),
          path: replay.desktop_png, bytes: bytes.length, sha256: sha(bytes), dimensions, viewport,
          captured_at: new Date().toISOString(),
        });
      }
      audit.controls.push({stage: replay.stage, viewport, mobile, ...controls});
    } finally {
      for (const row of valid) {
        if (allAssets.has(row.path) && !audit.verifiedAssets.some(asset => asset.path === row.path)) {
          audit.verifiedAssets.push(row);
        }
      }
      await context.close();
    }
  }
  try {
    browser = await chromium.launch({executablePath, env: browserEnvironment, headless: true, chromiumSandbox: true});
    audit.tools.browser = browser.version();
    for (const replay of replays) await inContext(replay, manifest.desktop_viewport, false);
    const {stage_suffix: suffix, width, height} = manifest.mobile_overflow_only;
    const mobileReplay = replays.find(replay => replay.stage.endsWith('-' + suffix));
    if (mobileReplay) await inContext(mobileReplay, {width, height}, true);
    audit.status = 'passed';
  } catch (error) {
    failure = error;
  } finally {
    if (browser) {
      try {
        await browser.close();
      } catch (error) {
        if (failure) audit.browser_cleanup_error = String(error);
        else failure = error;
      }
    }
    if (failure) {
      audit.status = 'failed';
      audit.error = failure.stack || String(failure);
    }
    audit.finished_at = new Date().toISOString();
    await fs.writeFile(path.join(out, 'capture-audit.json'), JSON.stringify(audit, null, 2) + '\n', {flag: 'wx'});
  }
  if (failure) throw failure;
  return audit;
}

async function main() {
  const [origin, outputDirectory, executablePath, manifestPath, sourceCommit, extra] = process.argv.slice(2);
  if (!origin || !outputDirectory || !executablePath || !manifestPath || !sourceCommit || extra) {
    throw Error('Usage: node replay_capture.cjs ORIGIN NEW_OUTPUT_DIR CHROMIUM MANIFEST_JSON SOURCE_COMMIT');
  }
  const manifest = JSON.parse(await fs.readFile(manifestPath, 'utf8'));
  const {chromium} = require('playwright-core');
  const result = await captureReplays({
    origin, outputDirectory, outputParent: path.dirname(path.resolve(outputDirectory)),
    chromium, executablePath, manifest, sourceCommit, browserEnvironment: process.env,
    playwrightVersion: require('playwright-core/package.json').version,
  });
  console.log(JSON.stringify({status: result.status, captures: result.captures.length, assets: result.verifiedAssets.length}));
}

module.exports = {createVerifiedRoute, captureReplays, readPngDimensions};
if (require.main === module) main().catch(error => { console.error(error); process.exitCode = 1; });
