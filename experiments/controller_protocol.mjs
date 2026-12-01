// Reproducible host experiment. This module never opens a vehicle/network interface.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import os from 'node:os';
import {fileURLToPath} from 'node:url';
import {execFileSync} from 'node:child_process';
import {Controller} from '../fixtures/controller/control-model.mjs';

const root=path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const config=JSON.parse(fs.readFileSync(path.join(root,'configs/controller_protocol.json')));
const contract=config.expected_contract;
const rows=[],scenarios=[];
const packet=(seq,extra={})=>({seq,steer:0,throttle:0,deadman:false,...extra});
function record(id,time,action,c,accepted=''){
 const output=c.outputs();
 rows.push({scenario:id,time_ms:time,action,state:c.state,esc_us:output.esc??'',servo_us:output.servo??'',permit:output.permit,accepted});
}
function receive(id,c,p,t){const accepted=c.receive(p,t);c.tick(t);record(id,t,'receive-and-tick',c,accepted);return accepted;}
function ready(id){
 const c=new Controller();let firstArmed=null;
 for(let t=0;t<=3000;t+=config.tick_ms){
  c.receive(packet(t/config.tick_ms),t);
  if(t===0)c.arm(t);
  c.tick(t);record(id,t,'neutral-synchronization',c);
  if(c.state==='armed'&&firstArmed===null)firstArmed=t;
 }
 return {c,firstArmed};
}
function result(id,checks,values){scenarios.push({id,checks,passed:Object.values(checks).every(Boolean),result:values});}
{
 const id='startup',c=new Controller();record(id,0,'boot',c);
 c.receive(packet(1,{throttle:1}),0);const armed=c.arm(0);record(id,0,'non-neutral-arm-request',c);
 result(id,{boot_inhibited:c.outputs().esc===null,non_neutral_rejected:armed===false},{state:c.state,permit:c.outputs().permit});
}
{
 const id='neutral-synchronization';const {c,firstArmed}=ready(id);
 result(id,{required_neutral_window:firstArmed===contract.neutral_window_ms,armed_at_end:c.state==='armed',neutral_output:c.outputs().esc===contract.neutral_us},{first_armed_at_ms:firstArmed,state:c.state});
}
{
 const id='throttle-and-release';const {c}=ready(id);
 for(let t=3050;t<=4000;t+=config.tick_ms)receive(id,c,packet(t/config.tick_ms,{deadman:true,throttle:1,steer:-1}),t);
 const peak=c.outputs().esc;
 receive(id,c,packet(81,{deadman:false,throttle:1}),4050);
 result(id,{bounded_forward:peak===contract.maximum_forward_us,release_immediately_neutral:c.outputs().esc===contract.neutral_us},{peak_esc_us:peak,released_esc_us:c.outputs().esc});
}
{
 const id='link-loss';const {c}=ready(id);let timeoutAt=null;
 for(let t=3050;t<=3300;t+=config.tick_ms){c.tick(t);record(id,t,'no-packet',c);if(c.state==='timeout'&&timeoutAt===null)timeoutAt=t;}
 receive(id,c,packet(100,{deadman:true,throttle:1}),3350);
 result(id,{expires_at_boundary:timeoutAt===3000+contract.freshness_ms,reconnect_latched:c.state==='timeout',neutral_after_reconnect:c.outputs().esc===contract.neutral_us},{timeout_at_ms:timeoutAt,state:c.state});
}
{
 const id='late-receive';const {c}=ready(id);
 receive(id,c,packet(61,{deadman:true,throttle:1}),3050);
 receive(id,c,packet(62,{deadman:true,throttle:1}),4000);
 result(id,{expiry_before_renewal:c.state==='timeout',late_packet_cannot_drive:c.outputs().esc===contract.neutral_us},{state:c.state,esc_us:c.outputs().esc});
}
{
 const id='physical-stop';const {c}=ready(id);c.setStop(false);record(id,3100,'physical-stop-open',c);
 const disabled=c.outputs().permit===false;c.setStop(true);record(id,3150,'physical-stop-reclosed',c);
 result(id,{open_inhibits_model_outputs:disabled,reclosure_requires_rearm:c.state==='disarmed'&&c.outputs().permit===false},{state:c.state,permit_after_reclose:c.outputs().permit});
}
{
 const id='soft-stop';const {c}=ready(id);c.stop();record(id,3100,'soft-stop',c);
 result(id,{software_stop_is_neutral:c.outputs().esc===contract.neutral_us,does_not_claim_power_cut:c.outputs().permit===true},{state:c.state,permit:c.outputs().permit,esc_us:c.outputs().esc});
}
{
 const id='invalid-traffic';const {c}=ready(id);
 const accepted=[receive(id,c,packet(60),3100),receive(id,c,packet(61,{throttle:NaN}),3150),receive(id,c,packet(62,{steer:2}),3200)];
 c.tick(3250);record(id,3250,'expiry-after-rejected-traffic',c);
 result(id,{invalid_packets_rejected:accepted.every(x=>x===false),rejected_traffic_cannot_renew:c.state==='timeout'},{rejected_packets:accepted.filter(x=>!x).length,state:c.state});
}
if(JSON.stringify(scenarios.map(s=>s.id))!==JSON.stringify(config.scenarios))throw new Error('Scenario inventory differs from registered configuration');
const summary={schema_version:1,scope:config.scope,all_acceptance_checks_passed:scenarios.every(s=>s.passed),
 assumptions:['Simulated monotonic milliseconds; 50 ms host tick, not measured MCU scheduling','Packets are function calls; no RF, network queue, authentication, ESC, GPIO or electrical behavior is modeled','Neutral/permit outputs are model requests, not measured braking or independent hardware stops'],scenarios};
const inputPaths=['configs/controller_protocol.json','experiments/controller_protocol.mjs','fixtures/controller/control-model.mjs','fixtures/controller/SOURCE.json','research/notebooks/controller-command-replay-001.md'];
const manifest={schema_version:1,executed_at:new Date().toISOString(),node:process.versions.node,platform:process.platform,architecture:process.arch,os_release:os.release(),
 base_commit_before_run:execFileSync('git',['rev-parse','HEAD'],{cwd:root,encoding:'utf8'}).trim(),
 input_sha256:Object.fromEntries(inputPaths.map(p=>[p,crypto.createHash('sha256').update(fs.readFileSync(path.join(root,p))).digest('hex')]))};
const index=process.argv.indexOf('--output');
const output=index>=0?process.argv[index+1]:path.join(root,'results/controller_protocol');
if(!output)throw new Error('--output needs a directory');
fs.mkdirSync(output,{recursive:true});
fs.writeFileSync(path.join(output,'summary.json'),JSON.stringify(summary,null,2)+'\n');
fs.writeFileSync(path.join(output,'run-manifest.json'),JSON.stringify(manifest,null,2)+'\n');
const keys=['scenario','time_ms','action','state','esc_us','servo_us','permit','accepted'];
const csv=v=>/[",\n]/.test(String(v))?'"'+String(v).replaceAll('"','""')+'"':String(v);
fs.writeFileSync(path.join(output,'events.csv'),[keys.join(','),...rows.map(r=>keys.map(k=>csv(r[k])).join(','))].join('\n')+'\n');
console.log(JSON.stringify({scenario_count:scenarios.length,event_count:rows.length,passed:summary.all_acceptance_checks_passed}));
if(!summary.all_acceptance_checks_passed)process.exitCode=1;
