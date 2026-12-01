"""Geometry-informed but uncalibrated mini-crawler rigid-body experiments."""
import csv
import json
import math
from pathlib import Path
import numpy as np
import mujoco

BASE = dict(wheelbase_m=.155, track_m=.110, tire_radius_m=.030,
            chassis_mass_kg=.60, wheel_mass_kg=.05, payload_kg=.20,
            payload_height_m=.055, wheel_torque_limit_nm=.08,
            slope_deg=0., side_slope_deg=0., friction=.8, obstacle_m=0.,
            drive=True, step_s=.002)


def required_force(mass_kg, slope_deg, rolling_coefficient=.03):
    theta=math.radians(slope_deg)
    return mass_kg*9.81*(math.sin(theta)+rolling_coefficient*math.cos(theta))


def traction_margin(mass_kg, slope_deg, friction, rolling_coefficient=.03):
    theta=math.radians(slope_deg)
    return friction*mass_kg*9.81*math.cos(theta)-required_force(mass_kg,slope_deg,rolling_coefficient)


def model_xml(config):
    c=BASE|config
    pitch=-math.radians(c['slope_deg']); roll=math.radians(c['side_slope_deg'])
    contact_height=(.025+c['tire_radius_m'])/(math.cos(pitch)*math.cos(roll))
    wheels=[]; actuators=[]
    for n,(x,y) in enumerate([(1,1),(1,-1),(-1,1),(-1,-1)]):
        wheels.append(f'''<body name="susp{n}" pos="{x*c['wheelbase_m']/2} {y*c['track_m']/2} -.025">
          <inertial pos="0 0 0" mass=".01" diaginertia=".00001 .00001 .00001"/>
          <joint name="spring{n}" type="slide" axis="0 0 1" range="-.012 .012" stiffness="300" damping="3"/>
          <body name="wheel{n}"><joint name="axle{n}" axis="0 1 0" damping=".0001"/>
            <geom type="cylinder" size="{c['tire_radius_m']} .01" euler="1.57079632679 0 0" mass="{c['wheel_mass_kg']}" rgba=".12 .15 .12 1" friction="{c['friction']} .002 .0001"/>
          </body></body>''')
        actuators.append(f'<motor joint="axle{n}" ctrllimited="true" ctrlrange="-{c["wheel_torque_limit_nm"]} {c["wheel_torque_limit_nm"]}"/>')
    obstacle=f'<geom name="root" type="box" pos=".36 0 {c["obstacle_m"]/2}" size=".025 .3 {c["obstacle_m"]/2}"/>' if c['obstacle_m'] else ''
    return f'''<mujoco model="generic_18_crawler"><compiler angle="radian"/><option timestep="{c['step_s']}" gravity="0 0 -9.81" integrator="implicitfast"/>
    <default><joint limited="auto"/><geom condim="6" solref=".006 1" friction="{c['friction']} .002 .0001"/></default>
    <worldbody><light pos="0 0 3"/><geom type="plane" size="10 10 .1" euler="{roll} {pitch} 0" rgba=".6 .65 .55 1"/>{obstacle}
    <body name="chassis" pos="0 0 {contact_height}" euler="{roll} {pitch} 0"><freejoint/>
      <geom type="box" size=".085 .043 .018" mass="{c['chassis_mass_kg']}" rgba=".1 .4 .22 1"/>
      <geom type="box" pos="0 0 {c['payload_height_m']}" size=".045 .03 .015" mass="{c['payload_kg']}" rgba=".65 .8 .2 1"/>
      {''.join(wheels)}</body></worldbody><actuator>{''.join(actuators)}</actuator></mujoco>'''


