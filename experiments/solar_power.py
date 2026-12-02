"""Functional fail-closed power model and supercapacitor energy envelope.
No vendor SPICE models, electrical certification, actual charge or shutdown test.
"""
from pathlib import Path
import hashlib,json,math,platform,subprocess,sys
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1]
GUARDS=('profile_verified','config_verified','ntc_valid','cells_balanced','temperature_valid','protector_closed','pv_in_range')
def charge_allowed(state):
 return all(state.get(k) is True for k in GUARDS) and state.get('reset') is False

def discharge(capacitance_f=12.6,load_w=6,duration_s=5,buffer_lifecycle=True,manager_qualified=True,cells_balanced=True,initial_v=5,minimum_terminal_v=4,bank_esr_ohm=.034,path_r_ohm=.15,efficiency=.75,step_s=.001):
 if min(load_w,duration_s,capacitance_f,bank_esr_ohm,path_r_ohm)<0 or not 0<efficiency<=1 or step_s<=0:raise ValueError('Invalid physical input')
 voltage=initial_v;initial=.5*capacitance_f*voltage**2;work=delivered=0.;trace=[];hold=0.;reason='shutdown_completed'
 ready=capacitance_f>0 and buffer_lifecycle and manager_qualified and cells_balanced and initial_v>minimum_terminal_v
 if not ready:reason='startup_inhibited_or_unbuffered_lifecycle'
 else:
  for i in range(math.ceil(duration_s/step_s)):
   dt=min(step_s,duration_s-hold);r=bank_esr_ohm+path_r_ohm;p=load_w/efficiency;disc=voltage**2-4*r*p
   if disc<=0:reason='constant_power_collapse';break
   current=2*p/(voltage+math.sqrt(disc)) if p else 0
   terminal=voltage-current*r
   if terminal<minimum_terminal_v:reason='reserve_below_qualified_voltage';break
   before=.5*capacitance_f*voltage**2
   voltage-=current/capacitance_f*dt
   work+=before-.5*capacitance_f*voltage**2;delivered+=load_w*dt;hold+=dt
   if i%20==0:trace.append([hold,voltage,terminal,current,delivered])
 completed=ready and hold>=duration_s-1e-9
 if trace and trace[-1][0]!=hold:trace.append([hold,voltage,terminal,current,delivered])
 return dict(completed=completed,hold_s=hold,reason=reason,initial_energy_j=initial,final_energy_j=.5*capacitance_f*voltage**2,capacitor_work_j=work,delivered_energy_j=delivered,trace_columns=['t_s','cap_v','terminal_v','current_a','delivered_j'],trace=trace)

def run(output,protocol_path=ROOT/'configs/solar/power-protocol.json'):
 import matplotlib;matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 protocol=json.loads(protocol_path.read_text());required=protocol['commit_required_paths']
 source=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
 for p in required:
  if subprocess.check_output(['git','show',f'{source}:{p}'],cwd=ROOT)!= (ROOT/p).read_bytes():raise RuntimeError('Uncommitted execution input '+p)
 output=Path(output)
 if output.exists():raise FileExistsError(output)
 output.mkdir(parents=True);results=[]
 for case in protocol['reserve_cases']:
  r=discharge(**case['inputs']);results.append(dict(id=case['id'],inputs=case['inputs'],**r))
 guards=[]
 for c in protocol['charging_cases']:
  guards.append(c|dict(charging_enabled=charge_allowed(c['state']),watchdog_default_charge_a=1.,actual_hardware_charge_authorized=False))
 data=dict(model='Functional safety state and energy envelope; not chip SPICE',reserve=results,charging=guards,limitations=protocol['limitations'])
 (output/'results.json').write_text(json.dumps(data,indent=2)+'\n')
 fig,ax=plt.subplots(figsize=(11,5))
 for r in results:
  if r['id'] in protocol['figure_cases'] and r['trace']:ax.plot([t[0] for t in r['trace']],[t[2] for t in r['trace']],label=r['id'])
 ax.axhline(4,color='black',ls='--',label='qualified terminal floor4V');ax.set(xlabel='Source loss duration (s)',ylabel='Reserve terminal voltage (V)',title='Full lifecycle reserve — frozen functional model');ax.legend(fontsize=7);fig.tight_layout();fig.savefig(output/'reserve.svg');plt.close(fig)
 (output/'viewer.html').write_text(VIEWER)
 manifest=dict(executed_at=datetime.now(timezone.utc).isoformat(),source_commit=source,source_repository='https://github.com/pwdel/autonomous-crawler-lab',command='python -m experiments.solar_power results/solar-power',runtime=dict(python=platform.python_version(),matplotlib=matplotlib.__version__,os=platform.platform()),inputs={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in required},outputs={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in output.iterdir() if p.is_file()},limitations=protocol['limitations'])
 (output/'run-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n');return data
