"""Preregistered 21d energy/task/motion screening; no hardware acceptance.

One battery and one physical shutdown bank. Battery source-origin accounts are
bookkeeping, not extra batteries. Normal shutdown uses main power; the retained
qualified capacitor is a backup. Historical038 remains a separate reproduction.
"""
from __future__ import annotations
import argparse, bisect, copy, csv, gzip, hashlib, importlib.metadata, json, math
from pathlib import Path
import platform, subprocess
from datetime import datetime, timezone
import numpy as np
from experiments.afton_energy_drive import load_route, drive_point, energy_bound
from experiments.afton_solar_mission import storage_step, solar_table, cap_useful_wh, reserve_ready

ROOT=Path(__file__).resolve().parents[1]

def replacement_mass(base_kg,old_g,pack_g,increment_g):
 if min(base_kg,old_g,pack_g,increment_g)<0 or base_kg<=0:raise ValueError('Invalid mass')
 return base_kg+(pack_g+increment_g-old_g)/1000

def storage_with_origins(E,initial_E,pv,load,dt,capacity,eta_c,eta_d,charge_limit,charging):
 out=storage_step(E,0,pv,load,dt,capacity,eta_c,eta_d,charge_limit,charging)
 draw=out['discharge_storage_wh']*min(1,max(0,initial_E/E)) if E>0 else 0
 out.update(initial_draw_wh=draw,initial_remaining_wh=max(0,initial_E-draw))
 return out

def height_at(s,route,synthetic):
 end=route[-1]['s_m'];rise=route[-1]['z_m']-route[0]['z_m']
 loops=math.floor(s/end) if synthetic else 0
 local=s-loops*end if synthetic else min(end,s)
 return loops*rise+float(np.interp(local,[r['s_m'] for r in route],[r['z_m'] for r in route]))

def control_reserve_wh(c):
 sleep=(c['controller_sleep_rail_w']+c['carrier_sleep_rail_w'])/c['aon_efficiency']+c['pi_off_rail_w']/c['compute_efficiency']+c['cap_leak_w']/c['cap_charge_efficiency']
 poll=((c['controller_poll_rail_w']-c['controller_sleep_rail_w'])+(c['carrier_active_rail_w']-c['carrier_sleep_rail_w']))/c['aon_efficiency']*c['poll_duration_s']/c['poll_interval_s']+c.get('esc_idle_bus_w',.03)*c['poll_duration_s']/c['poll_interval_s']
 return (sleep+poll)*c['control_reserve_h']/c['eta_discharge']

def service_accounting(tasks):
 completed=[x for x in tasks if x['status']=='completed']
 return dict(tasks_requested=len(tasks),tasks_completed=len(completed),tasks_on_time=sum(x['on_time'] for x in completed),tasks_missed=sum(x['status']=='expired' for x in tasks),tasks_pending=sum(x['status'] in ['pending','running'] for x in tasks),tasks_failed=sum(x['status']=='failed' for x in tasks),tasks_deferred=sum(x.get('deferred',False) for x in tasks))

def screen_batteries(c,packs,route):
 from experiments.afton_energy_drive import DEFAULTS
 rows=[]
 baseline_motor=None
 for p in packs:
  mass=p['pack_mass_g'] if p['pack_mass_g'] is not None else c['old_battery_g']
  inc=p['incremental_adapter_mount_mass_g'];total=replacement_mass(c['base_mass_kg'],c['old_battery_g'],mass,inc)
  motor=0.;duration=0.;status='complete';peak=0
  for a,b in zip(route,route[1:]):
   d=drive_point(a['slope_rad'],c['speed_m_s'],total,DEFAULTS);peak=max(peak,d['electrical_w'])
   if not d['speed_m_s']:status=d['status'];break
   dt=(b['s_m']-a['s_m'])/d['speed_m_s'];motor+=d['electrical_w']*dt/3600;duration+=dt
  if baseline_motor is None:baseline_motor=motor
  sensitivities=[]
  massrange=p['modeled_mass_range_g']
  for chassis in c['chassis_mass_delta_kg']:
   for old in c['old_battery_range_g']:
    for pm in massrange:
     for adapter in p['incremental_adapter_mount_mass_range_g']:
      for crr in [.04,.08,.16]:
       for eff in [.3,.5,.7]:
        mt=replacement_mass(c['base_mass_kg']+chassis,old,pm,adapter)
        sensitivities.append(energy_bound(route,mt,crr,eff)['electrical_work_wh'])
  bounds=energy_bound(route,total,.08,.5)
  rows.append(dict(pack_id=p['id'],part_number=p['part_number'],manufacturer=p['manufacturer'],total_mass_kg=total,mass_delta_g=(total-c['base_mass_kg'])*1000,nominal_wh=p['nominal_energy_wh'],usable_wh=p['nominal_energy_wh']*c['usable_fraction'],pack_mass_g=mass,incremental_mass_g=inc,energy_bound_wh=bounds['electrical_work_wh'],energy_bound_range_wh=[min(sensitivities),max(sensitivities)],motor_wh=motor,motor_penalty_wh=motor-baseline_motor,drive_duration_s=duration,drive_status=status,peak_motor_bus_w=peak,motor_only_nominal_current_a=peak/7.4,simultaneous_peak_bus_w=peak+6.025/.85+.966/.85+.03+.15+.24,simultaneous_nominal_input_current_a=(peak+6.025/.85+.966/.85+.03+.15+.24)/7.4/.92,current_screen_boundary="Nominal7.4V assumed,busplusPi6W/controllerpoll/carrier/ESC/steering/switch; no measuredsag,peakcurrentorconverterqualification",hardware_admissible=False,qualification='Numerical candidate only; installed charging, complete-path current, sag and mechanical fit unqualified'))
 return rows

