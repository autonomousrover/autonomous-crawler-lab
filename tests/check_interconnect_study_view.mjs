// Real browser integration check, invoked with an immutable stage viewer path.
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { mkdtemp, rm } from 'node:fs/promises';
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
      await pick('vendor','AISLER');check(has('totals','Unquoted'),'unknown estimate');
      await panel(1);await pick('lot','5');check(has('vendors','96.16'),'supplier fleet');
      await panel(2);await image('circuit');check(get('sheet').length===20,'sheet index');
      await pick('design','carrier');await pick('sheet','schematic/carrier/svg/rover-carrier-Solar charger.svg');await image('circuit');check(get('circuit').alt.includes('Solar charger'),'sheet');
      await panel(3);const child=()=>get('fixture').contentDocument;
      await until(()=>child()?.getElementById('case')?.options.length,'trial viewer');
      child().querySelector('[data-tab="trials"]').click();const trial=child().getElementById('case');
      trial.value='lifecycle/aged-timeout';trial.dispatchEvent(new Event('change'));
      check(child().getElementById('caseInfo').textContent.includes('undervoltage'),'aged failure');
      await panel(4);await pick('layer','back.svg');await image('layout');check(has('drop','0.457'),'shared return');
      await panel(5);await until(()=>has('matches','520 matching'),'harness inventory');
      get('more').click();check(get('rows').children.length===60,'more');
      await pick('variant','carrier');await until(()=>has('matches','509 matching'),'carrier inventory');
      await pick('basis','mass');await pick('kind','design_assumption');
      check(!has('matches','509 matching')&&get('rows').children.length,'source filtering');
      get('query').value='U101';get('query').dispatchEvent(new Event('input'));check(has('rows','BQ28Z610'),'reference search');
      await pick('inventory','5');await until(()=>has('rows','5 required'),'fleet order');
      check(get('downloads').querySelector('a').href.includes('order-5.csv')||get('downloads').querySelector('a').download==='order-5.csv','download');
      check(get('status').hidden,'runtime error');
    })()`);
  }
  assert.equal(events.filter(e=>e.method==='Runtime.exceptionThrown').length,0);
  const bad=events.filter(e=>e.method==='Network.responseReceived'&&e.params.response.status>=400&&!e.params.response.url.endsWith('favicon.ico'));
  assert.deepEqual(bad.map(e=>e.params.response.url),[]);
  console.log(version.product,widths,'comparison, suppliers, sheets, trial failure, layer, BOM filters and orders, keyboard focus, accessible names, runtime/network OK');
} finally {
  clearTimeout(limit);
  const closed=new Promise(r=>chrome.once('exit',r));
  chrome.kill(); await closed;
  await rm(profile,{recursive:true,force:true});
}