def simulate_case(config, duration=4.):
    c=BASE|config; model=mujoco.MjModel.from_xml_string(model_xml(c)); data=mujoco.MjData(model)
    body=model.body('chassis').id
    indices=[model.jnt_dofadr[model.joint(f'axle{n}').id] for n in range(4)]
    # Start at rest with unloaded wheel geometry touching the plane; include initial transients.
    mujoco.mj_forward(model,data)
    start=data.xpos[body].copy(); rows=[]; peak_tilt=0
    for i in range(int(duration/c['step_s'])):
        data.ctrl[:]=np.clip(.015*(9-data.qvel[indices]),-c['wheel_torque_limit_nm'],c['wheel_torque_limit_nm']) if c['drive'] else 0
        mujoco.mj_step(model,data)
        up=data.xmat[body].reshape(3,3)[:,2]
        tilt=math.degrees(math.acos(float(np.clip(up[2],-1,1))))
        peak_tilt=max(peak_tilt,tilt)
        if i%10==0:
            rows.append([float(data.time),*map(float,data.xpos[body]),tilt,float(np.mean(data.qvel[indices])),float(np.sum(data.ctrl*data.qvel[indices]))])
    delta=data.xpos[body]-start
    normal_distance=float(delta[0]/max(math.cos(math.radians(c['slope_deg'])),.1))
    summary={**c,'distance_m':normal_distance,'lateral_m':float(delta[1]),'peak_tilt_deg':peak_tilt,
             'overturned':peak_tilt>65,'finite':bool(np.isfinite(data.qpos).all()),
             'mass_kg':float(np.sum(model.body_mass)),
             'ideal_traction_margin_n':traction_margin(float(np.sum(model.body_mass)),c['slope_deg'],c['friction'])}
    return summary,rows


def run(output_dir:Path):
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    output_dir.mkdir(parents=True,exist_ok=True)
    cases=[]
    for slope in (0,10,20,30):
        for mu in (.35,.6,.9): cases.append({'name':f'grade_{slope}_mu_{mu}','slope_deg':slope,'friction':mu})
    for h in (.01,.02,.03): cases.append({'name':f'root_{h}','obstacle_m':h})
    for roll in (15,25,35):
        for height in (.03,.14): cases.append({'name':f'cross_{roll}_payload_{height}','side_slope_deg':roll,'payload_height_m':height,'payload_kg':.5,'drive':False})
    results=[]
    for case in cases:
        result,rows=simulate_case(case); results.append(result)
        with (output_dir/(case['name']+'.csv')).open('w') as f:
            w=csv.writer(f,lineterminator="\n"); w.writerow(['t_s','x_m','y_m','z_m','tilt_deg','wheel_rad_s','shaft_power_w']); w.writerows(rows)
    (output_dir/'crawler.xml').write_text(model_xml({}))
    (output_dir/'summary.json').write_text(json.dumps(results,indent=2))
    fig,axes=plt.subplots(1,2,figsize=(11,4))
    for mu in (.35,.6,.9):
        sel=[r for r in results if r['name'].startswith('grade') and r['friction']==mu]
        axes[0].plot([r['slope_deg'] for r in sel],[r['distance_m'] for r in sel],'-o',label=f'friction {mu}')
    axes[0].set(xlabel='Uphill slope (degrees)',ylabel='Travel after 4 s (m)',title='Rigid-body traction sensitivity'); axes[0].legend()
    for height in (.03,.14):
        sel=[r for r in results if r['name'].startswith('cross') and r['payload_height_m']==height]
        axes[1].plot([r['side_slope_deg'] for r in sel],[r['peak_tilt_deg'] for r in sel],'-o',label=f'payload z={height} m')
    axes[1].set(xlabel='Cross slope (degrees)',ylabel='Peak world tilt (degrees)',title='Raised payload / cross-slope sensitivity'); axes[1].legend()
    fig.tight_layout(); fig.savefig(output_dir/'mechanics.png',dpi=150); plt.close(fig)
    return {'engine':mujoco.__version__,'cases':len(results),'results':results}

if __name__=='__main__': run(Path('results/mechanics'))