def simulate(c,case,pack,route,sun,drive_params):
 from experiments.pi_wake_control import Policy, energy_admission, nominal_session_energy_wh, required_storage_wh
 c=copy.deepcopy(c);c.update(case.get('overrides',{}))
 synthetic=case['course']=='synthetic';environment=case['environment'];policy=case['policy'];capacity=pack['nominal_energy_wh']*c['usable_fraction']
 E=min(capacity,c['initial_absolute_wh'] if case['initial_mode']=='equal_wh' else capacity*c['initial_soc']);initial_E=E;initial=E
 capmax=cap_useful_wh(c['capacitance_f']);C=capmax;initial+=C
 F=c['capacitance_f'];qualified=reserve_ready(F,capmax)
 reserve=control_reserve_wh(c);packmass=pack['pack_mass_g'] if pack['pack_mass_g'] is not None else c['old_battery_g']
 totalmass=replacement_mass(c['base_mass_kg'],c['old_battery_g'],packmass,pack['incremental_adapter_mount_mass_g'])
 other=(c['controller_awake_rail_w']+c['carrier_active_rail_w'])/c['aon_efficiency']+c['esc_idle_bus_w']
 admission=Policy(control_reserve_wh=reserve,session_other_w=other,storage_to_bus_efficiency=c['eta_discharge'],energy_margin=c['admission_margin'],boot_s=c['boot_s'],work_s=c['work_s'],shutdown_s=c['shutdown_s'],boot_w=c['pi_boot_rail_w'],work_w=c['pi_run_rail_w'],shutdown_w=c['pi_shutdown_rail_w'],compute_efficiency=c['compute_efficiency'],switch_loss_wh=c['switch_loss_wh'])
 t=0.;s=0.;phase='off';phase_left=0.;last_completed=-math.inf;last_off=-math.inf;retry=0;drive_enabled=False;stalled=False;stalltime=0.;parking_failed=False;completion=None;tasks=[];completed_count=0;active_task=None;work_elapsed=0.;next_request=0.;next_poll=0.;poll_until=0.;events=[];trace=[];steps=[];wait_start=0.;waits=[];in_wait=True;start_energy=E
 totals={k:0. for k in ['solar_wh','load_wh','unserved_wh','loss_wh','spill_wh','initial_energy_consumed_wh','solar_energy_consumed_wh','initial_storage_draw_wh','solar_storage_draw_wh','controller_hours','controller_awake_hours','drive_hours','poll_hours','after72h_solar_wh','after72h_load_wh','after7d_solar_wh','after7d_load_wh']};components={};phase_hours={k:0. for k in ['boot','run','shutdown','off']};maxres=0.;max_task_lateness=0.;shutdown_ok=True
 ss=[r['s_m'] for r in route];end=ss[-1];z0=route[0]['z_m'];mission_end=c['duration_h']*3600
 def event(name,**extra):events.append(dict(t_s=round(extra.pop('at_s',t),6),event=name,battery_wh=E,cap_wh=C,distance_m=s,**extra))
 def solar_at(now,idx):
  v=float(np.interp(now,sun['t_s'],sun['poa'][:,idx]))/1000*c['panel_w']*c['temperature_factor']*c['pv_to_bus']
  factor=.8 if environment=='shade80' else .4 if environment=='shade40' else 1.
  if environment=='lowharvest_recovery' and 4*86400<=now<7*86400:factor=.1
  return v*factor
 def shut(reason):
  nonlocal phase,phase_left,active_task,work_elapsed
  if active_task is not None:
   active_task['status']='failed';active_task['failure_reason']='power_session_ended_without_checkpoint'
   event('inflight_task_failed_on_shutdown',task_id=active_task['id']);active_task=None;work_elapsed=0.
  phase='shutdown';phase_left=c['shutdown_s'];event(reason)
 event('mission_start',initial_wh=E,control_reserve_wh=reserve)
 while t<mission_end-1e-7:
  local=s%end if synthetic else min(s,end-1e-9)
  idx=min(len(route)-2,max(0,bisect.bisect_right(ss,local)-1));r=route[idx]
  sunidx=min(len(sun['zenith'])-1,int(t/60));daylight=sun['zenith'][sunidx]<90;pv=solar_at(t,idx)
  # Timer wakes at every request grid, including dark periods; all failed polls cost energy.
  if t>=next_poll-1e-7:
   poll_until=t+c['poll_duration_s']*(3 if environment=='offline' else 1);next_poll+=c['poll_interval_s']
  if t>=next_request-1e-7:
   if daylight:
    tasks.append(dict(id=len(tasks),requested_s=t,deadline_s=t+c['task_deadline_s'],status='pending',deferred=False));event('observation_requested',task_id=tasks[-1]['id'])
   next_request+=c['task_interval_s']
  for task in tasks[-2:]:
   if task['status']=='pending' and t>=task['deadline_s']-1e-7:task['status']='expired';event('task_deadline_missed',task_id=task['id'])
  pending=next((x for x in tasks[-2:] if x['status']=='pending'),None)
  if phase=='off':
   if pending:
    admit=bool(energy_admission(E,admission,reserve_qualified=qualified and C>=capmax-1e-6)) and daylight and t-last_off>=c['cooldown_s'] and not parking_failed
    if policy=='fixed_soc':admit=E>=capacity*c['restart_soc'] and qualified and C>=capmax-1e-6 and daylight and not parking_failed
    elif policy=='forecast' and admit:
     future=min(mission_end,t+c['forecast_h']*3600);samples=np.arange(t,future+1,300);forecast=sum(max(0,solar_at(float(x),idx)-.06)*300/3600 for x in samples[:-1]);admit=admit and forecast>=c['forecast_min_wh']
    if admit:
     phase='boot';phase_left=c['boot_s'];event('boot_admitted',task_id=pending['id']);retry+=1
    else:
     if not pending['deferred']:event('task_deferred',task_id=pending['id'])
     pending['deferred']=True
  if phase=='run':
   if active_task is None and pending:active_task=pending;active_task['status']='running';work_elapsed=0.;event('work_started',task_id=active_task['id'])
   if policy=='fixed_soc' and (E<=capacity*c['stop_soc']+1e-8 or not daylight):shut('fixed_soc_stop')
   elif policy!='fixed_soc' and active_task is None:shut('bounded_work_complete')
  # A fixed-SOC baseline may waste energy, but must still preserve emergency clean cut accounting.
  if phase in ['boot','run'] and E<=.03:shut('emergency_energy_shutdown')
  is_poll=t<poll_until-1e-7;fresh=t-last_completed<=c['plan_max_age_s'];canmove=daylight and fresh and not parking_failed and not stalled and (synthetic or completion is None) and (phase=='off' or policy=='fixed_soc' and phase=='run')
  protected=capacity*c['stop_soc'] if policy=='fixed_soc' else reserve+(max(0,phase_left)*c['pi_shutdown_rail_w']/c['compute_efficiency']/3600/c['eta_discharge'] if phase=='shutdown' else 0)
  if c.get('defer_motor_for_pending_task',False) and pending is not None:canmove=False
  if not drive_enabled and E>protected+c['drive_energy_hysteresis_wh']:drive_enabled=True
  if E<=protected+1e-8:drive_enabled=False
  speed=motor=0.;drive=None
  if canmove and drive_enabled:
   drive=drive_point(r['slope_rad'],c['speed_m_s'],totalmass,drive_params);speed=drive['speed_m_s'];motor=drive['electrical_w']
  moving=motor>0
  awake=moving or phase!='off' or is_poll
  controller=c['controller_poll_rail_w'] if is_poll else c['controller_awake_rail_w'] if awake else c['controller_sleep_rail_w']
  comp={'controller_bus_w':controller/c['aon_efficiency'],'carrier_bus_w':(c['carrier_active_rail_w'] if awake else c['carrier_sleep_rail_w'])/c['aon_efficiency'],'pi_bus_w':c[{'off':'pi_off_rail_w','boot':'pi_boot_rail_w','run':'pi_run_rail_w','shutdown':'pi_shutdown_rail_w'}[phase]]/c['compute_efficiency'],'pi_bleed_bus_w':0 if phase=='off' else .025/c['compute_efficiency'],'esc_bus_w':c['esc_idle_bus_w'] if awake else 0.,'steering_bus_w':c['steering_bus_w'] if moving else 0.,'motor_bus_w':motor,'holding_bus_w':0.}
  state='driving' if moving else 'compute' if phase!='off' else 'poll' if is_poll else 'waiting'
  on_slope=s>0 and abs(r['slope_rad'])>.02
  if not speed and on_slope and environment=='active_hold':comp['holding_bus_w']=2.
  if not speed and on_slope and environment=='no_brake' and not parking_failed:
   parking_failed=True;s=max(0,s-2.);event('parking_failed_rollback_indicator')
  dt=min(c['drive_dt_s'] if moving else c['park_dt_s'],mission_end-t,next_request-t,next_poll-t)
  if phase in ['boot','shutdown']:dt=min(dt,phase_left)
  if active_task is not None and phase=='run':dt=min(dt,c['work_s']-work_elapsed)
  if is_poll:dt=min(dt,poll_until-t)
  # Split day/night, weather, low-energy and plan-expiry boundaries.
  dt=min(dt,60-t%60 if 60-t%60>1e-7 else 60)
  if speed:
   dt=min(dt,(ss[idx+1]-local)/speed)
   if t-last_completed<c['plan_max_age_s']:dt=min(dt,last_completed+c['plan_max_age_s']-t+1e-6)
  load=sum(comp.values());integrated_phase=phase
  if moving and load>pv and E>protected:dt=min(dt,(E-protected)*c['eta_discharge']*3600/(load-pv))
  if policy=='fixed_soc' and phase in ['boot','run'] and load>pv and E>capacity*c['stop_soc']:dt=min(dt,(E-capacity*c['stop_soc'])*c['eta_discharge']*3600/(load-pv))
  dt=max(1e-6,dt)
  # Actual bank leaks even during blackout; refill only if the common bus serves it.
  leak=min(C,c['cap_leak_w']*dt/3600);capneed=max(0,capmax-C+leak)
  cap_charge=min(c['cap_charge_bus_w'],capneed*3600/dt/c['cap_charge_efficiency']) if E>.02 or pv>load else 0.
  switch_w=(c['switch_loss_wh']*3600/c['boot_s']) if phase=='boot' else 0.
  comp['switch_event_bus_w']=switch_w;load+=cap_charge+switch_w
  if load>pv and E>1e-10:dt=max(1e-6,min(dt,E*c['eta_discharge']*3600/(load-pv)))
  leak=min(C,c['cap_leak_w']*dt/3600)
  out=storage_with_origins(E,initial_E,pv,load,dt,capacity,c['eta_charge'],c['eta_discharge'],c['charge_current_a']*c['charge_voltage_v'],environment!='no_charge')
  requested=load*dt/3600;frac=min(1,out['load_served_wh']/requested) if requested else 1
  capin=cap_charge*dt/3600*frac*c['cap_charge_efficiency'];C=min(capmax,max(0,C-leak+capin));E=out['battery_wh'];initial_E=out['initial_remaining_wh']
  useful=out['load_served_wh']-cap_charge*dt/3600*frac
  loss=out['loss_wh']+leak+cap_charge*dt/3600*frac*(1-c['cap_charge_efficiency'])
  totals['solar_wh']+=pv*dt/3600;totals['load_wh']+=useful;totals['loss_wh']+=loss;totals['spill_wh']+=out['spill_wh'];totals['unserved_wh']+=out['unserved_wh'];totals['initial_storage_draw_wh']+=out['initial_draw_wh'];totals['solar_storage_draw_wh']+=max(0,out['discharge_storage_wh']-out['initial_draw_wh']);totals['initial_energy_consumed_wh']+=out['initial_draw_wh']*c['eta_discharge'];totals['solar_energy_consumed_wh']+=max(0,out['discharge_storage_wh']-out['initial_draw_wh'])*c['eta_discharge']+min(pv*dt/3600,requested)
  powered=frac>=1-1e-8
  totals['controller_hours']+=dt/3600 if powered else 0;totals['controller_awake_hours']+=dt/3600 if awake and powered else 0;totals['poll_hours']+=dt/3600 if is_poll and powered else 0.;totals['drive_hours']+=dt/3600*frac if speed else 0.
  for h,prefix in [(72,'after72h'),(168,'after7d')]:
   if t>=h*3600:totals[prefix+'_solar_wh']+=pv*dt/3600;totals[prefix+'_load_wh']+=useful
  for k,v in comp.items():components[k]=components.get(k,0.)+v*dt/3600*frac
  phase_hours[phase]+=dt/3600 if phase=='off' or powered else 0.
  if speed and not parking_failed:s+=speed*dt*frac
  if not synthetic and s>=end-1e-7:
   s=end
   if completion is None:completion=(t+dt)/3600;event('route_complete',at_s=t+dt)
  if drive is not None and drive['status'] in ['stall','slip']:
   stalltime+=dt
   if stalltime>=c['stall_timeout_s']:stalled=True;event('known_mechanical_failure_latched')
  if comp['holding_bus_w'] and frac<1-1e-8 and not parking_failed:parking_failed=True;s=max(0,s-2);event('holding_power_failure_rollback_indicator')
  if frac<1-1e-8 and phase!='off':
   if active_task is not None:active_task['status']='failed';active_task=None
   shutdown_ok=False;phase='off';last_off=t+dt;event('unqualified_power_loss')
  else:
   if phase=='run' and active_task is not None:
    work_elapsed+=dt
    if work_elapsed>=c['work_s']-1e-7:
     completed_count+=1;active_task['status']='completed';active_task['completed_s']=t+dt;active_task['on_time']=t+dt<=active_task['deadline_s']+1e-7;max_task_lateness=max(max_task_lateness,t+dt-active_task['deadline_s']);last_completed=t+dt;event('useful_work_complete',at_s=t+dt,task_id=active_task['id']);active_task=None
   if phase in ['boot','shutdown']:
    phase_left-=dt
    if phase_left<=1e-7:
     if phase=='boot':phase='run';event('ready_acknowledged',at_s=t+dt)
     else:phase='off';last_off=t+dt;event('shutdown_acknowledged_power_isolated',at_s=t+dt)
  waiting=(E<(capacity*c['restart_soc'] if policy=='fixed_soc' else required_storage_wh(admission))) and phase=='off' and not parking_failed and not stalled
  if waiting and not in_wait:wait_start=t;in_wait=True
  elif not waiting and in_wait:waits.append((wait_start,t));in_wait=False
  residual=initial+totals['solar_wh']-E-C-totals['load_wh']-totals['loss_wh']-totals['spill_wh'];maxres=max(maxres,abs(residual))
  t+=dt
  row=dict(t_s=t,dt_s=dt,battery_wh=E,cap_wh=C,distance_m=s,elevation_gain_m=height_at(s,route,synthetic)-z0,solar_w=pv,load_w=load,state=state,pi_phase=integrated_phase,tasks_completed=completed_count,solar_input_wh=pv*dt/3600,load_served_wh=useful,loss_wh=loss,spill_wh=out['spill_wh'],unserved_wh=out['unserved_wh'],initial_remaining_wh=initial_E,cap_leak_wh=leak,cap_charge_bus_wh=cap_charge*dt/3600*frac,controller_powered=powered)
  steps.append(row)
  if not trace or t-trace[-1]['t_s']>=600-1e-6 or state!=trace[-1]['state'] or phase!=trace[-1]['pi_phase'] or t>=mission_end-1e-7:trace.append({k:row[k] for k in ['t_s','battery_wh','cap_wh','distance_m','elevation_gain_m','solar_w','load_w','state','pi_phase','tasks_completed']})
 closed_waits=len(waits)
 if in_wait:waits.append((wait_start,t))
 wait_records=[]
 for i,(a,b) in enumerate(waits):
  boot=next((e['t_s'] for e in events if e['event']=='boot_admitted' and e['t_s']>=b-1e-6),None) if i<closed_waits else None
  done=next((e['t_s'] for e in events if e['event']=='useful_work_complete' and boot is not None and e['t_s']>=boot),None)
  wait_records.append(dict(start_h=a/3600,end_h=b/3600,duration_h=(b-a)/3600,censored=i>=closed_waits,end_reason='admission_energy_recovered' if i<closed_waits else 'horizon',next_boot_h=boot/3600 if boot is not None else None,next_useful_task_h=done/3600 if done is not None else None))
 account=service_accounting(tasks);fraction=account['tasks_on_time']/max(1,account['tasks_requested'])
 waitlengths=[(b-a)/3600 for a,b in waits]
 summary=dict(distance_m=s,elevation_gain_m=height_at(s,route,synthetic)-z0,route_complete=completion is not None if not synthetic else False,completion_h=completion,final_battery_wh=E,final_cap_wh=C,initial_wh=start_energy,initial_cap_wh=capmax,initial_remaining_wh=initial_E,control_reserve_wh=reserve,phase_hours=phase_hours,source_attribution_boundary='Initial/solar energy consumed fields are delivered to common bus before reserve-charge loss; initial_storage_draw and solar_storage_draw are stored Wh. Initialcap separate.',controller_unavailable_hours=c['duration_h']-totals['controller_hours'],wait_definition='Continuous energy below wake-admission threshold while Pi isolated; includes nights, excludes idle after sufficient energy',wait_hours=sum(waitlengths),max_wait_hours=max(waitlengths,default=0),waits_48_72h=sum(48<=w['duration_h']<=72 and w['next_useful_task_h'] is not None for w in wait_records),recovered_waits_ge48h=sum(w['duration_h']>=48 and w['next_useful_task_h'] is not None for w in wait_records),censored_wait_hours=sum(w['duration_h'] for w in wait_records if w['censored']),parking_failure=parking_failed,traction_failure=stalled,reserve_admission_failed=not qualified,shutdown_integrity=shutdown_ok,service_fraction=fraction,service_goal_met=fraction>=c['service_min_fraction'],energy_residual_wh=maxres,components_wh=components,total_mass_kg=totalmass,usable_wh=capacity,step_count=len(steps),max_task_lateness_s=max_task_lateness,**totals,**account)
 summary['selection_gate_met']=not synthetic and summary['route_complete'] and summary['service_goal_met'] and totals['unserved_wh']<1e-8 and shutdown_ok and not parking_failed and qualified
 assert maxres<1e-7,(case['id'],maxres)
 assert abs(sum(components.values())-totals['load_wh'])<1e-7
 assert sum(account[k] for k in ['tasks_completed','tasks_missed','tasks_pending','tasks_failed'])==account['tasks_requested']
 return dict(**case,parameters=c,summary=summary,trace=trace,events=events,tasks=tasks,wait_intervals_h=wait_records,steps=steps)

