/* Isolated recorded-viewer capture. Never accepts a user profile or native app. */
const fs = require('node:fs/promises');
const path = require('node:path');
const {execFileSync} = require('node:child_process');
const {createHash} = require('node:crypto');
const sha = b => createHash('sha256').update(b).digest('hex');
async function installVerifiedRoutes(context, origin, sourceCommit, root) {
  const served = [], badResponses = [], failures = [], cleanupFailures = [];
  await context.route('**/*', async route => {
    const requestUrl = new URL(route.request().url());
    if (requestUrl.origin !== origin) {
      await route.abort();
      return;
    }
    let response;
    try {
      response = await route.fetch({maxRedirects: 0});
      const status = response.status();
      if (status >= 400) badResponses.push({status, url: requestUrl.href});
      if (status >= 300 && status < 400) throw Error('Unexpected redirect: ' + requestUrl.href);
      if (!response.ok()) throw Error('Unexpected HTTP status ' + status + ': ' + requestUrl.href);
      const relative = decodeURIComponent(requestUrl.pathname.slice(1));
      if (relative.split('/').includes('..')) throw Error('Invalid served path');
      const actual = await response.body();
      const expected = execFileSync('git', ['show', sourceCommit + ':' + relative], {
        cwd: root,
        maxBuffer: 100 * 1024 * 1024,
      });
      if (!expected.equals(actual)) throw Error('Served bytes differ from committed source: ' + relative);
      const sha256 = sha(actual);
      const headers = response.headers();
      // APIResponse.body() has already decoded any HTTP content encoding.
      delete headers['content-encoding'];
      delete headers['transfer-encoding'];
      delete headers['content-length'];
      await route.fulfill({status, headers, body: actual});
      served.push({path: relative, sha256});
    } catch (error) {
      failures.push(error);
      await route.abort().catch(() => {}); // The route may have closed with its page.
    } finally {
      if (response) {
        try {
          await response.dispose();
        } catch (error) {
          cleanupFailures.push(error);
        }
      }
    }
  });
  return {served, badResponses, failures, cleanupFailures};
}
async function main() {
  const [urlText, destination, executable] = process.argv.slice(2);
  if (!urlText || !destination || !executable) throw Error('Usage: node tools/capture_mechanical_r2_system.cjs LOCAL_URL NEW_OUTPUT_DIRECTORY HEADLESS_EXECUTABLE');
  const url = new URL(urlText);
  if (url.hostname !== '127.0.0.1' || url.protocol !== 'http:') throw Error('Only a local test server is allowed');
  const runId = url.searchParams.get('run') || '056-run-01';
  if (runId !== '056-run-01') throw Error('This viewer only displays recorded run 056-run-01');
  const recordsBase = new URL('../../results/mechanical-r2/'+runId+'/',url).href;
  const out = path.resolve(destination), root = process.cwd();
  if (!out.startsWith(root + path.sep)) throw Error('Evidence destination must be inside this checkout');
  // Refuse old output before opening any browser. A failed attempt also remains immutable.
  await fs.mkdir(out);
  const sourceCommit = execFileSync('git', ['rev-parse', 'HEAD'], {encoding:'utf8'}).trim();
  const source = {repository:'https://github.com/pwdel/autonomous-crawler-lab', commit:sourceCommit, path:decodeURIComponent(url.pathname.slice(1))};
  const {chromium} = require('playwright-core');
  let browser, transport, captureFailure, result = {source, started_at:new Date().toISOString(), mode:'Recorded CAD replay; no new native execution', isolation:'Fresh temporary profile; Chromium sandbox enabled; local-server network only; no user browser/profile access'};
  try {
    browser = await chromium.launch({executablePath:path.resolve(executable), headless:true, chromiumSandbox:true, args:['--use-gl=angle','--use-angle=swiftshader']});
    const context = await browser.newContext({viewport:{width:1440,height:1040}, serviceWorkers:'block'});
    transport = await installVerifiedRoutes(context, url.origin, sourceCommit, root);
    const {served, badResponses, failures, cleanupFailures} = transport;
    const page = await context.newPage(), errors=[];
    page.on('pageerror', e => errors.push(e.message));
    await page.goto(url.href);
    await page.waitForFunction(()=>document.querySelector('#status').textContent.includes('Recorded case · nominal-selected'));
    const assemblyHref = await page.locator('a[href$="/assembly.step.gz"]').getAttribute('href');
    if (new URL(assemblyHref,url).href !== new URL('assembly.step.gz',recordsBase).href) throw Error('Displayed assembly download belongs to a different recorded run');
    const captures=[],checks=[];
    async function settle(){await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));}
    async function pixels(){await settle();return sha(await page.locator('#viewport').screenshot());}
    async function capture(name,description){
      await page.locator('#viewport').scrollIntoViewIfNeeded();await settle();
      const file=path.join(out,name);await page.screenshot({path:file});
      captures.push({path:name,sha256:sha(await fs.readFile(file)),captured_at:new Date().toISOString(),url:page.url(),viewport:page.viewportSize(),description});
    }
    async function selectCase(id){await page.locator('#case').selectOption(id);await page.waitForFunction(id=>document.querySelector('#status').textContent.includes('Recorded case · '+id+' ·'),id);await settle();}
    const summary=await page.evaluate(async href=>{const r=await fetch(href);if(!r.ok)throw Error('No recorded summary');return r.json();},new URL('report.json',recordsBase).href);
    const producer=await page.evaluate(async href=>{const r=await fetch(href);if(!r.ok)throw Error('No producing manifest');return r.json();},new URL('manifest.json',recordsBase).href);
    if (producer.run_id !== runId) throw Error('Producing manifest belongs to a different recorded run');
    const displayedIdentity = await page.locator('#record-identity').textContent();
    if (displayedIdentity !== 'Engineering record / ' + producer.run_id) throw Error('Displayed run differs from producing manifest');
    const displayedOrigin = await page.locator('#origin').innerText();
    if (!displayedOrigin.startsWith(producer.stage_id + ' · ')) throw Error('Displayed stage differs from producing manifest');
    const nominalPath = decodeURIComponent(new URL(summary.cases['nominal-selected'].report, recordsBase).pathname.slice(1));
    const nominal = JSON.parse(execFileSync('git', ['show', sourceCommit + ':' + nominalPath], {cwd:root,maxBuffer:100 * 1024 * 1024}));
    if (!Array.isArray(nominal.pairs?.errors)) throw Error('Committed nominal case has no native pair-query error array');
    const caseIds=await page.locator('#case option').evaluateAll(xs=>xs.map(x=>x.value));
    if(caseIds.length!==6||caseIds.some(k=>!Object.hasOwn(summary.cases,k)))throw Error('Case options disagree with recorded summary');
    for(const id of caseIds){
      await selectCase(id);
      const displayed=await page.locator('#outcome').getAttribute('data-pass');
      if(displayed!==String(summary.cases[id].pass))throw Error('Displayed outcome differs from record: '+id);
      if(id==='nominal-selected'){
        const pairErrors=await page.locator('#counts').getByText('Native pair-query errors',{exact:true}).locator('xpath=./following-sibling::dd[1]').innerText();
        if(pairErrors!==String(nominal.pairs.errors.length))throw Error('Displayed native pair-query error count differs from the committed nominal case');
      }
      if(id==='larger-pack-adverse'){
        if((await page.locator('#item').inputValue())!=='comparison/GEA402S60DGT')throw Error('Adverse case selected the nominal battery object');
        const text=await page.locator('#properties').innerText();
        if(!text.includes('GEA402S60DGT')||text.includes('GEA352S60X6GT'))throw Error('Adverse inspector borrows nominal pack identity');
        const links=await page.locator('#partfiles a').evaluateAll(xs=>xs.map(a=>({text:a.textContent,href:a.href})));
        if(links.some(a=>a.href.includes('/units/')||a.href.includes('3500')||a.href.includes('GEA352S60X6GT')))throw Error('Adverse inspector borrows nominal downloads or vendor');
        if(!links.some(a=>a.href.endsWith('/cases/larger-pack-adverse.step.gz')))throw Error('Adverse body STEP download missing');
        if(!links.some(a=>a.text==='Vendor'))throw Error('Adverse pack vendor link missing');
      }
      checks.push({case:id,displayed_pass:displayed,status:await page.locator('#status').innerText()});
    }
    await selectCase('nominal-selected');
    await page.locator('[data-view="complete"]').click();
    await capture('assembled-desktop.png','Actual recorded complete rover; modeled results and physical limits shown in the viewer');
    let before=await pixels();await page.locator('[data-view="inside"]').click();if(before===await pixels())throw Error('Inside preset has no rendered effect');
    await capture('inside-desktop.png','Actual recorded equipment decks with roof hidden by display controls');
    await page.locator('[data-view="complete"]').click();before=await pixels();await page.locator('#explode').fill('100');await page.locator('#explode').dispatchEvent('input');if(before===await pixels())throw Error('Explode has no rendered effect');
    await capture('exploded-desktop.png','Display spread of actual geometry; cross-deck wires hidden; not a physical removal animation');
    await page.locator('[data-view="complete"]').click();before=await pixels();await page.locator('#section').fill('50');await page.locator('#section').dispatchEvent('input');if(before===await pixels())throw Error('Section has no rendered effect');
    await capture('section-desktop.png','Actual recorded rover at the50percent viewing plane');
    await page.locator('[data-view="pack"]').click();
    if(!(await page.locator('#properties').innerText()).includes('GEA352S60X6GT'))throw Error('Selected larger battery MPN absent from inspector');
    await capture('pack-access-desktop.png','Actual recorded larger single battery and underside access starting geometry');
    await page.locator('[data-view="complete"]').click();await page.locator('#visibility').evaluate(e=>{e.open=true;});
    const box=page.locator('#groups label').filter({hasText:'enclosure'}).locator('input');before=await pixels();await box.uncheck();if(before===await pixels())throw Error('Group visibility has no rendered effect');
    await page.locator('#reset').click();if(!(await box.isChecked()))throw Error('Reset did not restore visibility');
    await page.locator('#search').fill('GEA352S60X6GT');if(await page.locator('#rows tr').count()!==1)throw Error('Battery inventory search does not resolve one row');
    await page.locator('#rows button').click();if((await page.locator('#item').inputValue())!=='battery/BT1')throw Error('Inventory row does not locate native battery');
    await page.locator('#search').fill('');await selectCase('commercial-comparator');
    await capture('comparator-desktop.png','Actual recorded unchanged population and drawing-based Hammond obstructions; not a factory STEP or optimized packing');
    await selectCase('nominal-selected');await page.locator('#reset').click();await page.locator('[data-view="complete"]').click();
    await page.setViewportSize({width:390,height:844});await settle();
    const mobile=await page.evaluate(()=>({width:innerWidth,document:document.documentElement.scrollWidth,context_lost:document.querySelector('canvas').getContext('webgl2').isContextLost()}));
    if(mobile.document>mobile.width||mobile.context_lost)throw Error('Mobile render/overflow failure: '+JSON.stringify(mobile));
    await capture('assembled-mobile.png','Actual complete recorded rover at390x844');
    if(failures.length)throw failures[0];
    if(cleanupFailures.length)throw cleanupFailures[0];
    if(errors.length||badResponses.length)throw Error(JSON.stringify({errors,badResponses}));
    result={...result,status:'passed',finished_at:new Date().toISOString(),capture_script:{path:'tools/capture_mechanical_r2_system.cjs',sha256:sha(await fs.readFile(path.join(root,'tools/capture_mechanical_r2_system.cjs')))},tools:{platform:process.platform,arch:process.arch,os_release:require('node:os').release(),node:process.versions.node,playwright:require('playwright-core/package.json').version,browser:browser.version()},native_execution:{stage_id:producer.stage_id,source_commit:producer.source_commit,started_at:producer.started_at,finished_at:producer.finished_at,status:producer.status},checks,captures,served_committed_bytes:[...new Map(served.map(x=>[x.path,x])).values()],controls:{case_outcomes:true,adverse_identity_and_downloads:true,inside_rendered_change:true,explode_rendered_change:true,section_rendered_change:true,group_visibility_rendered_change:true,item_inspector:true,inventory_search:true,inventory_select:true,reset:true},mobile,page_errors:errors,bad_responses:badResponses};
    console.log(JSON.stringify({status:result.status,source,cases:checks.length,captures:captures.length,mobile}));
  } catch(error) {
    captureFailure = transport?.failures[0] || error;
    result={...result,status:'failed',finished_at:new Date().toISOString(),error:captureFailure.stack};
    if (transport?.cleanupFailures.length) {
      result.response_cleanup_errors = transport.cleanupFailures.map(error => error.stack);
    }
    throw captureFailure;
  } finally {
    try {
      await fs.writeFile(path.join(out,'capture-audit.json'),JSON.stringify(result,null,2)+'\n',{flag:'wx'});
    } catch (auditError) {
      if (captureFailure) throw new AggregateError([captureFailure, auditError], 'Capture failed and its audit could not be written');
      throw auditError;
    } finally {
      if (browser) await browser.close();
    }
  }
}
module.exports = {installVerifiedRoutes};
if (require.main === module) main().catch(e=>{console.error(e);process.exitCode=1;});
