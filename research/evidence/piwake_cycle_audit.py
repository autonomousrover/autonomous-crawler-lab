"""Read-only independent 041/042 exact-row audit and cycle-boundary extraction."""
import csv,gzip,hashlib,json,math,subprocess
from collections import defaultdict
from pathlib import Path

ROOT=Path('/Users/patrick/.codex/worktrees/afton-72h-lab/autonomous-crawler-lab')
OUT=Path('/private/tmp/piwake-cycle-analysis.json')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def gitbytes(commit,path):return subprocess.check_output(['git','show',commit+':'+path],cwd=ROOT,timeout=15)
def near(a,b,tol=1e-7):return abs(a-b)<tol
issues=[];provenance={};records={};stats={};caseobjects={}
def check(cond,description):
 if not cond:issues.append(description)

for study in ['pi-wake-battery','pi-service-priority']:
 folder=ROOT/'results'/study;mf=folder/'manifest.json';manifest=json.loads(mf.read_text());commit=manifest['source_commit'];view=json.loads((folder/'viewer-data.json').read_text());cases=view['cases'];caseobjects[study]=cases
 check(len(cases)==(92 if study=='pi-wake-battery' else 24),study+':case count')
 pin='ccd880eb0a43d650f6a8f869920efd588152c716'
 nout=ninput=nretained=0
 for path,h in manifest['inputs'].items():
  check(hashlib.sha256(gitbytes(commit,path)).hexdigest()==h,study+':input git '+path);ninput+=1
 for path,h in manifest['outputs'].items():
  check(sha(ROOT/path)==h,study+':output disk '+path)
  if study=='pi-wake-battery':
   check(hashlib.sha256(gitbytes(pin,path)).hexdigest()==h,study+':output retained snapshot '+path);nretained+=1
  nout+=1
 provenance[study]={'manifest_sha256':sha(mf),'source_commit':commit,'retained_snapshot':pin if nretained else None,'inputs_checked':ninput,'outputs_checked':nout,'retained_outputs_checked':nretained,'viewer_sha256':sha(folder/'viewer-data.json')}
 if study=='pi-wake-battery':
  check(all(gitbytes('55e472dfdfd66aecbe1772e72ec89cef14cfac4c',p)==gitbytes(commit,p) for p in manifest['inputs']),study+':loaded55 versus manifest source')
 maxlocal=maxcum=0.;nrows=0
 for case in cases:
  ident=case['id'];c=case['parameters'];s=case['summary'];prefix=study+'/'+ident
  steps=folder/(ident+'-steps.csv.gz');eventsfile=folder/(ident+'-events.json');data=json.loads(eventsfile.read_text());tasks=data['tasks'];events=data['events']
  oldE=s['initial_wh'];oldC=s['initial_cap_wh'];oldI=s['initial_wh'];oldt=0.;oldd=0.;nt=0;localmax=cummax=0.;sums=defaultdict(float);phases=defaultdict(float);bounds={};rows=0;origininitial=originsolar=0.;origininitialbus=originsolarbus=0.;controller=0.;off=0.
  with gzip.open(steps,'rt',newline='') as f:
   for raw in csv.DictReader(f):
    r={k:(v if k in ['state','pi_phase','controller_powered'] else float(v)) for k,v in raw.items()};rows+=1
    t=r['t_s'];dt=r['dt_s'];E=r['battery_wh'];C=r['cap_wh'];I=r['initial_remaining_wh'];d=r['distance_m'];pv=r['solar_input_wh'];served=r['load_served_wh'];loss=r['loss_wh'];spill=r['spill_wh'];capcharge=r['cap_charge_bus_wh'];leak=r['cap_leak_wh'];requested=r['load_w']*dt/3600;bus=served+capcharge
    check(dt>0 and near(t-oldt,dt,2e-8),prefix+':time continuity '+str(rows))
    check(-1e-8<=I<=E+1e-8 and -1e-8<=E<=s['usable_wh']+1e-8 and -1e-8<=C<=s['initial_cap_wh']+1e-8,prefix+':storage bounds '+str(rows))
    check(near(leak,min(oldC,c['cap_leak_w']*dt/3600),1e-10),prefix+':actual dt leakage '+str(rows))
    check(near(C,oldC-leak+capcharge*c['cap_charge_efficiency'],1e-10),prefix+':cap transition '+str(rows))
    residual=oldE+oldC+pv-E-C-served-loss-spill;localmax=max(localmax,abs(residual))
    direct=min(pv,requested);discharge=max(0,bus-direct)/c['eta_discharge'];initialdraw=discharge*min(1,max(0,oldI/oldE)) if oldE>0 else 0
    check(near(I,max(0,oldI-initialdraw),1e-9),prefix+':source origin transition '+str(rows))
    origininitial+=initialdraw;originsolar+=max(0,discharge-initialdraw);origininitialbus+=initialdraw*c['eta_discharge'];originsolarbus+=max(0,discharge-initialdraw)*c['eta_discharge']+direct
    for key in ['solar_input_wh','load_served_wh','loss_wh','spill_wh','unserved_wh','cap_charge_bus_wh','cap_leak_wh']:sums[key]+=r[key]
    cumulative=s['initial_wh']+s['initial_cap_wh']+sums['solar_input_wh']-E-C-sums['load_served_wh']-sums['loss_wh']-sums['spill_wh'];cummax=max(cummax,abs(cumulative))
    powered=r['controller_powered']=='True';controller+=dt/3600 if powered else 0
    phases[r['pi_phase']]+=dt/3600 if r['pi_phase']=='off' or powered else 0
    if r['state']!='driving':check(d-oldd<1e-7,prefix+':stationary positive progress '+str(rows))
    check(d-oldd<=c['speed_m_s']*dt+1e-6,prefix+':speed bound '+str(rows))
    if d<oldd-1e-7:check(case['environment'] in ['active_hold','no_brake'] and near(oldd-d,min(2,oldd),1e-7),prefix+':unexplained rollback '+str(rows))
    if case['course']=='afton':check(d<=187.50009770260294+1e-6,prefix+':Afton clamp '+str(rows))
    if case['environment']=='no_charge':check(E<=oldE+1e-9,prefix+':nocharge increase '+str(rows))
    for h,label in [(72,'at72h'),(168,'at7d')]:
     boundary=h*3600
     if oldt<boundary<t-1e-7:issues.append(prefix+':boundary inside row '+label)
     if near(t,boundary,1e-6):bounds[label]={k:r[k] for k in ['t_s','distance_m','battery_wh','initial_remaining_wh','tasks_completed','cap_wh']}
     if oldt>=boundary-1e-7:
      sums[label+'_solar_wh']+=pv;sums[label+'_load_wh']+=served
    oldE,oldC,oldI,oldt,oldd=E,C,I,t,d
  nrows+=rows;maxlocal=max(maxlocal,localmax);maxcum=max(maxcum,cummax)
  check(rows==s['step_count'] and near(oldt,c['duration_h']*3600,1e-6),prefix+':step count/horizon')
  check(localmax<1e-9 and cummax<1e-7,prefix+':ledger residual')
  for summarykey,rowkey in [('solar_wh','solar_input_wh'),('load_wh','load_served_wh'),('loss_wh','loss_wh'),('spill_wh','spill_wh'),('unserved_wh','unserved_wh'),('after72h_solar_wh','at72h_solar_wh'),('after72h_load_wh','at72h_load_wh'),('after7d_solar_wh','at7d_solar_wh'),('after7d_load_wh','at7d_load_wh')]:check(near(s[summarykey],sums[rowkey]),prefix+':summary '+summarykey)
  for k,v in [('initial_storage_draw_wh',origininitial),('solar_storage_draw_wh',originsolar),('initial_energy_consumed_wh',origininitialbus),('solar_energy_consumed_wh',originsolarbus),('controller_hours',controller)]:check(near(s[k],v),prefix+':source/availability summary '+k)
  check(near(origininitialbus+originsolarbus,sums['load_served_wh']+sums['cap_charge_bus_wh']),prefix+':bus source boundary')
  check(near(sum(s['components_wh'].values()),s['load_wh']),prefix+':components closure')
  check(all(near(v,s['phase_hours'][k]) for k,v in phases.items()),prefix+':phase hours')
  check(near(s['final_battery_wh'],oldE) and near(s['initial_remaining_wh'],oldI) and near(s['distance_m'],oldd),prefix+':final summary')
  check(len(tasks)==521==s['tasks_requested'],prefix+':common request count')
  check([x['id'] for x in tasks]==list(range(len(tasks))),prefix+':task ids')
  check(sum(x['status']=='completed' for x in tasks)==s['tasks_completed'],prefix+':task completed count')
  check(sum(x['status']=='completed' and x['on_time'] for x in tasks)==s['tasks_on_time'],prefix+':task on-time count')
  for task in tasks:
   check(near(task['deadline_s']-task['requested_s'],c['task_deadline_s']),prefix+':deadline')
   if task['status']=='completed':check(task['on_time']==(task['completed_s']<=task['deadline_s']+1e-7),prefix+':on-time classification')
  boots=defaultdict(list);starts={};lastboot=None;lastready=None;shutdownstart=None
  for event in events:
   name=event['event'];t=event['t_s']
   if name=='boot_admitted':lastboot=t
   if name=='ready_acknowledged':
    check(lastboot is not None and near(t-lastboot,c['boot_s'],2e-6),prefix+':boot duration');lastready=t
   if name=='work_started':starts[event['task_id']]=t;check(lastready is not None and t>=lastready,prefix+':work before ready')
   if name=='useful_work_complete':check(event['task_id'] in starts and near(t-starts[event['task_id']],c['work_s'],2e-6),prefix+':work duration')
   if name in ['bounded_work_complete','fixed_soc_stop','emergency_energy_shutdown']:shutdownstart=t
   if name=='shutdown_acknowledged_power_isolated':check(shutdownstart is not None and near(t-shutdownstart,c['shutdown_s'],2e-6),prefix+':shutdown duration')
  for wait in data['wait_intervals_h']:
   check(near(wait['end_h']-wait['start_h'],wait['duration_h']),prefix+':wait duration')
   if wait['censored']:check(near(wait['end_h'],c['duration_h']) and wait['next_boot_h'] is None and wait['next_useful_task_h'] is None,prefix+':censored wait')
   if wait['next_useful_task_h'] is not None:check(wait['next_useful_task_h']>=wait['next_boot_h']>=wait['end_h']-1e-6,prefix+':wait recovery chronology')
  check(s['waits_48_72h']==sum(48<=w['duration_h']<=72 and w['next_useful_task_h'] is not None for w in data['wait_intervals_h']),prefix+':recovered48–72 count')
  check(set(bounds)=={'at72h','at7d'},prefix+':missing boundary')
  record={'study':study,'source_commit':commit,'pack_id':case['pack_id'],'policy':case['policy'],'course':case['course'],'environment':case['environment'],'initial_mode':case['initial_mode'],'steps_sha256':sha(steps),'events_sha256':sha(eventsfile),'row_count':rows,'max_local_residual_wh':localmax,'max_cumulative_residual_wh':cummax,'initial_wh':s['initial_wh'],'at_start':{'distance_m':0,'battery_wh':s['initial_wh'],'initial_remaining_wh':s['initial_wh']},**bounds,'final':{'t_s':oldt,'distance_m':oldd,'battery_wh':oldE,'initial_remaining_wh':oldI,'tasks_completed':s['tasks_completed'],'cap_wh':oldC},'after7d_solar_wh':s['after7d_solar_wh'],'after7d_load_wh':s['after7d_load_wh'],'service_fraction':s['service_fraction'],'distance_m':s['distance_m'],'solar_wh':s['solar_wh'],'waits_48_72h':s['waits_48_72h'],'max_wait_hours':s['max_wait_hours'],'censored_wait_hours':s['censored_wait_hours']}
  if 'at7d' in bounds:
   later=[x for x in tasks if x['requested_s']>=168*3600];on=sum(x['status']=='completed' and x['on_time'] for x in later)
   record.update(after7d_distance_m=oldd-bounds['at7d']['distance_m'],after7d_initial_storage_draw_wh=bounds['at7d']['initial_remaining_wh']-oldI,after7d_tasks_requested=len(later),after7d_tasks_on_time=on,after7d_service_fraction=on/len(later) if later else None,after7d_tasks_completed=sum(x['status']=='completed' for x in later))
  records[prefix]=record
 stats[study]={'case_count':len(cases),'row_count':nrows,'max_local_residual_wh':maxlocal,'max_cumulative_residual_wh':maxcum}