def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def manifest(out,inputs,command):
 p=Path(out).resolve();record=dict(executed_at=datetime.now(timezone.utc).isoformat(),source_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),command=command,python=platform.python_version(),platform=platform.platform(),versions={x:importlib.metadata.version(x) for x in ['numpy','pandas','pvlib','scipy','matplotlib','h5py']},inputs={str(x):digest(ROOT/x) for x in inputs},outputs={str(x.relative_to(ROOT)):digest(x) for x in p.iterdir() if x.is_file() and x.name!='manifest.json'})
 (p/'manifest.json').write_text(json.dumps(record,indent=2)+'\n')

def record_control(c):
 from dataclasses import asdict
 from experiments.pi_wake_control import Policy,Supervisor,Request,run_fault_suite,classify_progress,due_requests,poll_cloud
 out=ROOT/'results/pi-wake-control'
 if out.exists() and any(out.iterdir()):raise ValueError('Refusing to overwrite prior supervisor evidence')
 out.mkdir(parents=True,exist_ok=True)
 p=Policy(control_reserve_wh=control_reserve_wh(c),session_other_w=(c['controller_awake_rail_w']+c['carrier_active_rail_w'])/c['aon_efficiency']+c['esc_idle_bus_w'])
 faults=run_fault_suite(p)
 for name,incoming in [('duplicate',Request('same',0,1800)),('conflicting_payload',Request('same',0,1800,purpose='other')),('busy_conflict',Request('different',0,1800))]:
  machine=Supervisor(p);machine.request(Request('same',0,1800),0,10);decision=machine.request(incoming,1,10)
  faults.append(dict(case=name,state=machine.state,expected_state='requested',contract_met=not bool(decision),useful_task_completed=False,decision=asdict(decision),inputs=asdict(incoming),log=machine.log))
 (out/'faults.json').write_text(json.dumps(faults,indent=2)+'\n')
 demonstrations=[]
 for changes in [{'waiting':True},{'gnss_age_s':20},{'uncertainty_m':3},{'position_m':-7},{'stall':True},{'slip':True},{'propulsion_sufficient':False},{'position_m':7},{}]:
  samples=[dict(t_s=1740,position_m=0,uncertainty_m=.1,gnss_age_s=0,commanded=True),dict(t_s=1800,position_m=0,uncertainty_m=.1,gnss_age_s=0,commanded=True)|changes]
  progress=classify_progress(samples);requests=due_requests(1800,daylight=True,last_periodic_request_s=0,last_observation_s=0,last_plan_s=0,progress=progress)
  demonstrations.append(dict(samples=samples,classification=progress,requests=[asdict(x) for x in requests],assumption='0.1m endpoints are a declared highprecision sensitivity; actual standalone GNSS may remain uncertain at3m'))
 cloud=[Request('cloud',100,2000,source='cloud')]
 polls=[]
 for now,connected,last in [(100,True,0),(1800,False,0),(1800,True,0),(2100,True,1800)]:
  row=poll_cloud(now,cloud,last_poll_s=last,connected=connected,poll_period_s=1800,latency_s=30,radio_awake_s=10,reconnect_s=20);row['requests']=[asdict(x) for x in row['requests']];polls.append(dict(now_s=now,connected=connected,**row))
 (out/'triggers-and-polls.json').write_text(json.dumps(dict(policy=asdict(p),progress=demonstrations,polls=polls),indent=2)+'\n')
 import matplotlib;matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 fig,ax=plt.subplots(figsize=(11,5),layout='constrained');names=[x['case'] for x in faults];ax.barh(names,[1]*len(names),color=['#126b70' if x['contract_met'] else '#b34b3d' for x in faults]);ax.set_xlabel('Host contract satisfied (1); fault containment is not useful task success');ax.set_xlim(0,1.2);fig.suptitle('Bounded Pi lifecycle: synthetic normal/fault decision logs; no hardware acceptance');fig.savefig(out/'control-faults.svg');plt.close(fig)
 manifest(out,['experiments/pi_wake_control.py','experiments/pi_battery_mission.py','configs/pi-wake-battery/protocol.json','tests/test_pi_wake_control.py'],'python -m experiments.pi_battery_mission --output results/pi-wake-battery')
 return faults

