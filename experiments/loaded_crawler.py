"""Preregistered loaded sensitivity study; no calibration or hardware capability claim.

The old mechanics module remains the independent reference. This module changes
only its generated XML, retaining the original wheel/suspension/contact model.
run() is intentionally gated on committed source/protocol and never overwrites.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path
import platform
import subprocess
import sys
from datetime import datetime, timezone
import xml.etree.ElementTree as ET

import mujoco
import numpy as np

from experiments import mechanics

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL_PATH = ROOT / 'configs/packaging/physics-protocol.json'
DEFAULT = dict(base_mass_kg=.84, payload_kg=.2, payload_size_m=[.09, .06, .03],
               payload_com_chassis_m=[0., 0., .055], command_rad_s=9.,
               drive_duration_s=4., coast_duration_s=2.)


def protocol():
    return json.loads(PROTOCOL_PATH.read_text())


def validate_payload(payload):
    """Unknowns never silently become zero; reject invalid CAD handoff values."""
    try:
        for key in ('nominal_payload_kg', 'conservative_payload_kg'):
            value = payload[key]
            if isinstance(value, bool) or not math.isfinite(value) or value <= 0:
                raise ValueError(f'{key} must be finite positive kg')
        if payload['conservative_payload_kg'] < payload['nominal_payload_kg']:
            raise ValueError('conservative mass must not be below nominal mass')
        for key in ('payload_size_m', 'payload_com_chassis_m', 'payload_box_center_chassis_m'):
            values = payload[key]
            if len(values) != 3 or any(isinstance(v, bool) or not math.isfinite(v) for v in values):
                raise ValueError(f'{key} must contain three finite metres')
        if min(payload['payload_size_m']) <= 0:
            raise ValueError('payload extents must be positive')
        if not isinstance(payload['provenance'], dict) or not payload['provenance']:
            raise ValueError('payload provenance must be a nonempty object')
    except (KeyError, TypeError) as exc:
        raise ValueError('missing/unknown CAD payload input') from exc
    return payload


def load_payload(path):
    return validate_payload(json.loads(Path(path).read_text()))


def generate_cases(payload):
    """Exact stratified study, with ordered mass aliases and no outcome selection."""
    validate_payload(payload)
    p = protocol()
    masses = [('unladen', 0.), ('historical_0p2', .2),
              ('cad_nominal', payload['nominal_payload_kg']),
              ('cad_conservative', payload['conservative_payload_kg']),
              ('overload_0p65', .65), ('overload_0p8', .8)]
    unique = []
    for label, mass in masses:
        if not any(abs(mass - other) <= 1e-12 for _, other in unique):
            unique.append((label, mass))
    cases = []
    for base in p['base_mass_kg']:
        shared = dict(base_mass_kg=base, payload_size_m=list(payload['payload_size_m']),
                      payload_com_chassis_m=list(payload['payload_com_chassis_m']),
                      payload_box_center_chassis_m=list(payload['payload_box_center_chassis_m']))
        def add(group, label, mass, **updates):
            cases.append(shared | dict(name=f'{group}_b{base:g}_{label}', group=group,
                                       payload_kg=mass) | updates)
        for label, mass in unique:
            for slope in p['matrix']['grade']['grade_deg']:
                for mu in p['matrix']['grade']['friction']:
                    add('grade', f'{label}_s{slope}_mu{mu:g}', mass, slope_deg=slope, friction=mu)
        conservative = payload['conservative_payload_kg']
        for dz in p['matrix']['cross_slope']['cg_z_increment_m']:
            for side in p['matrix']['cross_slope']['side_slope_deg']:
                cg = list(payload['payload_com_chassis_m'])
                center = list(payload['payload_box_center_chassis_m'])
                for position in (cg, center):
                    position[1] *= -1 if side < 0 else 1
                    position[2] += dz
                add('cross_slope', f'cad_conservative_zplus{dz:g}_side{side}', conservative,
                    side_slope_deg=side, payload_com_chassis_m=cg,
                    payload_box_center_chassis_m=center, drive=False, friction=.6)
        for x, y in p['matrix']['offset']['xy_increment_m']:
            for slope in p['matrix']['offset']['grade_deg']:
                cg = list(payload['payload_com_chassis_m'])
                center = list(payload['payload_box_center_chassis_m'])
                for position in (cg, center):
                    position[0] += x; position[1] += y
                add('offset', f'cad_conservative_x{x:g}_y{y:g}_s{slope}', conservative,
                    payload_com_chassis_m=cg, payload_box_center_chassis_m=center, slope_deg=slope, friction=.6)
        for label in ('cad_nominal', 'cad_conservative'):
            mass = payload[label.removeprefix('cad_') + '_payload_kg']
            for height in p['matrix']['root']['height_m']:
                for mu in p['matrix']['root']['friction']:
                    add('root', f'{label}_h{height:g}_mu{mu:g}', mass, obstacle_m=height, friction=mu)
        for slope in p['matrix']['reverse']['grade_deg']:
            add('reverse', f'cad_conservative_s{slope}', conservative,
                slope_deg=slope, friction=.6, command_rad_s=-9.)
    return [config_values(case) for case in cases]


def config_values(config):
    c = mechanics.BASE | DEFAULT | config
    # Direct synthetic/legacy limiting cases may center their box at the COM.
    # CAD handoffs are validated separately and must provide both positions.
    if 'payload_box_center_chassis_m' not in c:
        c['payload_box_center_chassis_m'] = list(c['payload_com_chassis_m'])
    if c['base_mass_kg'] <= .24:
        raise ValueError('base mass must leave positive chassis mass after wheels/suspension')
    if c['payload_kg'] < 0 or not math.isfinite(c['payload_kg']):
        raise ValueError('payload mass must be nonnegative finite')
    if len(c['payload_size_m']) != 3 or min(c['payload_size_m']) <= 0:
        raise ValueError('payload extents must be three positive values')
    c['chassis_mass_kg'] = c['base_mass_kg'] - .24
    c.pop('payload_height_m', None)  # obsolete legacy field; actual CG is a3-vector
    return c


def model_xml(config):
    c = config_values(config)
    root = ET.fromstring(mechanics.model_xml(c))
    root.set('model', 'provisional_loaded_crawler')
    root.find('option').set('solver', 'Newton')
    root.find('option').set('iterations', '100')
    root.find('option').set('tolerance', '1e-8')
    world = root.find('worldbody')
    world.find('geom').set('name', 'ground')
    chassis = world.find("body[@name='chassis']")
    chassis_geoms = chassis.findall('geom')
    chassis_geoms[0].set('name', 'chassis_collision')
    chassis.remove(chassis_geoms[1])
    if c['payload_kg']:
        size = np.asarray(c['payload_size_m'], dtype=float)
        inertia = c['payload_kg'] / 12 * np.array([size[1]**2 + size[2]**2,
                                                  size[0]**2 + size[2]**2,
                                                  size[0]**2 + size[1]**2])
        payload = ET.SubElement(chassis, 'body', name='payload',
                                pos=' '.join(map(str, c['payload_com_chassis_m'])))
        ET.SubElement(payload, 'inertial', pos='0 0 0', mass=str(c['payload_kg']),
                      diaginertia=' '.join(map(str, inertia)))
        ET.SubElement(payload, 'geom', name='payload_collision', type='box',
                      size=' '.join(map(str, size / 2)),
                      pos=' '.join(map(str, np.asarray(c['payload_box_center_chassis_m']) - np.asarray(c['payload_com_chassis_m']))),
                      mass='0', rgba='.83 .58 .14 1')
    for n in range(4):
        chassis.find(f"body[@name='susp{n}']/body/geom").set('name', f'wheel_collision{n}')
    return ET.tostring(root, encoding='unicode')


def static_check(model, data, config):
    """Independent weighted CG in undeformed suspension configuration."""
    c = config_values(config)
    mass = c['base_mass_kg'] + c['payload_kg']
    local = (np.array([0., 0., -.24 * .025]) +
             c['payload_kg'] * np.asarray(c['payload_com_chassis_m'])) / mass
    body = model.body('chassis').id
    analytic = data.xpos[body] + data.xmat[body].reshape(3, 3) @ local
    compiled = np.sum(data.xipos * model.body_mass[:, None], axis=0) / sum(model.body_mass)
    return dict(analytic_mass_kg=mass, compiled_mass_kg=float(sum(model.body_mass)),
                mass_error_kg=float(abs(sum(model.body_mass) - mass)),
                analytic_cg_world_m=analytic.tolist(), compiled_cg_world_m=compiled.tolist(),
                cg_error_m=float(np.linalg.norm(compiled - analytic)),
                positive_inertia=bool(np.all(model.body_inertia[1:] > 0)))


def longest_inversion_s(up_dots, step_s):
    longest = current = 0
    for dot in up_dots:
        current = current + 1 if dot <= 0 else 0
        longest = max(longest, current)
    return longest * step_s


def simulate_case(config, duration=None):
    """Synthetic/individual-case interface. No model adjustment based on results."""
    c = config_values(config)
    duration = c['drive_duration_s'] + c['coast_duration_s'] if duration is None else duration
    model = mujoco.MjModel.from_xml_string(model_xml(c))
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    body = model.body('chassis').id
    wheel_ids = [model.geom(f'wheel_collision{n}').id for n in range(4)]
    axle_dofs = [model.jnt_dofadr[model.joint(f'axle{n}').id] for n in range(4)]
    ground_rotation = data.geom_xmat[model.geom('ground').id].reshape(3, 3).copy()
    uphill, cross = ground_rotation[:, 0], ground_rotation[:, 1]
    start = data.xpos[body].copy()
    check = static_check(model, data, c)
    if check['mass_error_kg'] > 1e-10 or check['cg_error_m'] > 1e-10 or not check['positive_inertia']:
        raise ValueError('independent mass/CG/inertia check failed')
    rows = []; inversion = []; saturated = 0; energy = 0.; finite = True
    drive_end = start.copy(); force = np.zeros(6)
    for _ in range(round(duration / c['step_s'])):
        powered = c['drive'] and data.time < c['drive_duration_s'] - c['step_s'] / 2
        data.ctrl[:] = np.clip(.015 * (c['command_rad_s'] - data.qvel[axle_dofs]),
                               -c['wheel_torque_limit_nm'], c['wheel_torque_limit_nm']) if powered else 0.
        saturated += int(np.count_nonzero(np.abs(data.ctrl) >= .999 * c['wheel_torque_limit_nm']))
        mujoco.mj_step(model, data)
        mujoco.mj_forward(model, data)
        finite = bool(np.isfinite(data.qpos).all() and np.isfinite(data.qvel).all())
        rotation = data.xmat[body].reshape(3, 3)
        dot = float(np.clip(rotation[2, 2], -1, 1)); inversion.append(dot)
        delta = data.xpos[body] - start
        progress = float(delta @ uphill)
        if data.time <= c['drive_duration_s'] + c['step_s'] / 2:
            drive_end = data.xpos[body].copy()
        power = float(np.dot(data.ctrl, data.qvel[axle_dofs])); energy += power * c['step_s']
        normal = np.zeros(4); counts = np.zeros(4, dtype=int)
        for contact_i in range(data.ncon):
            contact = data.contact[contact_i]
            mujoco.mj_contactForce(model, data, contact_i, force)
            for wheel_i, wheel_geom in enumerate(wheel_ids):
                if wheel_geom in (contact.geom1, contact.geom2):
                    normal[wheel_i] += force[0]; counts[wheel_i] += 1
        payload_gap = None
        if c['payload_kg']:
            payload_id = model.geom('payload_collision').id
            payload_gap = min(float(mujoco.mj_geomDistance(model, data, payload_id, wheel, 10., None)) for wheel in wheel_ids)
        quat = data.xquat[body]
        row = dict(t_s=float(data.time), x_m=float(data.xpos[body, 0]), y_m=float(data.xpos[body, 1]),
                   z_m=float(data.xpos[body, 2]), signed_progress_m=progress,
                   cross_slope_drift_m=float(delta @ cross),
                   roll_deg=math.degrees(math.atan2(rotation[2, 1], rotation[2, 2])),
                   pitch_deg=math.degrees(math.asin(float(np.clip(-rotation[2, 0], -1, 1)))),
                   yaw_deg=math.degrees(math.atan2(rotation[1, 0], rotation[0, 0])),
                   tilt_deg=math.degrees(math.acos(dot)), body_up_dot_world_up=dot,
                   quat_w=float(quat[0]), quat_x=float(quat[1]), quat_y=float(quat[2]), quat_z=float(quat[3]),
                   chassis_speed_m_s=float(np.linalg.norm(data.qvel[:3])), shaft_power_w=power,
                   signed_shaft_energy_j=energy, payload_wheel_gap_m=payload_gap,
                   payload_cg_world_z_m=float(data.xipos[model.body('payload').id, 2]) if c['payload_kg'] else None)
        for n in range(4):
            row |= {f'actuator_{n}_nm': float(data.ctrl[n]), f'wheel_{n}_rad_s': float(data.qvel[axle_dofs[n]]),
                    f'normal_force_wheel_{n}_n': float(normal[n]), f'wheel_{n}_contacts': int(counts[n])}
        rows.append(row)
        if not finite:
            break
    if not rows:
        raise ValueError('duration must include at least one physics timestep')
    warnings = {mujoco.mjtWarning(i).name: int(data.warning[i].number) for i in range(len(data.warning)) if data.warning[i].number}
    solver_invalid = any(warnings.get(key, 0) for key in ('mjWARN_BADQPOS', 'mjWARN_BADQVEL', 'mjWARN_BADQACC'))
    sustained = longest_inversion_s(inversion, c['step_s'])
    commanded_progress = float((drive_end - start) @ uphill)
    gaps = [r['payload_wheel_gap_m'] for r in rows if r['payload_wheel_gap_m'] is not None]
    summary = c | dict(finite=finite and not solver_invalid, mujoco_warnings=warnings,
        total_mass_kg=float(sum(model.body_mass)), initial_static_check=check,
        signed_progress_m=rows[-1]['signed_progress_m'], command_end_progress_m=commanded_progress,
        cross_slope_drift_m=rows[-1]['cross_slope_drift_m'],
        peak_tilt_deg=max(r['tilt_deg'] for r in rows), historical_peak_tilt_proxy=any(r['tilt_deg'] > 65 for r in rows),
        longest_inversion_s=sustained, sustained_inversion=sustained >= .5 - 1e-12,
        actuator_saturation_fraction=saturated / (len(rows) * 4),
        wheel_lift_fraction=[sum(r[f'wheel_{n}_contacts'] == 0 for r in rows) / len(rows) for n in range(4)],
        signed_shaft_energy_j=energy, terminal_chassis_speed_m_s=rows[-1]['chassis_speed_m_s'],
        coast_signed_progress_m=rows[-1]['signed_progress_m'] - commanded_progress,
        minimum_payload_wheel_gap_m=min(gaps) if gaps else None,
        simulated_duration_s=rows[-1]['t_s'])
    summary['outcome'] = ('nonfinite_or_solver_warning' if not summary['finite'] else
                          'sustained_inversion' if summary['sustained_inversion'] else
                          'rollback_or_reverse' if commanded_progress <= 0 else 'positive_progress')
    return summary, rows


def write_preview(output_dir, results, traces):
    """Offline recorded 2D projections from raw poses; no live simulation or CDN."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    replay = []
    for result in results:
        name = result['name']
        rows = traces.get(name, [])
        if not rows:
            continue
        spacing = rows[1]['t_s'] - rows[0]['t_s'] if len(rows) > 1 else .04
        stride = max(1, round(.04 / spacing))
        sampled = rows[::stride]
        if sampled[-1] is not rows[-1]:
            sampled.append(rows[-1])
        replay.append(dict(name=name, config=result, frames=[[
            r['t_s'], r['x_m'], r['y_m'], r['z_m'], r['quat_w'], r['quat_x'], r['quat_y'], r['quat_z'],
            r['signed_progress_m'], r['tilt_deg'], r['chassis_speed_m_s']] for r in sampled]))
    if not replay:
        raise ValueError('no recorded trace available for preview')
    preferred = protocol()['preview']['default_case_priority'][:-1]
    default_index = next((i for name in preferred for i, item in enumerate(replay) if item['name'] == name), 0)
    packed = json.dumps(replay, separators=(',', ':'), allow_nan=False).replace('<', '\\u003c')
    html = '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Loaded crawler — recorded simulation</title><style>
