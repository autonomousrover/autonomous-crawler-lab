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
  await send('Page.navigate',{url:pathToFileURL(path.resolve(viewer)).href});
  for (let i=0;i<100&&!events.some(e=>e.method==='Page.loadEventFired'&&e.sessionId===sessionId);i++) {
    await new Promise(r=>setTimeout(r,30));
  }
  const result=await send('Runtime.evaluate',{returnByValue:true,expression:`(()=>{
    const by=id=>document.getElementById(id);
    const svg=by('canvas').querySelector('svg');
    const vb=()=>svg.getAttribute('viewBox');
    const select=(id,value)=>{by(id).value=value;by(id).dispatchEvent(new Event('change',{bubbles:true}))};
    const state={initial:vb(),defaultRows:by('terminals').querySelectorAll('tbody tr').length,
      initialFunction:by('functionInfo').textContent,initialCase:by('caseInfo').textContent,
      labels:['assembly','wire','function','case'].map(id=>[...by(id).labels].map(el=>el.getAttribute('for')))};
    select('assembly','all');state.all=vb();
    select('assembly','PCB11');state.board=vb();state.boardRows=by('terminals').querySelectorAll('tbody tr').length;
    select('wire','fixture-01');state.lead=vb();state.leadText=by('info').textContent;
    by('assembly').value='BB2';by('assembly').dispatchEvent(new Event('change'));state.bb2=vb();
    document.querySelector('[data-tab="functions"]').click();select('function','20');state.function=by('functionInfo').textContent;
    document.querySelector('[data-tab="trials"]').click();select('case','lifecycle/aged-timeout');state.aged=by('caseInfo').textContent;
    return state;
  })()`});
  assert.ok(!result.exceptionDetails,result.exceptionDetails?.exception?.description);
  const v=result.result.value;
  assert.ok(v.defaultRows>=6,'BB1 default fixture rows missing');
  assert.notEqual(v.initial,v.all,'BB1 default must zoom to its stock breadboard');
  assert.notEqual(v.board,v.all,'PCB11 detail must change native geometry');
  assert.notEqual(v.lead,v.board,'Individual lead fits both ends');
  assert.notEqual(v.bb2,v.initial,'Two fixture boards must have distinct positions');
  assert.ok(v.boardRows>=80,'PCB11 native pin index missing');
  assert.match(v.leadText,/PCB11\.3.+BB1\.pin2A/);
  assert.ok(v.initialFunction.length>60&&v.initialCase.length>60,'initial tab details empty');
  assert.ok(v.function.includes('U100')&&v.aged.includes('undervoltage'),'function/case controls did not show expected results');
  assert.deepEqual(v.labels,[['assembly'],['wire'],['function'],['case']]);
  const expectedNames={layout:['Assembly or breadboard','Individual connection'],functions:['Required function'],trials:['Trial']};
  for (const [section,names] of Object.entries(expectedNames)) {
    await send('Runtime.evaluate',{expression:`document.querySelector('[data-tab="${section}"]').click()`});
    const tree=await send('Accessibility.getFullAXTree');
    assert.deepEqual(tree.nodes.filter(n=>!n.ignored && n.role?.value==='combobox').map(n=>n.name.value),names);
    const labelText=await send('Runtime.evaluate',{returnByValue:true,expression:`[...document.querySelectorAll('#${section} label')].map(e=>e.textContent.trim())`});
    assert.deepEqual(labelText.result.value,names,'exact visible label/for lookup must exclude populated options');
  }
  assert.equal(events.filter(e=>e.method==='Runtime.exceptionThrown').length,0,'browser runtime exceptions');
  console.log(JSON.stringify({chrome:version.product,viewer,default:v.initial,whole:v.all,pcb11:v.board,lead:v.lead,bb2:v.bb2,
    default_rows:v.defaultRows,pcb11_rows:v.boardRows,checks:'native views, lead endpoints, default details, required function, aged case, four exact visible and accessibility-tree names, zero browser exceptions'},null,2));
} finally {
  clearTimeout(limit);
  const closed=new Promise(r=>chrome.once('exit',r));
  chrome.kill(); await closed;
  await rm(profile,{recursive:true,force:true});
}
