"""Preregistered full-contact six-CAD-case rigid-body study and recorded replay.

run() requires committed inputs and an explicit execution authorization. Individual
synthetic functions support limiting-case tests without running the registered study.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime,timezone
import hashlib
import gzip
import json
import math
from pathlib import Path
import platform
import subprocess
import sys

import mujoco
import numpy as np

from experiments import solar_dynamics as inherited
from experiments.solar_adjudication import qmatrix

ROOT=Path(__file__).resolve().parents[1]
PROTOCOL=ROOT/'configs/solar/routed-dynamics-protocol.json'
DEFAULT_OUTPUT=ROOT/'results/solar-routed-dynamics'
REPOSITORY='https://github.com/pwdel/autonomous-crawler-lab'
WHEEL_SIGNS=((1,1),(1,-1),(-1,1),(-1,-1))


def sha256(path):
    digest=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b''):digest.update(chunk)
    return digest.hexdigest()


def project_file(root,path):
    relative=Path(path)
    if relative.is_absolute() or '..' in relative.parts:raise ValueError('Unsafe project input path: '+str(path))
    target=(Path(root)/relative).resolve()
    if not target.is_relative_to(Path(root).resolve()) or not target.is_file():raise ValueError('Missing or escaping input: '+str(path))
    return target


def committed_inputs(root,paths,source_commit=None):
    """Hash bytes once; compare raw Git blob identities without loading large STEP files."""
    root=Path(root).resolve()
    source=source_commit or subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
    entries={}
    for item in subprocess.check_output(['git','ls-tree','-rz',source],cwd=root).split(b'\0'):
        if not item:continue
        info,path=item.split(b'\t',1);mode,kind,oid=info.split()
        entries[path.decode()]=(mode,kind,oid.decode())
    hashes={}
    for path in sorted(set(paths)):
        target=project_file(root,path)
        if path not in entries or entries[path][1]!=b'blob' or entries[path][0]==b'120000':
            raise RuntimeError('Uncommitted execution input '+path)
        count=target.stat().st_size;blob=hashlib.sha1(b'blob '+str(count).encode()+b'\0');digest=hashlib.sha256()
        with target.open('rb') as stream:
            for chunk in iter(lambda:stream.read(1024*1024),b''):blob.update(chunk);digest.update(chunk)
        if target.stat().st_size!=count or blob.hexdigest()!=entries[path][2]:raise RuntimeError('Uncommitted execution input '+path)
        hashes[path]=digest.hexdigest()
    return source,hashes


def verify_cad_manifest(path):
    path=Path(path).resolve();manifest=json.loads(path.read_text());hashes={str(path):sha256(path)};seen=set()
    for artifact in manifest['outputs']:
        relative=artifact['path']
        if relative in seen:raise ValueError('Duplicate CAD output '+relative)
        seen.add(relative);target=project_file(path.parent,relative)
        if sha256(target)!=artifact['sha256'] or target.stat().st_size!=artifact['bytes']:
            raise ValueError('CAD output hash/byte mismatch: '+relative)
        hashes[str(target)]=artifact['sha256']
    if not seen:raise ValueError('CAD manifest has no outputs')
    return hashes


def generate_cases(protocol):
    cases=[]
    def add(group,variant,profile,slope=0,mu=.6,obstacle=0,side=0):
        ident=variant['id'] if variant else 'none'
        case={'group':group,'cad_case_id':ident,'panel':variant['panel'] if variant else 'none',
              'mast_state':variant['mast_state'] if variant else 'unladen','profile':profile,
              'base_mass_kg':protocol['base_mass_kg'],'slope_deg':slope,'side_slope_deg':side,
              'friction':mu,'obstacle_m':obstacle,'drive':group!='cross_slope','collision_mode':'full'}
        case['name']=f'{group}_{ident}_{profile}_g{slope:g}_mu{mu:g}_h{obstacle:g}_side{side:g}'
        case['trace_path']='traces/'+case['name']+'.json.gz'
        cases.append(case)
    for slope in protocol['grades_deg']:
        for mu in protocol['friction']:add('grade',None,'unladen',slope,mu)
    for variant in protocol['variants']:
        for profile in protocol['profiles']:
            for slope in protocol['grades_deg']:
                for mu in protocol['friction']:add('grade',variant,profile,slope,mu)
            for height in protocol['obstacles_m']:
                for mu in protocol['obstacle_friction']:add('obstacle',variant,profile,mu=mu,obstacle=height)
            for slope in protocol['combined_grades_deg']:
                for height in protocol['combined_obstacles_m']:
                    for mu in protocol['obstacle_friction']:add('combined',variant,profile,slope,mu,height)
            for side in protocol['cross_slopes_deg']:add('cross_slope',variant,profile,mu=protocol['cross_friction'],side=side)
    if len(cases)!=protocol['expected_case_count'] or len({c['name'] for c in cases})!=len(cases):raise ValueError('Frozen case count/identity mismatch')
    return cases


def validate_payload(payload,protocol,case_id):
    if payload['case_id']!=case_id:raise ValueError('Wrong CAD case handoff')
    if payload['coordinates']['chassis_origin_in_cad_mm']!=protocol['chassis_origin_in_cad_mm']:raise ValueError('CAD chassis origin mismatch')
    coordinates=payload['coordinates']
    if coordinates.get('shell_bottom_cad_mm')!=protocol['shell_bottom_cad_mm'] or coordinates.get('shell_bottom_world_mm')!=protocol['box_bottom_world_mm'] or coordinates.get('chassis_origin_world_mm')!=protocol['chassis_origin_world_mm']:
        raise ValueError('CAD shell/chassis mounting frame mismatch')
    expected_bottom=coordinates['chassis_origin_world_mm']+coordinates['shell_bottom_cad_mm']-protocol['chassis_origin_in_cad_mm'][2]
    if abs(expected_bottom-protocol['box_bottom_world_mm'])>1e-8:raise ValueError('CAD shell bottom is not world83mm')
    if not payload.get('provenance'):raise ValueError('Missing CAD provenance')
    masses=[]
    for profile in ['nominal','conservative']:
        mass=payload[profile+'_payload_kg'];masses.append(mass)
        if isinstance(mass,bool) or not np.isfinite(mass) or mass<=0:raise ValueError('Invalid payload mass')
        com=np.asarray(payload['conservative_payload_com_chassis_m' if profile=='conservative' else 'payload_com_chassis_m'],dtype=float)
        tensor=np.asarray(payload[profile+'_inertia_kg_m2'],dtype=float)
        if com.shape!=(3,) or not np.isfinite(com).all() or tensor.shape!=(3,3) or not np.isfinite(tensor).all():raise ValueError('Invalid CG/inertia shape or values')
        if not np.allclose(tensor,tensor.T,rtol=0,atol=1e-12):raise ValueError('Payload inertia must be symmetric')
        eigen=np.linalg.eigvalsh(tensor)
        if eigen.min()<=0 or eigen.max()>eigen.sum()-eigen.max()+1e-12:raise ValueError('Nonphysical payload inertia')
    if masses[1]<masses[0]:raise ValueError('Conservative mass below nominal')
    view=payload['camera_view']
    lens=np.asarray(view['lens_center_mm']);axis=np.asarray(view['optical_axis_cad']);up=np.asarray(view['up_axis_cad'])
    if any(v.shape!=(3,) or not np.isfinite(v).all() for v in [lens,axis,up]) or not np.isclose(np.linalg.norm(axis),1) or not np.isclose(np.linalg.norm(up),1) or not np.isclose(axis@up,0):raise ValueError('Invalid CAD camera pose')
    boxes=payload['collision_boxes']
    if len(boxes)<2 or len({b['id'] for b in boxes})!=len(boxes):raise ValueError('Need separate uniquely identified payload collision boxes')
    for box in boxes:
        size=np.asarray(box['size_m']);center=np.asarray(box['center_chassis_m'])
        if size.shape!=(3,) or center.shape!=(3,) or not np.isfinite(size).all() or not np.isfinite(center).all() or min(size)<=0:raise ValueError('Invalid collision box')
    return payload


def load_handoffs(root,protocol,verified_hashes,cad_manifest):
    if cad_manifest['study_id']!=protocol['cad_study_id']:raise ValueError('Wrong native CAD study manifest')
    snapshot=cad_manifest['source_snapshot'];payloads={}
    for variant in protocol['variants']:
        for field in ['payload_path','mesh_path']:
            target=project_file(root,variant[field])
            if str(target) not in verified_hashes or sha256(target)!=verified_hashes[str(target)]:
                raise ValueError('CAD handoff is not an exact verified manifest output: '+variant[field])
        payload=validate_payload(json.loads(project_file(root,variant['payload_path']).read_text()),protocol,variant['id'])
        if payload['provenance'].get('study_id')!=cad_manifest['study_id'] or any(payload['provenance'].get(key)!=snapshot[key] for key in ['commit','inputs']):
            raise ValueError('CAD payload provenance differs from verified native manifest')
        floor=next((box for box in payload['collision_boxes'] if box['id']=='floor'),None)
        if floor is None:raise ValueError('Native CAD handoff lacks separate floor collision box')
        bottom=payload['coordinates']['chassis_origin_world_mm']+1000*(floor['center_chassis_m'][2]-floor['size_m'][2]/2)
        if abs(bottom-protocol['box_bottom_world_mm'])>1e-7:raise ValueError('Native floor collision lower face does not match world83mm')
        payloads[variant['id']]=payload
    return payloads


def numerical_failure(previous_time,current_time,step_s,warnings):
    fatal={'mjWARN_BADQPOS','mjWARN_BADQVEL','mjWARN_BADQACC','mjWARN_BADCTRL','mjWARN_INERTIA','mjWARN_CONTACTFULL','mjWARN_CNSTRFULL'}
    active=[name for name,count in warnings.items() if count and name in fatal]
    if active:return 'MuJoCo numerical warning: '+','.join(active)
    if not math.isfinite(current_time) or current_time<=previous_time or abs(current_time-previous_time-step_s)>1e-9:
        return 'MuJoCo time reset/nonmonotonic or unexpected integrator advance'
    return None


def unladen_payload():
    return {'nominal_payload_kg':0,'conservative_payload_kg':0,'payload_com_chassis_m':[0,0,0],
            'conservative_payload_com_chassis_m':[0,0,0],'nominal_inertia_kg_m2':np.zeros((3,3)).tolist(),
            'conservative_inertia_kg_m2':np.zeros((3,3)).tolist(),'collision_boxes':[]}


def model_xml(case,payload):
    if case.get('collision_mode')!='full':raise ValueError('Only full collision geometry is allowed; no mass-only revision runs')
    return inherited.model_xml(case,unladen_payload() if case['profile']=='unladen' else payload)


def parallel_axis(mass,delta):return mass*(np.eye(3)*float(delta@delta)-np.outer(delta,delta))


def expected_assembly_tensor(case,payload):
    mass,com,tensor=inherited.payload_values(case,unladen_payload() if case['profile']=='unladen' else payload)
    residual=case['base_mass_kg']-.24
    half=np.array([.085,.043,.018]);base_inertia=residual/3*np.array([half[1]**2+half[2]**2,half[0]**2+half[2]**2,half[0]**2+half[1]**2])
    entries=[(residual,np.zeros(3),np.diag(base_inertia))]
    tire_inertia=np.diag([.05*(3*.03**2+.02**2)/12,.05*.03**2/2,.05*(3*.03**2+.02**2)/12])
    for x,y in WHEEL_SIGNS:
        position=np.array([x*.0775,y*.055,-.025])
        entries.extend([(.01,position,np.eye(3)*.00001),(.05,position,tire_inertia)])
    if mass:entries.append((mass,com,tensor))
    total=sum(m for m,_,_ in entries);cg=sum(m*p for m,p,_ in entries)/total
    return sum(t+parallel_axis(m,p-cg) for m,p,t in entries)


def static_check(model,data,case,payload):
    p=unladen_payload() if case['profile']=='unladen' else payload
    check=inherited.static_check(model,data,case,p)
    total=float(model.body_mass.sum());cg=(data.xipos*model.body_mass[:,None]).sum(axis=0)/total
    compiled=np.zeros((3,3))
    for body in range(1,model.nbody):
        rotation=data.xmat[body].reshape(3,3)@qmatrix(model.body_iquat[body])
        compiled+=rotation@np.diag(model.body_inertia[body])@rotation.T+parallel_axis(model.body_mass[body],data.xipos[body]-cg)
    chassis=model.body('chassis').id;rotation=data.xmat[chassis].reshape(3,3)
    expected=rotation@expected_assembly_tensor(case,p)@rotation.T
    payload_error=0.
    if case['profile']!='unladen':
        body=model.body('solar_payload').id;rot=qmatrix(model.body_iquat[body])
        actual=rot@np.diag(model.body_inertia[body])@rot.T
        wanted=np.asarray(p[case['profile']+'_inertia_kg_m2'])
        payload_error=float(np.max(np.abs(actual-wanted)))
    return check|{'payload_tensor_error_kg_m2':payload_error,'assembly_tensor_error_kg_m2':float(np.max(np.abs(compiled-expected))),
                  'compiled_assembly_tensor_world_kg_m2':compiled.tolist(),'expected_assembly_tensor_world_kg_m2':expected.tolist()}


def preflight_payload(payload,protocol):
    validate_payload(payload,protocol,payload['case_id'])
    case={'profile':'nominal','base_mass_kg':protocol['base_mass_kg'],'slope_deg':0,'side_slope_deg':0,'friction':.6,'obstacle_m':0,'collision_mode':'full'}
    model=mujoco.MjModel.from_xml_string(model_xml(case,payload));data=mujoco.MjData(model);mujoco.mj_forward(model,data)
    if abs(float(data.xpos[model.body('chassis').id,2])*1000-protocol['chassis_origin_world_mm'])>1e-7:raise ValueError('Compiled flat chassis mounting height differs from CAD frame')
    strokes=np.linspace(*protocol['suspension_stroke_m'],protocol['preflight_samples'])
    if not np.any(np.isclose(strokes,0,atol=1e-14)):raise ValueError('Preflight stroke grid must include initial zero')
    half_spacing=float(np.max(np.diff(strokes))/2)
    pairs=[]
    for part,box in enumerate(payload['collision_boxes']):
        for wheel in range(4):
            pairs.append({'part_id':box['id'],'payload_geom':'solar_'+str(part),'wheel_geom':'wheel_collision'+str(wheel),'stroke_gaps':[]})
    for stroke in strokes:
        for wheel in range(4):data.qpos[model.jnt_qposadr[model.joint('spring'+str(wheel)).id]]=stroke
        mujoco.mj_forward(model,data)
        for pair in pairs:
            gap=float(mujoco.mj_geomDistance(model,data,model.geom(pair['payload_geom']).id,model.geom(pair['wheel_geom']).id,10.,None))
            pair['stroke_gaps'].append({'spring_m':float(stroke),'signed_gap_m':gap})
    for pair in pairs:
        pair['initial_gap_m']=min(pair['stroke_gaps'],key=lambda row:abs(row['spring_m']))['signed_gap_m']
        pair['minimum_sample_gap_m']=min(row['signed_gap_m'] for row in pair['stroke_gaps'])
        pair['continuous_gap_lower_bound_m']=pair['minimum_sample_gap_m']-half_spacing
    minimum=min(pair['continuous_gap_lower_bound_m'] for pair in pairs);valid=minimum>0
    return {'case_id':payload['case_id'],'wheel_clearance_valid':valid,'validity':'clear-in-represented-wheel-sweep' if valid else 'interference-invalid',
            'minimum_initial_gap_m':min(pair['initial_gap_m'] for pair in pairs),'minimum_sample_gap_m':min(pair['minimum_sample_gap_m'] for pair in pairs),
            'continuous_stroke_gap_lower_bound_m':minimum,'continuous_bound_basis':'Signed distance is1-Lipschitz under pure wheel translation; subtract half grid spacing from sampled minimum.',
            'half_sample_spacing_m':half_spacing,'pairs':pairs}


def wheel_bounds_beyond_block(wheel_positions,uphill,downstream=.385,support=math.hypot(.03,.01)):
    bounds=[float(np.asarray(position)@uphill)-support for position in wheel_positions]
    return min(bounds)>=downstream,bounds


def motion_criteria(case,result,acceptance=None):
    a=acceptance or {'static_ground_xy_drift_m':.05,'world_tilt_static_deg':60,'driven_travel_m':.5,'coast_rollback_m':.025}
    if not result['finite'] or not result.get('numerically_valid',True) or result['overturned']:return False
    if not case['drive']:return result['ground_xy_drift_m']<a['static_ground_xy_drift_m'] and result['peak_world_tilt_deg']<a['world_tilt_static_deg']
    return result['distance_m']>a['driven_travel_m'] and result['coast_rollback_m']<a['coast_rollback_m'] and (not case['obstacle_m'] or result['all_wheel_bounds_beyond_block'])


def classify_result(case,result,payload,preflight,acceptance):
    """CAD clearance and wheel validity qualify motion; none proves installation."""
    unladen=case['profile']=='unladen'
    hard=payload.get('hard_envelope_pass') if not unladen else None
    keepouts=payload.get('represented_keepouts_pass') if not unladen else None
    wheel=preflight.get('wheel_clearance_valid') is True
    failures=[]
    if not wheel:failures.append('wheel/payload interference or unknown stroke clearance')
    if not unladen:
        for label,value in [('CAD hard-envelope',hard),('CAD keepout',keepouts)]:
            if value is not True:
                failures.append(label+(' failed' if value is False else ' unknown/missing' if value is None else ' has an invalid boolean declaration'))
    geometry_valid=not failures
    motion=motion_criteria(case,result,acceptance)
    return result|{'cad_hard_envelope_pass':hard,'cad_keepouts_pass':keepouts,
        'wheel_clearance_valid':wheel,'modeled_geometry_gate_met':geometry_valid,
        'geometry_validity':'; '.join(failures) if failures else 'unladen-control; payload CAD checks not applicable' if unladen else 'represented CAD hard/keepout and wheel-stroke checks passed',
        'physical_installation_status':'unvalidated_real_vehicle',
        'motion_criteria_met':motion,
        'motion_criteria_scope':'conditional diagnostic only; CAD/wheel geometry gate failed or is unknown' if failures else 'motion criteria within the represented uncalibrated model',
        'modeled_gate_met':bool(motion and geometry_valid and not result.get('execution_error')),
        'interpretation_boundary':('; '.join(failures)+'. Conditional motion cannot establish an isolated mass effect or physical installation.') if failures else 'Uncalibrated full-contact mass/CG/inertia and geometry are coupled; no hardware capability, physical installation or load rating.'}


def simulate(case,payload,protocol,preflight=None,duration_s=None):
    """Step MuJoCo once; store direct body/wheel poses, never browser integration."""
    if case['profile']!='unladen':validate_payload(payload,protocol,case['cad_case_id'])
    preflight=preflight or (preflight_payload(payload,protocol) if case['profile']!='unladen' else {'wheel_clearance_valid':True,'validity':'unladen-control'})
    model=mujoco.MjModel.from_xml_string(model_xml(case,payload));data=mujoco.MjData(model);mujoco.mj_forward(model,data)
    check=static_check(model,data,case,payload)
    for metric,limit in [('mass_error_kg',1e-9),('cg_error_m',1e-9),('payload_tensor_error_kg_m2',1e-10),('assembly_tensor_error_kg_m2',1e-10)]:
        if check[metric]>limit:raise ValueError('Compiled static invariant failed: '+metric)
    chassis=model.body('chassis').id;wheel_bodies=[model.body('wheel'+str(i)).id for i in range(4)]
    axles=[model.jnt_dofadr[model.joint('axle'+str(i)).id] for i in range(4)]
    ground=data.geom_xmat[model.geom('ground').id].reshape(3,3).copy();uphill=ground[:,0];normal=ground[:,2]
    start=data.xpos[chassis].copy();drive_end=start.copy();rows=[];max_tilt=0.;max_relative=0.;energy=0.;saturated=0;powered_steps=0;finite=True;execution_error=None
    duration=protocol['drive_s']+protocol['coast_s'] if duration_s is None else duration_s
    steps=round(duration/protocol['step_s']);stride=round(protocol['sample_s']/protocol['step_s'])
    if abs(model.opt.timestep-protocol['step_s'])>1e-14:raise ValueError('Integrator timestep differs from frozen protocol')
    def record():
        rot=data.xmat[chassis].reshape(3,3);tilt=math.degrees(math.acos(float(np.clip(rot[2,2],-1,1))))
        relative=math.degrees(math.acos(float(np.clip(rot[:,2]@normal,-1,1))))
        contacts=[{'geom1':model.geom(int(data.contact[i].geom1)).name,'geom2':model.geom(int(data.contact[i].geom2)).name,'distance_m':float(data.contact[i].dist)} for i in range(data.ncon)]
        row={'t_s':float(data.time),'position_m':data.xpos[chassis].tolist(),'quaternion_wxyz':data.xquat[chassis].tolist(),
                'wheel_poses':[{'position_m':data.xpos[body].tolist(),'quaternion_wxyz':data.xquat[body].tolist()} for body in wheel_bodies],
                'wheel_angles_rad':[float(data.qpos[model.jnt_qposadr[model.joint('axle'+str(i)).id]]) for i in range(4)],
                'suspension_m':[float(data.qpos[model.jnt_qposadr[model.joint('spring'+str(i)).id]]) for i in range(4)],
                'progress_m':float((data.xpos[chassis]-start)@uphill),'ground_xy_displacement_m':((data.xpos[chassis]-start)@ground[:,:2]).tolist(),
                'tilt_deg':tilt,'relative_tilt_deg':relative,'speed_m_s':float(np.linalg.norm(data.qvel[:3])),
                'wheel_rad_s':data.qvel[axles].tolist(),'torque_nm':data.ctrl.tolist(),'contact_pairs':contacts,
                'payload_contact_count':sum(pair['geom1'].startswith('solar_') or pair['geom2'].startswith('solar_') for pair in contacts)}
        if case['profile']!='unladen':
            view=payload['camera_view'];origin=np.asarray(protocol['chassis_origin_in_cad_mm'])
            row['camera_pose']={'position_m':(data.xpos[chassis]+rot@(np.asarray(view['lens_center_mm'])-origin)/1000).tolist(),
                                'direction_world':(rot@np.asarray(view['optical_axis_cad'])).tolist(),'up_world':(rot@np.asarray(view['up_axis_cad'])).tolist()}
        return row
    rows.append(record());max_tilt=rows[0]['tilt_deg'];max_relative=rows[0]['relative_tilt_deg']
    if steps<0 or abs(steps*protocol['step_s']-duration)>1e-9 or stride<1:raise ValueError('Duration/sample interval must align with integrator step')
    warning_counts={}
    for step in range(steps):
        powered=case['drive'] and data.time<protocol['drive_s']-protocol['step_s']/2
        data.ctrl[:]=np.clip(.015*(protocol['target_rad_s']-data.qvel[axles]),-protocol['torque_nm'],protocol['torque_nm']) if powered else 0
        if powered:saturated+=int(np.count_nonzero(np.abs(data.ctrl)>=protocol['torque_nm']*.999));powered_steps+=1
        try:
            previous_time=float(data.time)
            mujoco.mj_step(model,data);mujoco.mj_forward(model,data)
            warning_counts={name:int(data.warning[int(getattr(mujoco.mjtWarning,name))].number) for name in dir(mujoco.mjtWarning) if name.startswith('mjWARN_')}
            warning_error=numerical_failure(previous_time,float(data.time),protocol['step_s'],warning_counts)
            if warning_error:execution_error=warning_error;rows.append(record());break
            finite=bool(np.isfinite(data.qpos).all() and np.isfinite(data.qvel).all())
            if not finite:execution_error='Nonfinite MuJoCo state; last available state retained';rows.append(record());break
            energy+=float(data.ctrl@data.qvel[axles])*protocol['step_s']
            rotation=data.xmat[chassis].reshape(3,3)
            max_tilt=max(max_tilt,math.degrees(math.acos(float(np.clip(rotation[2,2],-1,1)))))
            max_relative=max(max_relative,math.degrees(math.acos(float(np.clip(rotation[:,2]@normal,-1,1)))))
            if data.time<=protocol['drive_s']+protocol['step_s']/2:drive_end=data.xpos[chassis].copy()
            if (step+1)%stride==0 or step==steps-1:rows.append(record())
        except Exception as error:
            execution_error=str(error);finite=False;break
    if not execution_error and abs(float(data.time)-duration)>1e-9:execution_error='Incomplete MuJoCo integration time'
    quaternion=np.zeros(4);mujoco.mju_mat2Quat(quaternion,ground.reshape(-1))
    clear,bounds=wheel_bounds_beyond_block([data.xpos[body] for body in wheel_bodies],uphill,protocol['acceptance']['obstacle_downstream_m'],protocol['acceptance']['wheel_support_bound_m'])
    delta=data.xpos[chassis]-start;distance=float(delta@uphill)
    result={'config':case,**check,'finite':finite,'numerically_valid':not execution_error,'numerical_warnings':warning_counts,'completed_duration_s':float(data.time),'expected_duration_s':duration,'distance_m':distance,'drive_distance_m':float((drive_end-start)@uphill),
            'coast_rollback_m':float((drive_end-data.xpos[chassis])@uphill),'peak_world_tilt_deg':max_tilt,'peak_ground_relative_tilt_deg':max_relative,
            'overturned':max_relative>protocol['acceptance']['ground_relative_overturn_deg'],'ground_xy_drift_m':float(np.linalg.norm(delta@ground[:,:2])),
            'all_wheel_bounds_beyond_block':clear if case['obstacle_m'] else None,'trailing_wheel_bounds_m':bounds if case['obstacle_m'] else None,
            'obstacle_downstream_bound_m':protocol['acceptance']['obstacle_downstream_m'] if case['obstacle_m'] else None,'wheel_clearance_valid':preflight['wheel_clearance_valid'],
            'geometry_validity':preflight['validity'],'shaft_energy_j':energy,
            'powered_period_torque_saturation_fraction':saturated/(powered_steps*4) if powered_steps else None,
            'payload_contact_samples':sum(row['payload_contact_count'] for row in rows),'terrain_quaternion_wxyz':quaternion.tolist(),
            'cad_hard_envelope_pass':payload.get('hard_envelope_pass') if payload else None,
            'interpretation_boundary':'Uncalibrated full-contact model; no hardware capability, physical installation or load rating.' if preflight['wheel_clearance_valid'] else 'Wheel/payload interference-invalid; retained motion cannot be attributed to payload mass.'}
    if case['obstacle_m']:
        ident=model.geom('root').id;quat=np.zeros(4);mujoco.mju_mat2Quat(quat,data.geom_xmat[ident])
        result['obstacle_pose']={'position_m':data.geom_xpos[ident].tolist(),'quaternion_wxyz':quat.tolist(),'size_m':(2*model.geom_size[ident]).tolist()}
    if execution_error:result['execution_error']=execution_error
    return classify_result(case,result,payload,preflight,protocol['acceptance']),rows


def json_safe(value):
    if isinstance(value,dict):return {key:json_safe(item) for key,item in value.items()}
    if isinstance(value,list):return [json_safe(item) for item in value]
    if isinstance(value,float) and not math.isfinite(value):return None
    return value


def write_json(path,value,compact=False):
    path.write_text(json.dumps(json_safe(value),indent=None if compact else 2,separators=(',',':') if compact else None,allow_nan=False)+'\n')


def write_trace(path,rows):
    raw=(json.dumps(json_safe(rows),separators=(',',':'),allow_nan=False)+'\n').encode('utf-8')
    compressed=gzip.compress(raw,compresslevel=9,mtime=0)
    Path(path).write_bytes(compressed)
    return {'bytes':len(compressed),'sha256':hashlib.sha256(compressed).hexdigest(),
            'uncompressed_bytes':len(raw),'uncompressed_sha256':hashlib.sha256(raw).hexdigest()}


def run(output=DEFAULT_OUTPUT,protocol_path=PROTOCOL,authorized=False):
    if not authorized:raise RuntimeError('Registered study execution requires root commit/go-ahead and --execute')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    protocol_path=Path(protocol_path).resolve();protocol=json.loads(protocol_path.read_text());cases=generate_cases(protocol)
    if protocol['collision_mode']!='full' or protocol['chassis_origin_in_cad_mm']!=[95,65,-28]:raise ValueError('Revision geometry contract changed')
    versions={'python':platform.python_version(),'mujoco':mujoco.__version__,'numpy':np.__version__,'matplotlib':matplotlib.__version__,'os':platform.platform()}
    for tool,version in protocol['expected_tools'].items():
        if versions[tool]!=version:raise RuntimeError('Pinned execution tool mismatch: '+tool)
    cad_path=project_file(ROOT,protocol['cad_manifest_path']);cad_manifest=json.loads(cad_path.read_text())
    cad_hashes=verify_cad_manifest(cad_path)
    for tool,version in protocol['expected_cad_tools'].items():
        if cad_manifest['tools'].get(tool)!=version:raise ValueError('Native CAD tool version mismatch: '+tool)
    cad_source,cad_sources=committed_inputs(ROOT,[row['path'] for row in cad_manifest['source_snapshot']['inputs']],cad_manifest['source_snapshot']['commit'])
    if cad_sources!={row['path']:row['sha256'] for row in cad_manifest['source_snapshot']['inputs']}:raise ValueError('Native CAD source snapshot hash mismatch')
    required=set(protocol['commit_required_paths'])|set(cad_sources)|{str(protocol_path.relative_to(ROOT))}|{str(Path(path).relative_to(ROOT)) for path in cad_hashes}
    for variant in protocol['variants']:
        required.update([variant['payload_path'],variant['mesh_path']])
    source,inputs=committed_inputs(ROOT,required)
    output=Path(output).resolve()
    if output.exists():raise FileExistsError(output)
    if not output.is_relative_to(ROOT/'results'):raise ValueError('Study output must be a new lab results directory')
    payloads=load_handoffs(ROOT,protocol,cad_hashes,cad_manifest)
    preflights={ident:preflight_payload(payload,protocol) for ident,payload in payloads.items()}
    output.mkdir(parents=True);(output/'traces').mkdir();write_json(output/'run-status.json',{'state':'running','source_commit':source,'registered_case_count':len(cases)}); write_json(output/'case-inventory.json',cases)
    write_json(output/'payloads.json',payloads);write_json(output/'wheel-clearance-preflight.json',preflights)
    write_json(output/'replay-assets.json',{'chassis_origin_in_cad_mm':protocol['chassis_origin_in_cad_mm'],'variants':[variant|{'camera_view':payloads[variant['id']]['camera_view']} for variant in protocol['variants']],'geometry':'Native executed assembly tessellation; generic inherited base chassis/wheels','pose_source':'Direct recorded MuJoCo world body poses; no browser physics'})
    summaries=[];trace_manifest=[]
    for index,case in enumerate(cases):
        try:
            summary,rows=simulate(case,payloads.get(case['cad_case_id']),protocol,preflights.get(case['cad_case_id']))
        except Exception as error:
            preflight=preflights.get(case['cad_case_id'],{'wheel_clearance_valid':True,'validity':'unladen-control'})
            summary=classify_result(case,{'config':case,'finite':False,'numerically_valid':False,'execution_error':str(error)},payloads.get(case['cad_case_id']),preflight,protocol['acceptance']);rows=[]
        summaries.append(summary)
        trace_manifest.append({'case_name':case['name'],'path':case['trace_path'],**write_trace(output/case['trace_path'],rows)})
        if (index+1)%20==0:print(f'{index+1}/{len(cases)} cases retained',flush=True)
    write_json(output/'summary.json',summaries)
    figure,axes=plt.subplots(2,2,figsize=(13,10))
    for column,panel in enumerate(['P126','P105']):
        for variant in [v for v in protocol['variants'] if v['panel']==panel]:
            for profile in protocol['profiles']:
                for row,group in enumerate(['grade','obstacle']):
                    selected=[result for result in summaries if result['config']['group']==group and result['config']['cad_case_id']==variant['id'] and result['config']['profile']==profile and result['config']['friction']==.6 and 'distance_m' in result]
                    x=[result['config']['slope_deg'] if group=='grade' else result['config']['obstacle_m']*1000 for result in selected]
                    axes[row,column].plot(x,[result['distance_m'] for result in selected],'-o' if profile=='nominal' else '--x',label=variant['mast_state']+' '+profile)
        for row in range(2):
            axes[row,column].axhline(.5,color='black',ls=':',label='0.5m travel criterion')
            axes[row,column].set(xlabel='Hill grade (degrees)' if row==0 else 'Obstacle height (mm)',ylabel='Recorded six-second travel (m)',title=panel+(' grade sensitivity' if row==0 else ' obstacle sensitivity'))
            axes[row,column].legend(fontsize=7)
    invalid=sum(not result.get('modeled_geometry_gate_met',False) for result in summaries)
    figure.suptitle(f'Uncalibrated full-contact dynamics; {invalid} geometry-invalid cases retained')
    figure.tight_layout();figure.savefig(output/'revision-dynamics.svg');plt.close(figure)
    _,final_inputs=committed_inputs(ROOT,required,source)
    if final_inputs!=inputs:raise RuntimeError('Execution inputs changed during study; retain outputs as incomplete')
    write_json(output/'run-status.json',{'state':'completed','source_commit':source,'case_count':len(cases),'execution_errors':sum('execution_error' in result for result in summaries)})
    outputs=[{'path':path.relative_to(output).as_posix(),'bytes':path.stat().st_size,'sha256':sha256(path)} for path in sorted(output.rglob('*')) if path.is_file()]
    write_json(output/'run-manifest.json',{'stage_id':protocol['stage_id'],'executed_at':datetime.now(timezone.utc).isoformat(),'source_repository':REPOSITORY,'source_commit':source,
        'runtime':versions,'command':sys.argv,'protocol_path':str(protocol_path.relative_to(ROOT)),'inputs':inputs,'cad_manifest_sha256':sha256(ROOT/protocol['cad_manifest_path']),
        'outputs':outputs,'traces':trace_manifest,'trace_encoding':protocol['trace_encoding'],'cad_source_commit':cad_source,'case_count':len(cases),'groups':dict(Counter(case['group'] for case in cases)),'execution_errors':sum('execution_error' in result for result in summaries),
        'cad_study_id':protocol['cad_study_id'],'geometry_invalid_cases':invalid,'motion_criteria_passes':sum(result['motion_criteria_met'] for result in summaries),'modeled_passes':sum(result['modeled_gate_met'] for result in summaries),'limitations':protocol['limitations']})
    return summaries


def parse_args(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path,nargs='?',default=DEFAULT_OUTPUT)
    parser.add_argument('--protocol',type=Path,default=PROTOCOL)
    parser.add_argument('--execute',action='store_true')
    return parser.parse_args(argv)


if __name__=='__main__':
    args=parse_args();run(args.output,args.protocol,authorized=args.execute)