body{margin:0;background:#101a22;color:#e1e8ed;font:16px system-ui}main{max-width:1180px;margin:auto;padding:24px}h1{font-size:27px}p{color:#b4c1ca;line-height:1.5}select,button,input{font:inherit;margin:6px;padding:8px;background:#21313e;color:#fff;border:1px solid #5b7486;border-radius:4px}select{max-width:95%}canvas{width:100%;background:#182630;border:1px solid #415666}#scrub{width:65%}#metrics{font-variant-numeric:tabular-nums;line-height:1.8;color:#f3c775}small{color:#a6b9c6}</style>
<main><h1>Recorded simulation · loaded crawler</h1><p>Uncalibrated generic rigid-body model. Provisional vehicle identity. These recorded projections show model sensitivity; they establish no real payload rating, fit or structural approval. All declared cases, including rollback and rollover, are selectable.</p>
<label>Case <select id="cases"></select></label><button id="play">Pause</button><br><label>Recorded time <input id="scrub" type="range" min="0" value="0" step="1"></label><div id="metrics"></div><canvas id="view" width="1120" height="450"></canvas><p id="description"></p><small>Side and rear projections reconstruct chassis/payload attitude from recorded quaternions. Wheels are schematic, suspension deflection is not displayed. Payload collision cuboid uses CAD extents and bounding-box center; its independent inertial body uses weighted CG and assumed diagonal inertia. Raw CSV and source MJCF are authoritative. Play/pause and scrub work offline.</small></main>
<script>const records=__DATA__;const sel=document.getElementById('cases'),scrub=document.getElementById('scrub'),ctx=document.getElementById('view').getContext('2d');let index=0,playing=true,last=0;
records.forEach((r,i)=>{let o=document.createElement('option');o.value=i;o.textContent=r.name+' · '+r.config.outcome;sel.appendChild(o)});sel.value=__DEFAULT__;
function rotate(v,q){let [w,x,y,z]=q;return [(1-2*y*y-2*z*z)*v[0]+(2*x*y-2*z*w)*v[1]+(2*x*z+2*y*w)*v[2],(2*x*y+2*z*w)*v[0]+(1-2*x*x-2*z*z)*v[1]+(2*y*z-2*x*w)*v[2],(2*x*z-2*y*w)*v[0]+(2*y*z+2*x*w)*v[1]+(1-2*x*x-2*y*y)*v[2]]}
function draw(){const r=records[+sel.value],c=r.config,f=r.frames[index],q=f.slice(4,8),origin=f.slice(1,4);scrub.max=r.frames.length-1;scrub.value=index;ctx.clearRect(0,0,1120,450);ctx.font='17px system-ui';ctx.fillStyle='#dce7ee';ctx.fillText('Side projection · X / Z',25,30);ctx.fillText('Rear projection · Y / Z',585,30);
for(let panel=0;panel<2;panel++){let axis=panel,center=panel?840:280,scale=1100;function project(v){return [center+(v[axis]-origin[axis])*scale,370-(v[2]-origin[2]+.055)*scale]};let angle=(panel?c.side_slope_deg:c.slope_deg)*Math.PI/180;ctx.beginPath();for(let k=-1;k<=1;k+=2){let v=[0,0,0];v[axis]=origin[axis]+k*.3;v[2]=v[axis]*Math.tan(angle);let p=project(v);if(k<0)ctx.moveTo(...p);else ctx.lineTo(...p)}ctx.strokeStyle='#8da58d';ctx.lineWidth=2;ctx.stroke();if(c.obstacle_m>0){let a=project([.335,-.3,0]),b=project([.385,.3,c.obstacle_m]);ctx.fillStyle='#83765a';ctx.fillRect(a[0],b[1],b[0]-a[0],a[1]-b[1])};
function box(size,pos,color){let pts=[];for(let x of [-1,1])for(let y of [-1,1])for(let z of [-1,1]){let local=[pos[0]+x*size[0]/2,pos[1]+y*size[1]/2,pos[2]+z*size[2]/2],v=rotate(local,q).map((a,i)=>a+origin[i]);pts.push(project(v))};ctx.strokeStyle=color;ctx.lineWidth=3;for(let i=0;i<8;i++)for(let bit of [1,2,4]){let j=i^bit;if(j>i){ctx.beginPath();ctx.moveTo(...pts[i]);ctx.lineTo(...pts[j]);ctx.stroke()}}}
box([.17,.086,.036],[0,0,0],'#53c39a');if(c.payload_kg>0)box(c.payload_size_m,c.payload_box_center_chassis_m,'#edb755');for(let x of [-1,1])for(let y of [-1,1]){let v=rotate([x*c.wheelbase_m/2,y*c.track_m/2,-.025],q).map((a,i)=>a+origin[i]),p=project(v);ctx.beginPath();ctx.arc(...p,c.tire_radius_m*scale,0,Math.PI*2);ctx.strokeStyle='#a4b2bc';ctx.lineWidth=2;ctx.stroke()}}
document.getElementById('metrics').textContent=`t ${f[0].toFixed(2)} s · signed progress ${f[8].toFixed(3)} m · tilt ${f[9].toFixed(1)}° · speed ${f[10].toFixed(3)} m/s`;
document.getElementById('description').textContent=`Base ${c.base_mass_kg.toFixed(3)} kg + payload ${c.payload_kg.toFixed(3)} kg = total ${c.total_mass_kg.toFixed(3)} kg. Grade ${c.slope_deg}°, side slope ${c.side_slope_deg}°, friction ${c.friction}. Outcome: ${c.outcome}. Longest inversion: ${c.longest_inversion_s.toFixed(3)} s. Actuator saturation: ${(100*c.actuator_saturation_fraction).toFixed(1)}%. Command ends at ${c.drive_duration_s}s; zero torque coast follows.`}
sel.onchange=()=>{index=0;draw()};scrub.oninput=()=>{index=+scrub.value;draw()};document.getElementById('play').onclick=()=>{playing=!playing;document.getElementById('play').textContent=playing?'Pause':'Play'};function tick(now){if(playing&&now-last>=40){last=now;index=(index+1)%records[+sel.value].frames.length;draw()}requestAnimationFrame(tick)}draw();requestAnimationFrame(tick);</script></html>'''
    (output_dir / 'preview.html').write_text(html.replace('__DATA__', packed).replace('__DEFAULT__', str(default_index)))
    # Reference and poster time are preregistered, independent of outcomes.
    r = replay[default_index]; c = r['config']
    f = min(r['frames'], key=lambda frame: abs(frame[0] - protocol()['preview']['poster_time_s']))
    origin = np.array(f[1:4]); matrix = np.zeros(9)
    mujoco.mju_quat2Mat(matrix, np.array(f[4:8]))
    rotation = matrix.reshape(3, 3)
    fig, axes = plt.subplots(1, 2, figsize=(12, 4), facecolor='#101a22')
    for ax, axis, title in zip(axes, (0, 1), ('Side projection', 'Rear projection')):
        ax.set_facecolor('#182630'); ax.tick_params(colors='white')
        ax.set_title(title, color='white')
        ax.set(xlim=(origin[axis]-.3, origin[axis]+.3), ylim=(origin[2]-.1, origin[2]+.25), aspect='equal')
        angle = math.radians(c['slope_deg'] if axis == 0 else c['side_slope_deg'])
        ground_x = np.array([origin[axis]-.3, origin[axis]+.3])
        ax.plot(ground_x, ground_x*np.tan(angle), color='#8da58d')
        if c['obstacle_m']:
            ax.fill_between([.335,.385] if axis == 0 else [-.3,.3], 0, c['obstacle_m'], color='#83765a')
        boxes = [([.17,.086,.036], [0,0,0], '#53c39a')]
        if c['payload_kg']:
            boxes.append((c['payload_size_m'], c['payload_box_center_chassis_m'], '#edb755'))
        for size, center, color in boxes:
            corners = []
            for x in (-1,1):
                for y in (-1,1):
                    for z in (-1,1):
                        corners.append(origin + rotation @ (np.array(center)+np.array(size)*[x,y,z]/2))
            for i in range(8):
                for bit in (1,2,4):
                    j = i ^ bit
                    if j > i:
                        ax.plot([corners[i][axis],corners[j][axis]], [corners[i][2],corners[j][2]], color=color, linewidth=2)
        for x in (-1,1):
            for y in (-1,1):
                wheel = origin + rotation @ [x*c['wheelbase_m']/2, y*c['track_m']/2, -.025]
                ax.add_patch(Circle((wheel[axis],wheel[2]), c['tire_radius_m'], fill=False, edgecolor='#a4b2bc'))
    fig.suptitle('Loaded crawler · recorded model preview\nUncalibrated; no actual vehicle payload capability established', color='white')
    fig.tight_layout(); fig.savefig(output_dir / 'poster.png', dpi=140); plt.close(fig)


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def source_commit():
    """Full study gate: source and protocol must have been frozen in HEAD."""
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    for path in [Path(__file__), PROTOCOL_PATH, ROOT / 'experiments/mechanics.py']:
        relative = path.relative_to(ROOT).as_posix()
        try:
            committed = subprocess.check_output(['git', 'show', f'{commit}:{relative}'], cwd=ROOT, stderr=subprocess.DEVNULL)
        except subprocess.CalledProcessError as exc:
            raise RuntimeError(f'freeze source/protocol in a commit before run: {relative}') from exc
        if committed != path.read_bytes():
            raise RuntimeError(f'uncommitted source/protocol change: {relative}')
    return commit


def run(output_dir: Path, payload_path: Path):
    """Execute all frozen cases after the owner commits and registers the protocol.

    Returns manifest with engine/version, case inventory and results. No calls to
    this function are made by limiting tests or by importing this module.
    """
    if mujoco.__version__ != protocol()['engine']['version']:
        raise RuntimeError('exact preregistered MuJoCo version required')
    commit = source_commit()
    payload_path = Path(payload_path).resolve()
    payload = load_payload(payload_path)
    output_dir = Path(output_dir).resolve()
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError('refusing to overwrite prior study output')
    output_dir.mkdir(parents=True, exist_ok=True)
    cases = generate_cases(payload)
    (output_dir / 'cases.json').write_text(json.dumps(cases, indent=2, allow_nan=False) + '\n')
    (output_dir / 'payload-input.json').write_bytes(payload_path.read_bytes())
    (output_dir / 'protocol.json').write_bytes(PROTOCOL_PATH.read_bytes())
    results = []; preview_traces = {}
    for case in cases:
        name = case['name']
        (output_dir / f'{name}.xml').write_text(model_xml(case))
        try:
            result, rows = simulate_case(case)
        except Exception as exc:
            result = case | dict(outcome='execution_error', finite=False, error=f'{type(exc).__name__}: {exc}')
            rows = []
        results.append(result)
        if rows:
            with (output_dir / f'{name}.csv').open('w', newline='') as target:
                writer = csv.DictWriter(target, fieldnames=list(rows[0]), lineterminator='\n')
                writer.writeheader(); writer.writerows(rows)
            preview_traces[name] = rows[::20] + ([rows[-1]] if rows[-1] is not rows[::20][-1] else [])
        # Preserve partial/error outcomes if interrupted; never discard a failure.
        (output_dir / 'summary.json').write_text(json.dumps(results, indent=2, allow_nan=False) + '\n')
    # Preview detects the retained trace spacing and keeps40ms recorded frames.
    write_preview(output_dir, results, preview_traces)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    for base in protocol()['base_mass_kg']:
        selected = [r for r in results if r['group'] == 'grade' and r['base_mass_kg'] == base and 'command_end_progress_m' in r]
        axes[0].scatter([r['payload_kg'] for r in selected], [r['command_end_progress_m'] for r in selected], s=12, alpha=.5, label=f'base {base:g}kg')
    axes[0].axhline(0, color='black', linewidth=.7)
    axes[0].set(xlabel='Added payload (kg)', ylabel='Signed command-end uphill progress (m)', title='Every grade/friction case retained'); axes[0].legend()
    selected = [r for r in results if 'longest_inversion_s' in r]
    axes[1].scatter([r['peak_tilt_deg'] for r in selected], [r['longest_inversion_s'] for r in selected], s=12, alpha=.5)
    axes[1].axhline(.5, color='red', linewidth=.8)
    axes[1].set(xlabel='Peak world tilt (degrees)', ylabel='Longest continuous inversion (s)', title='Historical tilt proxy vs persistent inversion')
    fig.tight_layout(); fig.savefig(output_dir / 'loaded-crawler.png', dpi=150); plt.close(fig)
    inputs = [Path(__file__), ROOT / 'experiments/mechanics.py', PROTOCOL_PATH,
              ROOT / 'configs/packaging/parts-envelopes.json', payload_path, ROOT / 'requirements.txt']
    manifest = dict(stage_id=protocol()['stage_id'], source_commit=commit,
                    generated_at_utc=datetime.now(timezone.utc).isoformat(),
                    engine='MuJoCo', engine_version=mujoco.__version__, numpy_version=np.__version__,
                    matplotlib_version=matplotlib.__version__, python_version=sys.version, platform=platform.platform(),
                    cases=len(cases), results=results,
                    input_hashes={str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path): sha256(path) for path in inputs},
                    output_hashes={path.name: sha256(path) for path in sorted(output_dir.iterdir()) if path.is_file()},
                    interpretation=protocol()['interpretation'])
    (output_dir / 'manifest.json').write_text(json.dumps(manifest, indent=2, allow_nan=False) + '\n')
    return manifest


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, default=Path('results/loaded-crawler'))
    parser.add_argument('--payload-path', type=Path, default=Path('results/packaging/payload-for-physics.json'))
    args = parser.parse_args()
    run(args.output_dir, args.payload_path)
