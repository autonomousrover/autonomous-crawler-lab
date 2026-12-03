"""Bounded quasi-static mission model. No calibrated hardware or cell-voltage claim."""
from __future__ import annotations
import argparse,copy,csv,gzip,hashlib,importlib.metadata,json,math,platform,subprocess
from datetime import datetime,timezone
from pathlib import Path
import numpy as np
import pandas as pd
import pvlib
from experiments.afton_energy_drive import load_route,drive_point,energy_bound
from experiments.afton_power_budget import load_budget
from experiments.solar_power import discharge as reserve_transient
ROOT=Path(__file__).resolve().parents[1]

def cap_useful_wh(capacitance_f):return .5*capacitance_f*(25-16)/3600

def reserve_ready(capacitance_f,cap_wh):
 voltage=math.sqrt(16+7200*max(0,cap_wh)/capacitance_f)
 return reserve_transient(capacitance_f=capacitance_f,initial_v=voltage,load_w=6.025,duration_s=5)['completed']

def can_restart(battery_wh,cap_wh,capacity_wh,restart_soc,cap_required_wh):
 return battery_wh>=capacity_wh*restart_soc and cap_wh>=cap_required_wh

def storage_step(battery_wh,floor_wh,solar_w,load_w,dt_s,capacity_wh,eta_c,eta_d,charge_limit_w,charging_enabled):
 """Bus ledger: PV + initial storage = final storage + served + loss + spill."""
 h=dt_s/3600;pv=solar_w*h;load=load_w*h
 direct=min(pv,load);deficit=load-direct;surplus=pv-direct
 discharge=min(max(0,battery_wh-floor_wh),deficit/eta_d)
 served=direct+discharge*eta_d;loss=discharge*(1-eta_d)
 # Declared hypothetical constant-current energy cap with linear taper at80%SOC.
 taper=min(1,max(0,(1-battery_wh/capacity_wh)/.2))
 charge=min(surplus,charge_limit_w*taper*h,max(0,capacity_wh-battery_wh)/eta_c) if charging_enabled else 0
 loss+=charge*(1-eta_c)
 return dict(battery_wh=battery_wh-discharge+charge*eta_c,load_served_wh=served,
  unserved_wh=load-served,loss_wh=loss,spill_wh=surplus-charge,charge_bus_wh=charge,
  discharge_storage_wh=discharge)

def solar_table(config,route):
 """One-minute pvlib Ineichen clear-sky reference, vectorized body-fixed POA."""
 start=pd.Timestamp(config['start']);end=start+pd.Timedelta(hours=config['duration_h'])
 times=pd.date_range(start,end,freq='60s')
 loc=pvlib.location.Location(config['latitude'],config['longitude'],tz='America/Chicago',altitude=218)
 pos=loc.get_solarposition(times);cs=loc.get_clearsky(times,model='ineichen',solar_position=pos)
 normals=np.array([r['normal_enu'] for r in route]);tilt=np.degrees(np.arccos(np.clip(normals[:,2],-1,1)))
 az=np.degrees(np.arctan2(normals[:,0],normals[:,1]))%360
 poa=pvlib.irradiance.get_total_irradiance(tilt[None,:],az[None,:],
  pos.apparent_zenith.to_numpy()[:,None],pos.azimuth.to_numpy()[:,None],
  cs.dni.to_numpy()[:,None],cs.ghi.to_numpy()[:,None],cs.dhi.to_numpy()[:,None],
  albedo=.2,model='isotropic')['poa_global']
 return {'t_s':np.arange(len(times))*60.,'times':times,'poa':np.maximum(0,np.asarray(poa)),
  'ghi':cs.ghi.to_numpy(),'dni':cs.dni.to_numpy(),'dhi':cs.dhi.to_numpy(),
  'zenith':pos.apparent_zenith.to_numpy(),'azimuth':pos.azimuth.to_numpy(),
  'tilt':tilt,'panel_azimuth':az}

