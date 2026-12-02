"""Frozen full-solar mass/CG/inertia and separated collision sensitivity study.
Uncalibrated MuJoCo mechanics; all input cases retained, recorded replay only.
"""
from pathlib import Path
import csv,hashlib,json,math,platform,subprocess,sys
from datetime import datetime,timezone
import xml.etree.ElementTree as ET
import numpy as np
import mujoco
from experiments import loaded_crawler as old
ROOT=Path(__file__).resolve().parents[1]

def generate_cases(p):
 cases=[]
 def add(group,b,panel,profile,slope=0,mu=.6,obstacle=0,side=0):
  c=dict(group=group,base_mass_kg=b,panel=panel,profile=profile,slope_deg=slope,friction=mu,obstacle_m=obstacle,side_slope_deg=side,drive=group!='cross_slope')
  c['collision_mode']=p.get('collision_mode','full')
  c['name']=f'{group}_b{b:g}_{panel}_{profile}_g{slope:g}_mu{mu:g}_h{obstacle:g}_side{side:g}';cases.append(c)
 variants=[('P126','nominal'),('P126','conservative'),('P105','nominal'),('P105','conservative')]
 for b in p['base_mass_kg']:
  for panel,profile in [('none','unladen')]+variants:
   for grade in p['grades_deg']:
    for mu in p['friction']:add('grade',b,panel,profile,grade,mu)
  for panel,profile in variants:
   for h in p['obstacles_m']:
    for mu in [.6,.9]:add('obstacle',b,panel,profile,0,mu,h)
 for panel,profile in variants:
  for grade in [10,20]:
   for h in [.02,.03]:
    for mu in [.6,.9]:add('combined',.6,panel,profile,grade,mu,h)
  for side in p['cross_slopes_deg']:add('cross_slope',.6,panel,profile,side=side)
 return cases

def payload_values(c,p):
 high=c['profile']=='conservative';zero=c['profile']=='unladen'
 return (0. if zero else p['conservative_payload_kg' if high else 'nominal_payload_kg'], np.array(p['conservative_payload_com_chassis_m' if high else 'payload_com_chassis_m']),np.array(p['conservative_inertia_kg_m2' if high else 'nominal_inertia_kg_m2']))
def model_xml(c,p):
 mass,com,inertia=payload_values(c,p)
 config=c|dict(payload_kg=0,base_mass_kg=c['base_mass_kg'],payload_size_m=[.1,.1,.1],payload_com_chassis_m=com.tolist())
 root=ET.fromstring(old.model_xml(config));chassis=root.find("worldbody/body[@name='chassis']")
 if mass:
  eig=np.linalg.eigvalsh(inertia)
  if mass<=0 or eig.min()<=0 or eig.max()>eig.sum()-eig.max()+1e-10:raise ValueError('Invalid payload inertia')
  body=ET.SubElement(chassis,'body',name='solar_payload',pos='0 0 0')
  full=[inertia[0,0],inertia[1,1],inertia[2,2],inertia[0,1],inertia[0,2],inertia[1,2]]
  ET.SubElement(body,'inertial',mass=str(mass),pos=' '.join(map(str,com)),fullinertia=' '.join(map(str,full)))
  for n,b in enumerate(p['collision_boxes']):
   size=np.array(b['size_m']);center=np.array(b['center_chassis_m'])
   if size.min()<=0 or not np.isfinite(size).all() or not np.isfinite(center).all():raise ValueError('Invalid collision box')
   ET.SubElement(body,'geom',name=f'solar_{n}',type='box',contype='0' if c.get('collision_mode')=='mass-only' else '1',conaffinity='0' if c.get('collision_mode')=='mass-only' else '1',pos=' '.join(map(str,center)),size=' '.join(map(str,size/2)),mass='0',rgba='.86 .58 .16 1')
 # Obstacle on inclined ground, not a world-horizontal block buried in slope.
 obstacle=root.find("worldbody/geom[@name='root']")
 if obstacle is not None:
  roll=math.radians(c.get('side_slope_deg',0));pitch=-math.radians(c.get('slope_deg',0))
  rot=np.array([[math.cos(pitch),math.sin(pitch)*math.sin(roll),math.sin(pitch)*math.cos(roll)],[0,math.cos(roll),-math.sin(roll)],[-math.sin(pitch),math.cos(pitch)*math.sin(roll),math.cos(pitch)*math.cos(roll)]])
  obstacle.set('pos',' '.join(map(str,rot@np.array([.36,0,c['obstacle_m']/2]))));obstacle.set('euler',f'{roll} {pitch} 0')
 return ET.tostring(root,encoding='unicode')

