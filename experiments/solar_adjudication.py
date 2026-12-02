"""Read-only trace adjudication: correct cross-axis gate and wheel-clearance label.
Original simulation summaries/traces remain byte-identical. No reintegration.
"""
from pathlib import Path
import hashlib,json,math,platform,subprocess,sys
from datetime import datetime,timezone
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
def axes(slope,side):
 p=-math.radians(slope);r=math.radians(side)
 return np.array([[math.cos(p),math.sin(p)*math.sin(r),math.sin(p)*math.cos(r)],[0,math.cos(r),-math.sin(r)],[-math.sin(p),math.cos(p)*math.sin(r),math.cos(p)*math.cos(r)]])
def cross_drift(start,end,slope,side):
 delta=np.asarray(end)-start;rot=axes(slope,side)
 return float(np.linalg.norm(delta@rot[:,:2]))
def qmatrix(q):
 w,x,y,z=q
 return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
def wheel_clearance(position,q,springs,slope,side):
 up=axes(slope,side)[:,0];rot=qmatrix(q);bounds=[]
 for i,(x,y) in enumerate([(1,1),(1,-1),(-1,1),(-1,-1)]):
  center=np.array(position)+rot@np.array([x*.155/2,y*.110/2,-.025+springs[i]])
  bounds.append(float(center@up)-math.hypot(.03,.01))
 return min(bounds)>.36+.025

def run(output):
 import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
 protocol=json.loads((ROOT/'configs/solar/adjudication-protocol.json').read_text());source=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
 for p in protocol['commit_required_paths']:
  if subprocess.check_output(['git','show',source+':'+p],cwd=ROOT)!=(ROOT/p).read_bytes():raise RuntimeError('Uncommitted analysisinput '+p)
 output=Path(output)
 if output.exists():raise FileExistsError(output)
 output.mkdir(parents=True);allrows=[];inputs={}
 for study in protocol['studies']:
  directory=ROOT/'results'/study;manifest=json.loads((directory/'run-manifest.json').read_text())
  for name,digest in manifest['outputs'].items():
   if hashlib.sha256((directory/name).read_bytes()).hexdigest()!=digest:raise ValueError('Original artifact modified '+study+'/'+name)
  summary=directory/'summary.json';inputs[str(summary.relative_to(ROOT))]=hashlib.sha256(summary.read_bytes()).hexdigest()
  for r in json.loads(summary.read_text()):
   c=r['config'];path=directory/'traces'/(c['name']+'.json');inputs[str(path.relative_to(ROOT))]=hashlib.sha256(path.read_bytes()).hexdigest();trace=json.loads(path.read_text());first,last=trace[0],trace[-1]
   drift=cross_drift(first['position_m'],last['position_m'],c['slope_deg'],c['side_slope_deg']);gate=r['modeled_gate_met']
   if c['group']=='cross_slope':gate=r['finite'] and not r['overturned'] and drift<.05 and r['peak_world_tilt_deg']<60
   wheel=wheel_clearance(last['position_m'],last['quaternion_wxyz'],last['suspension_m'],c['slope_deg'],c['side_slope_deg']) if c['obstacle_m'] else None
   allrows.append(dict(study=study,name=c['name'],config=c,total_mass_kg=r['compiled_mass_kg'],original_modeled_gate_met=r['modeled_gate_met'],corrected_modeled_gate_met=gate,ground_xy_drift_m=drift,original_obstacle_cleared=r['obstacle_cleared'],all_wheel_bounds_beyond_block=wheel,powered_period_torque_saturation_fraction=r['torque_saturation_fraction']*1.5,distance_m=r['distance_m'],coast_rollback_m=r['coast_rollback_m'],overturned=r['overturned'],scope='mass-only counterfactual; payload contacts disabled' if c.get('collision_mode')=='mass-only' else 'Full geometry includes mount/tire interference; motion not attributable to massalone'))
 (output/'adjudicated-summary.json').write_text(json.dumps(allrows,indent=2)+'\n')
 fig,ax=plt.subplots(figsize=(11,5))
 for study in protocol['studies']:
  for panel in ['P126','P105']:
   sel=[r for r in allrows if r['study']==study and r['config']['group']=='grade' and r['config']['base_mass_kg']==.6 and r['config']['friction']==.6 and r['config']['panel']==panel and r['config']['profile']=='nominal']
   ax.plot([r['config']['slope_deg']for r in sel],[r['distance_m']for r in sel],'-o',label=panel+(' mass-only'if study.endswith('isolated')else' fullgeometry'))
 ax.axhline(.5,color='black',ls='--',label='driven travel criterion');ax.set(xlabel='Hill grade (degrees)',ylabel='Recorded6s travel (m)',title='Geometry interference versus fullmass counterfactual');ax.legend(fontsize=8);fig.tight_layout();fig.savefig(output/'comparison.svg');plt.close(fig)
 (output/'run-manifest.json').write_text(json.dumps(dict(executed_at=datetime.now(timezone.utc).isoformat(),source_commit=source,model='Postprocessing of recorded traces; no trajectory reintegration',runtime=dict(python=platform.python_version(),numpy=np.__version__,matplotlib=matplotlib.__version__),inputs=inputs|{p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in protocol['commit_required_paths']},outputs={p.name:hashlib.sha256(p.read_bytes()).hexdigest()for p in output.iterdir() if p.is_file()},changed_gate_labels=sum(r['original_modeled_gate_met']!=r['corrected_modeled_gate_met']for r in allrows),limitations=protocol['limitations']),indent=2)+'\n')
 return allrows
if __name__=='__main__':run(ROOT/'results/solar-adjudication')
