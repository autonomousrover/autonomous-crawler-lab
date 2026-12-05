// Real browser integration check, invoked with an immutable stage viewer path.
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { mkdtemp, rm, mkdir, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const viewer = process.argv[2];
if (!viewer) throw new Error('Supply a stage review.html path');
const profile = await mkdtemp(path.join(tmpdir(), 'rover-view-test-'));
const chrome = spawn(process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', [
  '--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
  '--remote-debugging-pipe', '--user-data-dir=' + profile, 'about:blank',
], { stdio: ['ignore', 'ignore', 'ignore', 'pipe', 'pipe'] });
const closed = new Promise(resolve => chrome.once('close', resolve));
let checksPassed = false;
let sequence = 0, buffer = '';
const requests = new Map(), events = [];
chrome.stdio[4].on('data', part => {
  buffer += part.toString();
  let pos;
  while ((pos = buffer.indexOf('\0')) >= 0) {
    const record = JSON.parse(buffer.slice(0,pos)); buffer = buffer.slice(pos+1);
    if (record.id && requests.has(record.id)) {
      const [ok,fail] = requests.get(record.id);
      requests.delete(record.id);
      record.error ? fail(new Error(record.error.message)) : ok(record.result);
    } else events.push(record);
  }
});
function call(method, params={}, sessionId) {
  const id = ++sequence;
  return new Promise((ok, fail) => {
    requests.set(id,[ok,fail]);
    chrome.stdio[3].write(JSON.stringify({id,method,params,sessionId})+'\0');
  });
}
const limit = setTimeout(()=>{chrome.kill();throw new Error('Chromium did not finish browser integration test');},30000);
try {
  const version=await call('Browser.getVersion');
  const {targetId}=await call('Target.createTarget',{url:'about:blank'});
  const {sessionId}=await call('Target.attachToTarget',{targetId,flatten:true});
  const send=(method,params)=>call(method,params,sessionId);
  await send('Runtime.enable'); await send('Page.enable');
  const evaluate=async expression=>{
    const r=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});
    assert.ok(!r.exceptionDetails,r.exceptionDetails?.exception?.description);
    return r.result.value;
  };
  const widths=[1200,390];
  await send('Network.enable');
  for(const width of widths){
    await send('Emulation.setDeviceMetricsOverride',{width,height:900,deviceScaleFactor:1,mobile:width<640});
    await send('Page.navigate',{url:viewer+'?width='+width});
    let loaded=false;
    for(let i=0;i<100;i++){
      if(await evaluate("document.getElementById('panels')?.hidden===false")){loaded=true;break}
      await new Promise(resolve=>setTimeout(resolve,50));
    }
    assert.ok(loaded,await evaluate("document.getElementById('status')?.textContent"));
    const tree=await send('Accessibility.getFullAXTree');
    assert.ok(tree.nodes.some(n=>n.role?.value==='combobox'&&n.name?.value==='Bare-board source'));
    await evaluate("document.querySelector('#views a').focus()");
    await send('Input.dispatchKeyEvent',{type:'keyDown',key:'Tab',windowsVirtualKeyCode:9});
    assert.equal(await evaluate("document.activeElement.textContent"),'Sourcing');
    await evaluate(`(async()=>{
      const get=id=>document.getElementById(id);
      const check=(x,m)=>{if(!x)throw Error(m)};
      const pause=()=>new Promise(r=>setTimeout(r,30));
      const until=async(fn,msg)=>{for(let n=0;n<150;n++){if(fn())return;await pause()}throw Error(msg+' '+get('status').textContent)};
      const has=(id,s)=>get(id).textContent.includes(s);
      const pick=async(id,s)=>{get(id).value=s;get(id).dispatchEvent(new Event('change'));await pause()};
      const panel=async(index)=>{
        const a=get('views').children[index];a.click();
        await until(()=>a.hasAttribute('aria-current'),a.text);
        check(document.documentElement.scrollWidth<=window.innerWidth+1,'horizontal overflow '+a.text);
      };
      const image=id=>until(()=>get(id).complete&&get(id).naturalWidth>0,'missing '+id);
      check(has('totals','1,235.12')&&has('delta','61.28'),'initial estimate');
      await pick('fleet','5');await pick('vendor','JLCPCB');check(has('delta','carrier saves $36.13'),'conditional lot');
      const crossover=id=>['63.175 m','58.775 m','30.48 m','$74.85','$36.13','$38.72','on hand'].every(s=>get(id)?.innerText.includes(s));
      check(crossover('comparisonWire'),'comparison missing wire-spool dependency');
      await pick('vendor','AISLER');check(has('totals','Unquoted'),'unknown estimate');
      await panel(1);await pick('lot','5');check(has('vendors','96.16'),'supplier fleet');
      check(crossover('sourcingWire'),'sourcing missing wire-spool dependency');
      check(has('fit','0.056 ± 0.002 in')&&has('fit','0.056–0.073 in')&&has('fit','crimp retention'),'wire fit qualification');
      await panel(2);await image('circuit');check(get('sheet').length===20,'sheet index');
      await pick('design','carrier');await pick('sheet','schematic/carrier/svg/rover-carrier-Solar charger.svg');await image('circuit');check(get('circuit').alt.includes('Solar charger'),'sheet');
      await panel(3);const child=()=>get('fixture').contentDocument;
      await until(()=>child()?.getElementById('case')?.options.length,'trial viewer');
      child().querySelector('[data-tab="trials"]').click();const trial=child().getElementById('case');
      trial.value='lifecycle/aged-timeout';trial.dispatchEvent(new Event('change'));
      check(child().getElementById('caseInfo').textContent.includes('undervoltage'),'aged failure');
      await panel(4);await pick('layer','back.svg');await image('layout');check(has('drop','0.457'),'shared return');
      await panel(5);await until(()=>has('matches','520 matching'),'harness inventory');
      const charts=total=>{
        check(has('costBasis',total),'chart total '+total);
        check(document.querySelectorAll('.cost-pie').length===2,'two pie charts');
        check(get('componentPie').querySelectorAll('path').length===11,'component slices');
        check(get('categoryPie').textContent.includes('Power & solar'),'category labels');
        check(get('componentCosts').querySelectorAll('tbody tr').length>150,'complete component table');
        check(document.documentElement.scrollWidth<=window.innerWidth+1,'chart overflow');
      };
      charts('1,235.12');
      await pick('inventory','5');await until(()=>has('costBasis','4,539.58'),'five harness chart');charts('4,539.58');
      await pick('inventory','bom');await until(()=>has('costBasis','1,235.12'),'one harness chart');
      get('more').click();check(get('rows').children.length===60,'more');
      await pick('variant','carrier');await until(()=>has('matches','509 matching'),'carrier inventory');charts('1,296.40');
      await pick('basis','mass');await pick('kind','design_assumption');
      check(!has('matches','509 matching')&&get('rows').children.length,'source filtering');
      get('query').value='U101';get('query').dispatchEvent(new Event('input'));check(has('rows','BQ28Z610'),'reference search');
      await pick('inventory','5');await until(()=>has('rows','5 required'),'fleet order');charts('4,597.61');
      check(get('downloads').querySelector('a').href.includes('order-5.csv')||get('downloads').querySelector('a').download==='order-5.csv','download');
      const failed=[];
      const expect=(ok,message)=>{if(!ok)failed.push(message)};
      const search=part=>{
        get('query').value=part;
        get('query').dispatchEvent(new Event('input'));
        const row=get('rows').querySelector('details');
        check(row,'missing '+part);
        row.open=true;
        return row;
      };
      const cites=(row,href,label)=>[...row.querySelectorAll('a')].some(a=>a.href===href&&a.innerText.includes(label));
      const osh='https://docs.oshpark.com/services/two-layer/';
      const pcb='JUNCTION-046-94X66';
      const capacitor='HV1030-2R7106-R';
      const min='Minimum order 3 (modeled, unverified)';
      await panel(0);await pick('vendor','JLCPCB');
      check(has('totals','4,503.45'),'JLC five-rover sensitivity');
      await panel(5);await until(()=>has('rows','5 required'),'reopened order');
      const baseline=get('orderBasis')?.innerText||'';
      expect(baseline.includes('OSH Park')&&baseline.includes('4,597.61')&&baseline.includes('Comparison'),'reference order basis');
      expect([...get('downloads').querySelectorAll('a')].slice(0,2).every(a=>a.innerText.includes('OSH Park')),'order download labels');
      let row=search(pcb);
      expect(cites(row,osh,'Lot price basis'),'order board price citation');
      expect(row.innerText.includes(min),'order modeled minimum');
      expect(search('1422103').innerText.includes('Minimum order 200 (verified)'),'verified screw minimum');
      expect(search(capacitor).innerText.includes('Minimum order unknown'),'unknown capacitor minimum');
      await pick('inventory','bom');await until(()=>has('rows','Installed quantity'),'installed inventory');
      row=search(capacitor);
      expect(row.innerText.includes('2.88 / 3.2 / 3.52')&&row.innerText.includes('manufacturer specification')&&row.innerText.includes('3.2 g typical per cell')&&row.innerText.includes('endpoints are study sensitivities'),'Eaton mixed mass basis');
      expect(search(pcb).innerText.includes(min),'installed modeled minimum');
      expect(cites(search(pcb),osh,'Price basis'),'installed board price citation');
      expect(cites(search('970120144'),'https://www.we-online.com/components/products/datasheet/970xx0xx4_Customer.pdf#page=2','Mass basis'),'standoff drawing citation');
      expect(cites(search('1422103'),'https://www.tme.com/us/en-us/details/b2.5x6_bn610/bolts/bossard/1422103/','Mass basis'),'screw mass citation');
      check(failed.length===0,failed.join(', '));
      check(get('status').hidden,'runtime error');
    })()`);
    if(process.env.COST_CHART_CAPTURE_DIR){
      await evaluate(`(async()=>{
        document.getElementById('query').value='';
        document.getElementById('query').dispatchEvent(new Event('input'));
        document.getElementById('costBreakdown').scrollIntoView();
      })()`);
      const clip=await evaluate(`(()=>{const r=document.getElementById('costBreakdown').getBoundingClientRect();return {x:r.x+scrollX,y:r.y+scrollY,width:r.width,height:r.height,scale:1}})()`);
      const shot=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:true,clip});
      await mkdir(process.env.COST_CHART_CAPTURE_DIR,{recursive:true});
      await writeFile(path.join(process.env.COST_CHART_CAPTURE_DIR,'cost-charts-'+width+'.png'),Buffer.from(shot.data,'base64'));
    }
  }
  assert.equal(events.filter(e=>e.method==='Runtime.exceptionThrown').length,0);
  const bad=events.filter(e=>e.method==='Network.responseReceived'&&e.params.response.status>=400&&!e.params.response.url.endsWith('favicon.ico'));
  assert.deepEqual(bad.map(e=>e.params.response.url),[]);
  checksPassed = true;
  console.log(version.product,widths,'comparison, suppliers, sheets, trial failure, layer, BOM filters, mass basis, citations, order minima and OSH Park baseline, keyboard focus, accessible names, runtime/network OK');
} finally {
  clearTimeout(limit);
  try {
    chrome.kill();
    await closed;
    // Chrome helpers can finish writing the profile just after the browser closes.
    await rm(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 });
  } catch (error) {
    if (checksPassed) throw error;
    console.error('Chrome profile cleanup also failed.', error);
  }
}