def reproduce_reference(out):
 from experiments.afton_solar_mission import simulate as old_simulate
 c=json.loads((ROOT/'configs/afton72/mission.json').read_text());route=load_route(ROOT);sun=solar_table(c,route);expected=json.loads((ROOT/'results/afton72-v2/summary.json').read_text());records={}
 for ident in ['always_unshaded','duty_unshaded']:
  case=next(x for x in c['cases'] if x['id']==ident);r=old_simulate(c,case,route,sun);steps=r.pop('steps');r['summary']['phase_hours']={ph:sum(x['dt_s'] for x in steps if x['compute_phase']==ph)/3600 for ph in ['boot','run','shutdown','off']}
  differences={k:r['summary'][k]-expected[ident][k] for k in ['distance_m','solar_wh','load_wh','final_battery_wh','shutdown_count','restart_count']}
  phase_differences={ph:r['summary']['phase_hours'][ph]-expected[ident]['phase_hours'][ph] for ph in ['boot','run','shutdown','off']}
  assert max(abs(v) for v in (differences|phase_differences).values())<1e-9,(ident,differences,phase_differences)
  with gzip.open(out/(ident+'-reference-steps.csv.gz'),'wt',newline='') as f:w=csv.DictWriter(f,fieldnames=steps[0]);w.writeheader();w.writerows(steps)
  records[ident]=dict(summary=r['summary'],differences=differences,phase_differences=phase_differences,events=r['events'],historical_manifest='results/afton72-v2/manifest.json')
 (out/'reference-reproduction.json').write_text(json.dumps(records,indent=2)+'\n')