# Common service schedules remain identical irrespective of policy, pack or weather.
schedules=[]
for study,cases in caseobjects.items():
 for case in cases:
  data=json.loads((ROOT/'results'/study/(case['id']+'-events.json')).read_text());schedules.append([(x['id'],x['requested_s'],x['deadline_s']) for x in data['tasks']])
check(all(s==schedules[0] for s in schedules),'Common request schedules differ')

# The only change in the shared 041 plant is the explicitly opt-in 042 motor guard.
before=gitbytes('029c86aefcb1982291af4681d5d9d08774f50baf','experiments/pi_battery_mission.py').decode();after=gitbytes('ccd880eb0a43d650f6a8f869920efd588152c716','experiments/pi_battery_mission.py').decode()
guard="  if c.get('defer_motor_for_pending_task',False) and pending is not None:canmove=False\n"
check(after.replace(guard,'')==before,'042 shared plant differs beyond optional pending guard')

result={'scope':'Independent read-only exact integration audit and cycle diagnostics; no production rerun. Request cohorts after7d use requested_s>=168h. Initial-origin draw is stored Wh; solar and load are bus-boundary integrals.','auditor_script_sha256':sha(Path(__file__)),'provenance':provenance,'statistics':stats,'issues':issues,'cases':records}
OUT.write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'statistics':stats,'issue_count':len(issues),'first_issues':issues[:20],'output':str(OUT)}))