def simulate(config,case,route,solar):
 c=copy.deepcopy(config);c.update(case)
 cap=cap_useful_wh(c['capacitance_f']);capacity=5.55*c['usable_fraction']
 E=capacity*c['initial_soc'];C=cap;initial=E+C
 ss=np.array([r['s_m'] for r in route]);zs=np.array([r['z_m'] for r in route]);end=ss[-1]
 s=float(c.get('initial_position_m',0));t=0.;mode='boot';mode_elapsed=0.;awake_elapsed=0.
 complete=False;failed=False;stalled=False;stall_time=0.;shutdown_ok=True
 events=[];trace=[];steps=[];prev_state=None;shutdown_count=0;restart_count=0;max_residual=0.
 totals={k:0. for k in ['solar_wh','load_wh','unserved_wh','loss_wh','spill_wh','cap_loss_wh']};components={}
 def event(name):events.append(dict(t_s=round(t,6),time=(pd.Timestamp(c['start'])+pd.Timedelta(seconds=t)).isoformat(),event=name,distance_m=s,battery_wh=E))
 def stop(reason):
  nonlocal mode,mode_elapsed,shutdown_count
  mode='shutdown';mode_elapsed=0.;shutdown_count+=1;event(reason)
 event('mission_start')
 reserve_admission_failed=not reserve_ready(c['capacitance_f'],C)
 if reserve_admission_failed:mode='sleep';event('reserve_admission_inhibited')
 while t<c['duration_h']*3600-1e-8:
  idx=min(len(route)-1,max(0,int(np.searchsorted(ss,s,side='right')-1)))
  r=route[idx];angle=r['slope_raw_rad'] if c.get('raw_grade') else r['slope_rad']
  poa=float(np.interp(t,solar['t_s'],solar['poa'][:,idx]))
  pv=poa/1000*c['panel_w']*c['temperature_factor']*c['pv_to_bus']*c['shade_factor']
  daytime=solar['zenith'][min(int(t/60),len(solar['zenith'])-1)]<90
  if mode=='sleep' and not failed and daytime and can_restart(E,C,capacity,c['restart_soc'],c['shutdown_storage_wh']) and reserve_ready(c['capacitance_f'],C):
   mode='boot';mode_elapsed=0.;awake_elapsed=0.;restart_count+=1;event('restart_boot')
  if mode in ['boot','active'] and E<=capacity*c['stop_soc']+1e-10:stop('low_energy_stop')
  elif mode in ['boot','active'] and c['compute_mode']=='periodic' and not daytime:stop('night_stop')
  phase='off';speed=0.;motor=0.;drive=None;phase_remaining=float('inf')
  if mode=='shutdown':state='shutdown';phase='shutdown'
  elif mode=='sleep':state='sleep'
  elif mode=='boot':state='boot';phase='boot'
  else:
   if c['compute_mode']=='periodic':
    q=awake_elapsed%c['compute_period_s']
    phase,boundary=next((ph,endq) for ph,endq in [('boot',30),('run',120),('shutdown',130),('off',c['compute_period_s'])] if q<endq-1e-8)
    phase_remaining=boundary-q
   else:phase='run'
   if complete or stalled or failed:state='parked_awake'
   else:
    state='driving';drive=drive_point(angle,c['speed_m_s'],c['mass_kg'],c['drive'])
    speed=drive['speed_m_s'];motor=drive['electrical_w']
    if c.get('energy_only'):
     speed=c['speed_m_s'];motor=drive['required_force_n']*speed/math.cos(angle)/c['bound_efficiency']
    if speed==0:state=drive['status']
  budget_state=state if state in ['driving','sleep','boot','shutdown','parked_awake'] else 'driving'
  budget=load_budget(budget_state,phase,c['compute_mode'],
   {'controller_mode':'coordinated' if c['compute_mode']=='periodic' else 'awake',
    'pi_run_w':c['pi_run_w'],'pi_shutdown_w':6.,'reserve_leakage_w':0.})
  comp=budget['components'].copy();comp['motor_bus_w']=motor
  cap_requested_output=0.
  if mode=='shutdown':
   cap_requested_output=(comp['compute_bus_w']+comp['pi_bleed_bus_w'])*.85
   comp['compute_bus_w']=0.;comp['pi_bleed_bus_w']=0.
  stopped=state!='driving';on_slope=s>0 and abs(angle)>.02
  if stopped and on_slope and c['parking']=='active':comp['holding_bus_w']=c['holding_w']
  elif stopped and on_slope and c['parking']=='none' and not failed:
   failed=True;event('parking_failed_rollback');s=max(0,s-c['rollback_m']);event('rollback_position_retained')
  load=sum(comp.values())
  dt=c['drive_dt_s'] if state in ['driving','stall','slip','boot','shutdown'] else c['park_dt_s']
  dt=min(dt,c['duration_h']*3600-t,phase_remaining)
  if speed>0 and s<end:dt=min(dt,max(1e-7,(ss[min(idx+1,len(ss)-1)]-s)/speed))
  if mode=='shutdown':dt=min(dt,max(1e-7,c['shutdown_s']-mode_elapsed))
  elif mode=='boot':dt=min(dt,max(1e-7,30-mode_elapsed))
  # Reserve charge is a separate bus sink. Refill while battery is above stop policy
  # or direct PV can support it. Leakage is taken from actual cap storage every step.
  cap_charge=0. if mode=='shutdown' else min(c['cap_charge_bus_w'],max(0,cap-C)*3600/dt/c['bus_to_cap']) if E>capacity*c['stop_soc'] or pv>load else 0.
  load+=cap_charge
  if mode in ['boot','active'] and load>pv and E>capacity*c['stop_soc']:
   dt=min(dt,(E-capacity*c['stop_soc'])*c['eta_discharge']*3600/(load-pv))
  dt=max(1e-7,dt)
  out=storage_step(E,0,pv,load,dt,capacity,c['eta_charge'],c['eta_discharge'],c['charge_current_a']*c['charge_voltage_assumed_v'],c['charging_enabled'])
  frac=min(1,out['load_served_wh']/(load*dt/3600)) if load else 1.
  cap_in=cap_charge*dt/3600*frac*c['bus_to_cap']
  leak=min(C,.004*dt/3600);available_cap=C-leak
  requested_cap=cap_requested_output/c['cap_to_output']*dt/3600
  if requested_cap:
   transient=reserve_transient(capacitance_f=c['capacitance_f'],initial_v=math.sqrt(16+7200*available_cap/c['capacitance_f']),load_w=cap_requested_output,duration_s=dt,efficiency=c['cap_to_output'])
   cap_out=min(available_cap,transient['capacitor_work_j']/3600);cap_useful=transient['delivered_energy_j']/3600
  else:cap_out=0.;cap_useful=0.
  cap_losses=cap_charge*dt/3600*frac*(1-c['bus_to_cap'])+cap_out-cap_useful+leak
  C=min(cap,max(0,C+cap_in-cap_out-leak));E=out['battery_wh']
  served=out['load_served_wh']-cap_charge*dt/3600*frac+cap_useful
  totals['solar_wh']+=pv*dt/3600;totals['load_wh']+=served
  totals['unserved_wh']+=out['unserved_wh']+max(0,cap_requested_output*dt/3600-cap_useful)
  totals['loss_wh']+=out['loss_wh']+cap_losses;totals['spill_wh']+=out['spill_wh'];totals['cap_loss_wh']+=cap_losses
  for k,v in comp.items():components[k]=components.get(k,0)+v*dt/3600*frac
  components['compute_from_cap_output_wh']=components.get('compute_from_cap_output_wh',0)+cap_useful
  if mode=='shutdown' and cap_useful+1e-10<cap_requested_output*dt/3600:
   if shutdown_ok:event('shutdown_voltage_or_energy_unqualified')
   shutdown_ok=False
  if stopped and on_slope and c['parking']=='active' and frac<1-1e-8 and not failed:
   failed=True;event('active_hold_power_failed');s=max(0,s-c['rollback_m']);event('rollback_position_retained')
  if not failed:s=min(end,s+speed*dt*frac)
  if state in ['stall','slip']:
   stall_time+=dt
   if stall_time>=c['stall_timeout_s']-1e-8 and not stalled:stalled=True;event('traction_or_torque_failure_latched')
  steps.append(dict(t_s=t+dt,dt_s=dt,state=state,compute_phase=phase,distance_m=s,
   battery_wh=E,cap_wh=C,solar_input_wh=pv*dt/3600,load_served_wh=served,
   load_requested_bus_w=load,cap_requested_output_w=cap_requested_output,
   cap_output_wh=cap_useful,cap_charge_bus_wh=cap_charge*dt/3600*frac,
   battery_charge_bus_wh=out['charge_bus_wh'],battery_discharge_storage_wh=out['discharge_storage_wh'],
   loss_wh=out['loss_wh']+cap_losses,spill_wh=out['spill_wh'],unserved_wh=out['unserved_wh']+max(0,cap_requested_output*dt/3600-cap_useful)))
  residual=initial+totals['solar_wh']-E-C-totals['load_wh']-totals['loss_wh']-totals['spill_wh']
  max_residual=max(max_residual,abs(residual));t+=dt;mode_elapsed+=dt
  if mode=='active':awake_elapsed+=dt
  if mode=='shutdown' and mode_elapsed>=c['shutdown_s']-1e-6:
   mode='sleep';mode_elapsed=0.;event('shutdown_complete' if shutdown_ok else 'shutdown_integrity_failed')
  elif mode=='boot' and mode_elapsed>=30-1e-6:
   mode='active';mode_elapsed=0.;awake_elapsed=30.;event('boot_complete')
  if not complete and s>=end-1e-7:complete=True;event('route_complete')
  if state!=prev_state:event('state:'+state);prev_state=state
  if not trace or t-trace[-1]['t_s']>=60-1e-6 or t>=c['duration_h']*3600-1e-7 or state!=trace[-1]['state']:
   trace.append(dict(t_s=t,time=(pd.Timestamp(c['start'])+pd.Timedelta(seconds=t)).isoformat(),state=state,
    distance_m=s,elevation_gain_m=float(np.interp(s,ss,zs)-zs[0]),battery_wh=E,cap_wh=C,
    solar_w=pv,load_w=load+cap_requested_output,motor_w=motor,
    compute_w=comp.get('compute_bus_w',0)+cap_requested_output,poa_w_m2=poa))
 summary=dict(distance_m=s,elevation_gain_m=float(np.interp(s,ss,zs)-zs[0]),route_complete=complete,
  final_battery_wh=E,final_cap_wh=C,shutdown_count=shutdown_count,restart_count=restart_count,
  shutdown_integrity=shutdown_ok,reserve_admission_failed=reserve_admission_failed,parking_failure=failed,traction_failure=stalled,
  energy_residual_wh=max_residual,components_wh=components,**totals)
 assert max_residual<1e-7,(c['id'],max_residual)
 assert abs(sum(components.values())-totals['load_wh'])<1e-7
 assert 0<=E<=capacity+1e-9 and 0<=C<=cap+1e-9
 return dict(steps=steps,id=c['id'],label=c.get('label',c['id']),parameters=c,summary=summary,events=events,trace=trace)