def static_check(m,d,c,p):
 mass,com,_=payload_values(c,p);total=c['base_mass_kg']+mass
 local=(np.array([0,0,-.24*.025])+mass*com)/total
 body=m.body('chassis').id;expected=d.xpos[body]+d.xmat[body].reshape(3,3)@local
 actual=(d.xipos*m.body_mass[:,None]).sum(axis=0)/m.body_mass.sum()
 return dict(compiled_mass_kg=float(m.body_mass.sum()),expected_mass_kg=total,cg_error_m=float(np.linalg.norm(expected-actual)),mass_error_kg=float(abs(m.body_mass.sum()-total)))

def classify(driven,finite,overturned,distance,rollback,max_tilt,ground_xy_drift):
 """Future runs use both ground-plane axes; originals corrected in stage021."""
 return finite and not overturned and ((ground_xy_drift<.05 and max_tilt<60) if not driven else distance>.5 and rollback<.025)

def simulate(c,p):
 m=mujoco.MjModel.from_xml_string(model_xml(c,p));d=mujoco.MjData(m);mujoco.mj_forward(m,d);check=static_check(m,d,c,p)
 if max(check['mass_error_kg'],check['cg_error_m'])>1e-9:raise ValueError('Mass/CG mismatch')
 body=m.body('chassis').id;axles=[m.jnt_dofadr[m.joint(f'axle{n}').id] for n in range(4)];ground=d.geom_xmat[m.geom('ground').id].reshape(3,3).copy();uphill=ground[:,0];normal=ground[:,2];start=d.xpos[body].copy();rows=[];energy=0.;max_tilt=0.;peak_relative=0.;drive_end=0.;saturated=0;payload_contacts=0
 for i in range(3000):
  powered=c['drive'] and i<2000
  d.ctrl[:]=np.clip(.015*(9-d.qvel[axles]),-.08,.08) if powered else 0
  saturated+=int(np.count_nonzero(np.abs(d.ctrl)>=.07992));mujoco.mj_step(m,d)
  # Samples include quaternion/pose/contacts evaluated at the same poststep state.
  if i%10:continue
  mujoco.mj_forward(m,d);rot=d.xmat[body].reshape(3,3);q=d.xquat[body];progress=float((d.xpos[body]-start)@uphill);tilt=math.degrees(math.acos(float(np.clip(rot[2,2],-1,1))));relative=math.degrees(math.acos(float(np.clip(rot[:,2]@normal,-1,1))))
  max_tilt=max(max_tilt,tilt);peak_relative=max(peak_relative,relative)
  if i<2000:drive_end=progress
  power=float(d.ctrl@d.qvel[axles]);energy+=power*.02
  contacts=[(m.geom(int(d.contact[j].geom1)).name,m.geom(int(d.contact[j].geom2)).name) for j in range(d.ncon)]
  hit=sum(1 for a,b in contacts if (a.startswith('solar_') or b.startswith('solar_')));payload_contacts+=hit
  rows.append(dict(t_s=float(d.time),position_m=d.xpos[body].tolist(),quaternion_wxyz=q.tolist(),wheel_angles_rad=[float(d.qpos[m.jnt_qposadr[m.joint(f'axle{n}').id]]) for n in range(4)],suspension_m=[float(d.qpos[m.jnt_qposadr[m.joint(f'spring{n}').id]]) for n in range(4)],progress_m=progress,tilt_deg=tilt,relative_tilt_deg=relative,speed_m_s=float(np.linalg.norm(d.qvel[:3])),wheel_rad_s=d.qvel[axles].tolist(),torque_nm=d.ctrl.tolist(),payload_contact_count=hit,contact_pairs=contacts))
 finite=bool(np.isfinite(d.qpos).all() and np.isfinite(d.qvel).all());distance=rows[-1]['progress_m'];overturned=peak_relative>65;rollback=drive_end-distance
 cleared=None
 if c['obstacle_m']:
  bounds=[]
  for n,(x,y) in enumerate([(1,1),(1,-1),(-1,1),(-1,-1)]):
   spring=float(d.qpos[m.jnt_qposadr[m.joint(f'spring{n}').id]])
   wheel=d.xpos[body]+rot@np.array([x*.155/2,y*.110/2,-.025+spring])
   bounds.append(float(wheel@uphill)-math.hypot(.03,.01))
  cleared=min(bounds)>.385
 drift=float(np.linalg.norm((d.xpos[body]-start)@ground[:,:2]))
 pass_modeled=classify(c['drive'],finite,overturned,distance,rollback,max_tilt,drift)
 return dict(config=c,**check,finite=finite,distance_m=distance,drive_distance_m=drive_end,coast_rollback_m=rollback,peak_world_tilt_deg=max_tilt,peak_ground_relative_tilt_deg=peak_relative,overturned=overturned,obstacle_cleared=cleared,ground_xy_drift_m=drift,payload_contact_samples=payload_contacts,torque_saturation_fraction=saturated/12000,modeled_gate_met=pass_modeled,criteria='Finite; groundrelative tilt<=65deg; driven travel>0.5m and coastrollback<0.025m; staticcrossdrift<0.05m and worldtilt<60deg. Uncalibrated model criteria.'),rows

