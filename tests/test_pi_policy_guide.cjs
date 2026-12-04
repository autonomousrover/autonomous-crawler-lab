const test = require('node:test');
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const guide = require('../engineering/pi-wake-battery/policy-guide.js');
const root = path.resolve(__dirname, '..');
const p = JSON.parse(fs.readFileSync(path.join(root,'configs/pi-wake-battery/protocol.json')));
const raw = JSON.parse(fs.readFileSync(path.join(root,'results/pi-wake-battery/viewer-data.json')));
function fixture(policy, pack='gens850', overrides={}) {
 const source=raw.cases.find(c=>c.pack_id===pack&&c.course==='afton'&&c.initial_mode==='equal_wh'&&c.environment==='clear'&&c.policy==='bounded');
 return {...source,policy,policy_parameters:{...source.parameters,boot_timeout_s:45,shutdown_timeout_s:15,...overrides}};
}
test('fixed-SOC uses selected usable capacity, not a fixed Wh or permanent-on promise',()=>{
 const a=guide.describe(fixture('fixed_soc')),b=guide.describe(fixture('fixed_soc','gens5000'));
 assert.equal(a.wake_wh,fixture('fixed_soc').summary.usable_wh*.7);
 assert.equal(b.stop_wh,29.6*.2);
 assert.notEqual(a.wake_wh,b.wake_wh);
 assert.equal(a.continuous_power,false);
 assert.match(a.off,/night/i);
 assert.match(a.label,/70%.*20%/);
});
test('bounded explanation matches the producing Python admission contract across pack sizes',()=>{
 const expected=JSON.parse(execFileSync('python3',['-c',`import json
from experiments.pi_wake_control import Policy,required_storage_wh
c=json.load(open('configs/pi-wake-battery/protocol.json'))
from pathlib import Path
r=json.load(open('results/pi-wake-battery/viewer-data.json'))['cases']
print(json.dumps({x['pack_id']:required_storage_wh(Policy(control_reserve_wh=x['summary']['control_reserve_wh'],session_other_w=(c['controller_awake_rail_w']+c['carrier_active_rail_w'])/c['aon_efficiency']+c['esc_idle_bus_w'])) for x in r if x['policy']=='bounded' and x['course']=='afton' and x['initial_mode']=='equal_wh' and x['environment']=='clear'}))`],{cwd:root,encoding:'utf8'}));
 for(const pack of Object.keys(expected)) {
  const info=guide.describe(fixture('bounded',pack));assert.ok(Math.abs(info.wake_wh-expected[pack])<1e-12);
  assert.equal(info.session_s,65);assert.match(info.off,/job/i);assert.match(info.delay,/5 minutes/);
 }
});
test('forecast adds a paid stored-energy gate without counting future harvest as stored',()=>{
 const a=guide.describe(fixture('bounded')),b=guide.describe(fixture('forecast'));
 assert.equal(a.wake_wh,b.wake_wh);assert.equal(b.forecast_h,6);assert.equal(b.forecast_min_wh,.35);
 assert.match(b.on,/forecast/i);assert.match(b.on,/stored/i);
});
test('service priority changes motor permission, not the Pi session duration or energy threshold',()=>{
 const a=guide.describe(fixture('bounded')),b=guide.describe(fixture('service_first'));
 assert.equal(a.wake_wh,b.wake_wh);assert.equal(a.session_s,b.session_s);
 assert.equal(a.pending_task_motor_pause,false);assert.equal(b.pending_task_motor_pause,true);
});
test('full pack can still be too small to satisfy its actual protected-energy rule',()=>{
 const x=fixture('bounded');x.summary={...x.summary,control_reserve_wh:7};
 const info=guide.describe(x);assert.equal(info.wake_reachable,false);assert.match(info.capacity_note,/cannot/i);
});
test('missing captured parameters are explicit, never guessed',()=>{
 const info=guide.describe({policy:'bounded',summary:{usable_wh:5}});assert.equal(info.available,false);
});