def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def run(output):
 config=json.loads((ROOT/'configs/afton72/mission.json').read_text());route=load_route(ROOT);sun=solar_table(config,route)
 output=Path(output).resolve()
 if output.exists() and any(output.iterdir()):raise ValueError('Refusing to overwrite prior mission evidence')
 output.mkdir(parents=True,exist_ok=True)
 cases=[simulate(config,c,route,sun) for c in config.pop('cases')]
 for case in cases:
  rows=case.pop('steps')
  with gzip.open(output/(case['id']+'-steps.csv.gz'),'wt',newline='') as stream:
   writer=csv.DictWriter(stream,fieldnames=rows[0]);writer.writeheader();writer.writerows(rows)
  case['summary']['step_count']=len(rows)
  case['summary']['awake_hours']=sum(r['dt_s'] for r in rows if r['state']!='sleep')/3600
  case['summary']['phase_hours']={ph:sum(r['dt_s'] for r in rows if r['compute_phase']==ph)/3600 for ph in ['boot','run','shutdown','off']}
 data=dict(scope='Recorded uncalibrated quasi-static solar/energy/motion model; no hardware acceptance.',cases=cases,route=route,
  assumptions=config['assumptions'],energy_bound=energy_bound(route,config['mass_kg'],config['drive']['rolling_resistance'],config['bound_efficiency']))
 (output/'viewer-data.json').write_text(json.dumps(data,allow_nan=False,separators=(',',':'))+'\n')
 (output/'summary.json').write_text(json.dumps({c['id']:c['summary'] for c in cases},indent=2)+'\n')
 for c in cases:
  with (output/(c['id']+'.csv')).open('w') as f:
   writer=csv.DictWriter(f,fieldnames=c['trace'][0]);writer.writeheader();writer.writerows(c['trace'])
  (output/(c['id']+'-events.json')).write_text(json.dumps(c['events'],indent=2)+'\n')
 with (output/'solar-reference.csv').open('w') as f:
  w=csv.writer(f);w.writerow(['time','ghi_w_m2','dni_w_m2','dhi_w_m2','solar_zenith_deg','solar_azimuth_deg','start_poa_w_m2','start_panel_tilt_deg','start_panel_azimuth_deg'])
  for i,time in enumerate(sun['times']):w.writerow([time.isoformat(),sun['ghi'][i],sun['dni'][i],sun['dhi'][i],sun['zenith'][i],sun['azimuth'][i],sun['poa'][i,0],sun['tilt'][0],sun['panel_azimuth'][0]])
 import matplotlib;matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 fig,axs=plt.subplots(3,1,figsize=(11,9),sharex=True)
 for c in cases[:5]:
  x=np.array([r['t_s']/3600 for r in c['trace']]);axs[0].plot(x,[r['battery_wh'] for r in c['trace']],label=c['id']);axs[1].plot(x,[r['distance_m'] for r in c['trace']]);axs[2].plot(x,[r['solar_w'] for r in c['trace']])
 for ax,label in zip(axs,['Battery energy (Wh)','Route chainage (m)','Clear-sky PV at bus (W)']):ax.set_ylabel(label);ax.grid(alpha=.25)
 axs[0].legend(fontsize=7);axs[2].set_xlabel('Mission time (h), local start 2022-09-07 00:00 CDT')
 fig.suptitle('Afton 72-hour modeled mission • assumed charging and parking • no hardware acceptance');fig.tight_layout();fig.savefig(output/'mission.svg');plt.close(fig)
 inputs=['configs/afton72/mission.json','configs/afton72/power-budget.json','results/afton/terrain/terrain_pipeline.json','results/afton/mission.json','experiments/afton_solar_mission.py','experiments/afton_power_budget.py','experiments/afton_energy_drive.py']
 manifest=dict(executed_at=datetime.now(timezone.utc).isoformat(),source_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
  command='python -m experiments.afton_solar_mission --output '+str(output.relative_to(ROOT)),python=platform.python_version(),platform=platform.platform(),
  versions={p:importlib.metadata.version(p) for p in ['numpy','pandas','pvlib','scipy','matplotlib','h5py']},inputs={p:digest(ROOT/p) for p in inputs},
  outputs={str(p.relative_to(ROOT)):digest(p) for p in output.iterdir() if p.is_file() and p.name!='manifest.json'})
 (output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
 print(json.dumps({c['id']:{k:c['summary'][k] for k in ['distance_m','route_complete','solar_wh','load_wh','shutdown_count','restart_count','energy_residual_wh']} for c in cases},indent=2))
if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);run(parser.parse_args().output)