VIEWER='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Solar power faults and shutdown reserve</title><style>body{font:17px system-ui;max-width:1100px;margin:auto;padding:28px;background:#f5f2e9;color:#18323a}select,button{font:inherit;padding:8px}canvas{width:100%;background:white;border:1px solid #abc}table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #abc;padding:8px;text-align:left}pre{white-space:pre-wrap}a{color:#175c72}</style><h1>Power lost. Can the computer finish?</h1><p>Recorded functional simulations, not validated electronics. The reserve must power the Pi <em>and</em> its lifecycle latch. OEM battery charge limits remain unknown.</p><label>Fault / load case <select id="case"></select></label><p id="outcome"></p><canvas id="plot" width="1000" height="360" aria-label="Recorded reserve voltage over time"></canvas><pre id="inputs"></pre><h2>Charging interlocks</h2><table><thead><tr><th>Case</th><th>Modeled charger enable</th></tr></thead><tbody id="guards"></tbody></table><h2>Scope</h2><ul id="limits"></ul><p><a href="results.json">Raw recorded states</a> · <a href="run-manifest.json">Execution provenance</a></p><script>fetch('results.json').then(r=>r.json()).then(d=>{let sel=document.getElementById('case');d.reserve.forEach((r,i)=>sel.add(new Option(r.id,i)));function draw(){let r=d.reserve[sel.value||0],c=document.getElementById('plot'),x=c.getContext('2d');x.clearRect(0,0,c.width,c.height);x.strokeStyle='#ccc';for(let v=3;v<=5.5;v+=.5){let y=320-(v-3)*110;x.beginPath();x.moveTo(50,y);x.lineTo(970,y);x.stroke();x.fillText(v+' V',5,y)}x.strokeStyle=r.completed?'#177360':'#ad491d';x.lineWidth=3;x.beginPath();r.trace.forEach((a,i)=>{let px=50+a[0]/10*920,py=320-(a[2]-3)*110;i?x.lineTo(px,py):x.moveTo(px,py)});x.stroke();x.fillText('0 → 10 seconds after source loss',400,350);document.getElementById('outcome').textContent=(r.completed?'COMPLETED':'FAILED / INHIBITED')+' · '+r.hold_s.toFixed(3)+'s · '+r.reason;document.getElementById('inputs').textContent=JSON.stringify(r.inputs,null,2)}sel.onchange=draw;draw();d.charging.forEach(r=>{let tr=document.createElement('tr');for(let t of [r.id,r.charging_enabled?'Enabled only under qualified model assumptions':'INHIBITED']){let td=document.createElement('td');td.textContent=t;tr.append(td)}document.getElementById('guards').append(tr)});d.limitations.forEach(t=>{let li=document.createElement('li');li.textContent=t;document.getElementById('limits').append(li)})})</script></html>'''
if __name__=='__main__':run(ROOT/(sys.argv[1] if len(sys.argv)>1 else 'results/solar-power'))