def run(output):
 out=Path(output).resolve()
 if out.exists() and any(out.iterdir()):raise ValueError('Refusing to overwrite prior evidence')
 out.mkdir(parents=True,exist_ok=True)
 c=json.loads((ROOT/'configs/pi-wake-battery/protocol.json').read_text());packs=json.loads((ROOT/'configs/pi-wake-battery/packs.json').read_text())['candidates'];route=load_route(ROOT);drive=json.loads((ROOT/'configs/afton72/mission.json').read_text())['drive'];sun=solar_table(c,route)
 reproduce_reference(out);record_control(c)
 screen=screen_batteries(c,packs,route)
 b=ROOT/'results/battery-mass-screen';b.mkdir(parents=True,exist_ok=True)
 if (b/'screen.json').exists():raise ValueError('Refusing to overwrite prior battery screen')
 (b/'screen.json').write_text(json.dumps(screen,indent=2)+'\n')
 cases=[]
 for p in packs:
  for policy in ['fixed_soc','bounded','forecast']:
   for course in ['afton','synthetic']:
    for im in ['equal_wh','equal_soc']:
     cases.append(dict(id=f'{p["id"]}_{policy}_{course}_{im}',pack_id=p['id'],policy=policy,course=course,initial_mode=im,environment='clear'))
 assert len(cases)==c['main_case_limit']
 results=[]
 def execute(case):
  p=next(x for x in packs if x['id']==case['pack_id']);result=simulate(c,case,p,route,sun,drive);steps=result.pop('steps')
  with gzip.open(out/(case['id']+'-steps.csv.gz'),'wt',newline='') as f:w=csv.DictWriter(f,fieldnames=steps[0]);w.writeheader();w.writerows(steps)
  (out/(case['id']+'-events.json')).write_text(json.dumps(dict(events=result['events'],tasks=result.pop('tasks'),wait_intervals_h=result.pop('wait_intervals_h')),separators=(',',':'))+'\n')
  result['trace']=result['trace'][::max(1,len(result['trace'])//900)]+[result['trace'][-1]]
  results.append(result);print(case['id'],round(result['summary']['distance_m'],2),round(result['summary']['service_fraction'],3),flush=True)
 for case in cases:execute(case)
 passing=[r for r in results if r['course']=='afton' and r['initial_mode']=='equal_wh' and r['summary']['selection_gate_met'] and next(x for x in packs if x['id']==r['pack_id'])['pack_mass_g'] is not None]
 finalist=min(passing,key=lambda x:x['summary']['usable_wh'])['pack_id'] if passing else packs[0]['id']
 for env,over in [('shade80',{}),('shade40',{}),('lowharvest_recovery',{}),('no_charge',{}),('active_hold',{}),('no_brake',{}),('offline',{}),('aged_reserve',{'capacitance_f':12.6}),('capacity60',{'usable_fraction':.6}),('capacity100',{'usable_fraction':1.}),('larger_glider',{'base_mass_kg':1.8}),('high_sleep',{'controller_sleep_rail_w':.06,'carrier_sleep_rail_w':.05}),('fine_step',{'park_dt_s':30,'drive_dt_s':1})]:
  execute(dict(id=f'{finalist}_bounded_afton_{env}',pack_id=finalist,policy='bounded',course='afton',initial_mode='equal_wh',environment=env,overrides=over))
 for p in packs:
  if p['id']!=finalist:execute(dict(id=f'{p["id"]}_bounded_afton_lowharvest_recovery',pack_id=p['id'],policy='bounded',course='afton',initial_mode='equal_wh',environment='lowharvest_recovery'))
 # Preserve independent torque/traction negative controls without altering primary drive inputs.
 for name,change in [('low_torque',{'wheel_stall_torque_nm':.02}),('low_traction',{'friction':.18})]:
  case=dict(id=f'{finalist}_bounded_afton_{name}',pack_id=finalist,policy='bounded',course='afton',initial_mode='equal_wh',environment=name)
  saved=drive;drive=drive|change;execute(case);drive=saved
 summaries={r['id']:r['summary'] for r in results};(out/'summary.json').write_text(json.dumps(summaries,indent=2)+'\n')
 fields=['id','pack_id','policy','course','initial_mode','environment','distance_m','elevation_gain_m','initial_wh','final_battery_wh','usable_wh','total_mass_kg','tasks_requested','tasks_completed','tasks_on_time','tasks_deferred','tasks_failed','tasks_missed','service_fraction','solar_wh','load_wh','loss_wh','spill_wh','unserved_wh','completion_h','controller_hours','controller_awake_hours','wait_hours','max_wait_hours','initial_energy_consumed_wh','solar_energy_consumed_wh','after72h_solar_wh','after72h_load_wh','after7d_solar_wh','after7d_load_wh','selection_gate_met']
 with (out/'comparison.csv').open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
  for r in results:w.writerow({k:(r|r['summary']).get(k) for k in fields})
 faults=[];fp=ROOT/'results/pi-wake-control/faults.json'
 if fp.exists():faults=[x|{'id':x.get('case',x.get('id')),'outcome':x.get('state')} for x in json.loads(fp.read_text())]
 data=dict(scope=__doc__,assumptions=['Uncalibrated electrical and drive parameters; no hardware acceptance.','Clear-sky atmosphere and unshaded body-fixed panel are separate optimistic assumptions.','Charging enabled uses assumed1.26W cap/90%efficiency/taper,not manufacturer authorization. Gensguide requires supervised out-of-model charging.','Normal shutdown uses main battery;20F backup qualification inherited; reserve leakage/refill remains paid.','Sharedonepack; source-origin accounts track initialbatteryenergyand solarwithoutcreatinganotherpack.','Syntheticcourse repeats surveyedgrade/orientation samples uphill with persistentenergy/chainage; no extendedsurvey,downhillreturnorreset.'],service_requirements={'task':'30s usefulwork every30min ofdaylight','deadline_s':1800,'minimum_fraction':.9,'horizon_h':504,'route_m':route[-1]['s_m'],'control_reserve_h':48},batteries=[p|{'nominal_wh':p['nominal_energy_wh'],'usable_wh':p['nominal_energy_wh']*c['usable_fraction'],'mass_g':p['pack_mass_g'],'total_mass_kg':next(x['total_mass_kg'] for x in screen if x['pack_id']==p['id'])} for p in packs],cases=results,policy_faults=faults,battery_screen=screen)
 (out/'viewer-data.json').write_text(json.dumps(data,separators=(',',':'),allow_nan=False)+'\n')
 import matplotlib;matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 fig,ax=plt.subplots(2,1,figsize=(11,7),layout='constrained')
 for policy,color in [('fixed_soc','#b34b3d'),('bounded','#126b70'),('forecast','#8761a8')]:
  rows=[r for r in results if r['policy']==policy and r['course']=='synthetic' and r['initial_mode']=='equal_wh' and r['environment']=='clear'];rows.sort(key=lambda x:x['summary']['usable_wh']);ax[0].plot([r['summary']['usable_wh'] for r in rows],[r['summary']['distance_m'] for r in rows],'o-',label=policy,color=color);ax[1].plot([r['summary']['usable_wh'] for r in rows],[r['summary']['service_fraction']*100 for r in rows],'o-',color=color)
 ax[0].set_ylabel('Synthetic uphill chainage (m)');ax[0].legend();ax[1].set_ylabel('On-time useful tasks (%)');ax[1].axhline(90,color='black',ls='--',lw=1);ax[1].set_xlabel('Assumed usable battery energy (Wh); equal initial3.552Wh')
 for a in ax:a.grid(alpha=.2)
 fig.suptitle('21d fixed-P126 policy/battery screen; model only, assumed charging/parking');fig.savefig(out/'mission-comparison.svg');plt.close(fig)
 fig,ax=plt.subplots(1,2,figsize=(11,4),layout='constrained');ax[0].bar([p['part_number'] for p in screen],[p['usable_wh'] for p in screen],color='#126b70');ax[1].bar([p['part_number'] for p in screen],[p['motor_penalty_wh'] for p in screen],color='#b34b3d');ax[0].set_ylabel('Assumed usable capacity (Wh)');ax[1].set_ylabel('Added route motor energy (Wh)')
 for a in ax:a.tick_params(axis='x',labelrotation=55);a.grid(axis='y',alpha=.2)
 fig.suptitle('Complete pack replacement; shared BMS counted once; uncalibrated route model');fig.savefig(b/'battery-screen.svg');plt.close(fig)
 inputs=['configs/pi-wake-battery/protocol.json','configs/pi-wake-battery/packs.json','configs/afton72/mission.json','configs/afton72/power-budget.json','results/afton/terrain/terrain_pipeline.json','results/afton/mission.json','experiments/pi_battery_mission.py','experiments/pi_wake_control.py','experiments/afton_solar_mission.py','experiments/afton_energy_drive.py','experiments/solar_power.py','results/afton72-v2/summary.json','results/afton72-v2/manifest.json','tests/test_pi_battery_mission.py','tests/test_pi_wake_control.py','research/sources/pi-wake-battery/input-audit.md','research/sources/pi-wake-battery/sources.json','configs/afton72/requirements-lock.txt']
 manifest(b,inputs,'python -m experiments.pi_battery_mission --output '+str(out));manifest(out,inputs,'python -m experiments.pi_battery_mission --output '+str(out))
if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);run(parser.parse_args().output)