def run(output,protocol_path=None):
 import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
 path=Path(protocol_path) if protocol_path else ROOT/'configs/solar/dynamics-protocol.json';protocol=json.loads(path.read_text());source=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip();required=protocol['commit_required_paths']
 for p in required:
  if subprocess.check_output(['git','show',f'{source}:{p}'],cwd=ROOT)!=(ROOT/p).read_bytes():raise RuntimeError('Uncommitted execution input '+p)
 output=Path(output)
 if output.exists():raise FileExistsError(output)
 output.mkdir(parents=True);(output/'traces').mkdir();payloads={k:json.loads((ROOT/v).read_text()) for k,v in protocol['payloads'].items()};summaries=[];cases=generate_cases(protocol)
 (output/'case-inventory.json').write_text(json.dumps(cases,indent=2)+'\n')
 for i,c in enumerate(cases):
  try:
   summary,rows=simulate(c,payloads['P126' if c['panel']=='none' else c['panel']]);summaries.append(summary)
   (output/'traces'/f"{c['name']}.json").write_text(json.dumps(rows,separators=(',',':'))+'\n')
  except Exception as exc:summaries.append(dict(config=c,execution_error=str(exc),modeled_gate_met=False))
  if i%30==0:print(f'{i+1}/{len(cases)} completed',flush=True)
 (output/'summary.json').write_text(json.dumps(summaries,indent=2)+'\n');(output/'payloads.json').write_text(json.dumps(payloads,indent=2)+'\n')
 fig,axes=plt.subplots(1,2,figsize=(12,5))
 for panel in ['P126','P105']:
  for profile in ['nominal','conservative']:
   selected=[r for r in summaries if r['config']['group']=='grade' and r['config']['base_mass_kg']==.6 and r['config']['friction']==.6 and r['config']['panel']==panel and r['config']['profile']==profile and 'distance_m'in r]
   axes[0].plot([r['config']['slope_deg'] for r in selected],[r['distance_m'] for r in selected],'-o',label=panel+' '+profile)
   selected=[r for r in summaries if r['config']['group']=='obstacle' and r['config']['base_mass_kg']==.6 and r['config']['friction']==.6 and r['config']['panel']==panel and r['config']['profile']==profile and 'distance_m'in r]
   axes[1].plot([r['config']['obstacle_m']*1000 for r in selected],[r['distance_m'] for r in selected],'-o',label=panel+' '+profile)
 axes[0].set(xlabel='Hill grade (degrees)',ylabel='Recorded travel after6s (m)',title='Full solar mass — hill sensitivity');axes[1].set(xlabel='Obstacle height (mm)',ylabel='Recorded travel after6s (m)',title='Full solar mass — obstacle sensitivity')
 for ax in axes:ax.axhline(.5,color='black',ls='--');ax.legend(fontsize=8)
 fig.tight_layout();fig.savefig(output/'dynamics.svg');plt.close(fig)
 manifest=dict(executed_at=datetime.now(timezone.utc).isoformat(),source_commit=source,source_repository='https://github.com/pwdel/autonomous-crawler-lab',runtime=dict(python=platform.python_version(),mujoco=mujoco.__version__,numpy=np.__version__,matplotlib=matplotlib.__version__,os=platform.platform()),command=' '.join(sys.argv),protocol_path=str(path.relative_to(ROOT)),inputs={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in required},outputs={p.relative_to(output).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in output.rglob('*') if p.is_file()},case_count=len(cases),errors=sum('execution_error'in r for r in summaries),limitations=protocol['limitations'])
 (output/'run-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n');return summaries
if __name__=='__main__':run(ROOT/(sys.argv[1] if len(sys.argv)>1 else 'results/solar-dynamics'),ROOT/sys.argv[2] if len(sys.argv)>2 else None)
