"""Provisional DC drive, steering/navigation and transport-timeout experiments."""
import csv
import json
import math
from pathlib import Path
import numpy as np
from scipy.integrate import solve_ivp

DRIVE=dict(mass_kg=1.04,radius_m=.03,gear=90.,gear_efficiency=.55,
           resistance_ohm=2.4,inductance_h=.001,kt_nm_a=.002,ke_vs_rad=.002,
           motor_inertia_kg_m2=2e-6,motor_drag_nm_s=2e-7,battery_v=7.4,
           rolling=.03,kp=2.,ki=1.)


def motor_case(name,grade_deg=0,target_m_s=.2,friction=.8,cut_power=False,battery_v=7.4):
    p=DRIVE|{'battery_v':battery_v}; theta=math.radians(grade_deg)
    max_force=friction*p['mass_kg']*9.81*math.cos(theta)
    def rhs(t,state):
        current,omega,v,x,integral,energy,loss=state
        err=target_m_s-v
        raw=p['kp']*err+p['ki']*integral
        duty=float(np.clip(raw,-1,1))
        integration=err if abs(raw)<1 or raw*err<0 else 0.
        cut=cut_power and t>=4.5
        di=-current/.002 if cut else (p['battery_v']*duty-p['resistance_ohm']*current-p['ke_vs_rad']*omega)/p['inductance_h']
        slip=omega/p['gear']*p['radius_m']-v
        force=max_force*np.tanh(slip/.02)
        shaft_load=gearbox_load(force,omega,p['radius_m'],p['gear'],p['gear_efficiency'])
        dw=(p['kt_nm_a']*current-shaft_load-p['motor_drag_nm_s']*omega)/p['motor_inertia_kg_m2']
        road=p['mass_kg']*9.81*(math.sin(theta)+p['rolling']*math.cos(theta)*np.tanh(v/.01))
        dv=(force-road)/p['mass_kg']
        return [di,dw,dv,v,integration,max(0,p['battery_v']*duty*current) if not cut else 0,current**2*p['resistance_ohm']]
    t=np.linspace(0,8,801)
    sol=solve_ivp(rhs,(0,8),np.zeros(7),t_eval=t,method='Radau',max_step=.01,rtol=1e-6,atol=1e-8)
    if not sol.success: raise RuntimeError(sol.message)
    i,w,v,x,integral,energy,heat=sol.y
    slip=w/p['gear']*p['radius_m']-v
    rows=np.column_stack((t,i,w,v,x,energy,heat,slip))
    result=dict(name=name,grade_deg=grade_deg,friction=friction,cut_power=cut_power,battery_v=battery_v,
                final_speed_m_s=float(v[-1]),peak_current_a=float(np.max(abs(i))),distance_m=float(x[-1]),
                electrical_energy_j=float(energy[-1]),copper_heat_j=float(heat[-1]),peak_slip_m_s=float(np.max(abs(slip))),
                post_cut_displacement_m=float(x[-1]-x[450]) if cut_power else None)
    return result,rows


def watchdog_latency(timeout_s,control_period_s):
    if timeout_s<0 or control_period_s<=0: raise ValueError('Timeout must be nonnegative and control period positive')
    return timeout_s+control_period_s


def navigate(noise_m=0.,seed=19,dropout=False,rate_hz=3.):
    """Planar bicycle with ideal yaw/velocity; sigma is per-axis Gaussian, not CEP."""
    rng=np.random.default_rng(seed); dt=.02; x=y=yaw=0.; measured=np.zeros(2); fix_age=0.; rows=[]; previous_speed=0.
    tx=np.linspace(0,9,1801); ty=.15*np.sin(tx/.8)
    for step in range(2000):
        t=step*dt; unavailable=dropout and 15<=t<18
        if step%max(1,round(1/(rate_hz*dt)))==0 and not unavailable:
            measured=np.array([x,y])+rng.normal(0,noise_m,2); fix_age=0
        else:
            # Ideal-heading/wheel-odometry propagation between fixes, not GNSS heading.
            measured=odometry_step(measured,previous_speed,yaw,dt)
            fix_age+=dt
        v=0 if fix_age>.7 else .2
        closest=int(np.argmin((tx-measured[0])**2+(ty-measured[1])**2))
        goal=min(len(tx)-1,closest+50)
        alpha=math.atan2(ty[goal]-measured[1],tx[goal]-measured[0])-yaw
        distance=max(.1,math.hypot(tx[goal]-measured[0],ty[goal]-measured[1]))
        desired=float(np.clip(math.atan2(2*.155*math.sin(alpha),distance),-.45,.45))
        # Realizable steering actuator: 150deg/s rate bound, 90ms first-order response.
        previous=rows[-1][5] if rows else 0.
        delta=previous+float(np.clip((desired-previous)*dt/.09,-2.618*dt,2.618*dt))
        x+=v*math.cos(yaw)*dt; y+=v*math.sin(yaw)*dt; yaw+=v/.155*math.tan(delta)*dt
        previous_speed=v
        error=y-.15*math.sin(x/.8)
        rows.append([t,x,y,yaw,error,delta,fix_age,v])
    arr=np.array(rows)
    result=dict(noise_sigma_m=noise_m,seed=seed,dropout=dropout,rate_hz=rate_hz,
                rms_cross_track_m=float(np.sqrt(np.mean(arr[:,4]**2))),
                max_cross_track_m=float(np.max(abs(arr[:,4]))),
                outside_35mm_fraction=float(np.mean(abs(arr[:,4])>.035)),
                stopped_s=float(np.sum(arr[:,7]==0)*dt),distance_x_m=float(x))
    return result,arr


def run(output_dir:Path):
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    output_dir.mkdir(parents=True,exist_ok=True)
    drives=[]; drive_traces={}
    for name,args in [('flat',{}),('grade15',{'grade_deg':15}),('grade30',{'grade_deg':30}),
                      ('low_traction',{'grade_deg':30,'friction':.3}),('low_battery',{'battery_v':6.}),
                      ('kill_flat',{'cut_power':True}),('kill_downhill',{'cut_power':True,'grade_deg':-15})]:
        result,trace=motor_case(name,**args); drives.append(result);drive_traces[name]=trace
        with (output_dir/(name+'.csv')).open('w') as f:
            w=csv.writer(f,lineterminator="\n");w.writerow(['t_s','current_a','motor_rad_s','speed_m_s','distance_m','input_energy_j','copper_heat_j','wheel_slip_m_s']);w.writerows(trace)
    navs=[]; nav_traces={}
    for noise in (0.,.02,.5,1.5):
        for dropout in (False,True):
            result,trace=navigate(noise_m=noise,dropout=dropout);navs.append(result);nav_traces[(noise,dropout)]=trace
            np.savetxt(output_dir/f'nav_sigma_{noise}_drop_{dropout}.csv',trace,delimiter=',',header='t_s,x_m,y_m,yaw_rad,cross_track_m,steer_rad,fix_age_s,speed_m_s',comments='')
    # Monte Carlo sensitivity (20 reproducible independent seeds per assumed noise).
    mc=[]; mc_trials=[]
    for noise in (.02,.5,1.5):
        trial_results=[navigate(noise_m=noise,seed=s)[0] for s in range(20)]
        mc_trials.extend(trial_results)
        trials=[r['rms_cross_track_m'] for r in trial_results]
        mc.append(dict(sigma_m=noise,n=20,rms_median_m=float(np.median(trials)),rms_p95_m=float(np.percentile(trials,95))))
    timeout=[]
    for tau in (.1,.3,1.):
        for v in (.2,.5):
            delay=watchdog_latency(tau,.02);timeout.append(dict(timeout_s=tau,speed_m_s=v,worst_detection_s=delay,
                travel_before_brake_m=v*delay,total_stop_distance_m=v*delay+v*v/(2*.5)))
    summary=dict(drive_parameters_assumed=DRIVE,drive=drives,navigation=navs,monte_carlo=mc,monte_carlo_trials=mc_trials,watchdog=timeout,
        limitations=['No measured motor/ESC constants','Motor model and rigid-body model are separate experiments, not co-simulation',
                     'Navigation assumes ideal yaw and wheel odometry; GNSS sigma is illustrative and not receiver CEP',
                     'Stop-distance formula assumes 0.5m/s2 deceleration; downhill freewheeling has no guaranteed stop'])
    (output_dir/'summary.json').write_text(json.dumps(summary,indent=2))
    fig,axs=plt.subplots(1,2,figsize=(11,4))
    for name in ('flat','grade15','low_traction','kill_downhill'):
        tr=drive_traces[name];axs[0].plot(tr[:,0],tr[:,3],label=name)
    axs[0].set(xlabel='Time (s)',ylabel='Speed (m/s)',title='DC motor + traction + PI speed control');axs[0].legend()
    for noise in (0.,.02,.5,1.5):
        tr=nav_traces[(noise,False)];axs[1].plot(tr[:,1],tr[:,2],label=f'sigma={noise} m')
    tx=np.linspace(0,8,400);axs[1].plot(tx,.15*np.sin(tx/.8),'k--',label='route')
    axs[1].set(xlabel='x (m)',ylabel='y (m)',title='GNSS noise / steering sensitivity');axs[1].legend()
    fig.tight_layout();fig.savefig(output_dir/'drive-navigation.png',dpi=150);plt.close(fig)
    return summary


def gearbox_load(force_n, omega_rad_s, radius_m=.03, gear=90., efficiency=.55):
    ideal=force_n*radius_m/gear
    # Smooth passive loss: gearbox loss power is nonnegative in either direction.
    # 1rad/s velocity smoothing and 1mW power smoothing are numerical assumptions.
    a=1/efficiency-1
    b=1-efficiency
    coefficient=(a+b)/2+(a-b)/2*math.tanh(ideal*omega_rad_s/.001)
    return ideal+abs(ideal)*coefficient*math.tanh(omega_rad_s/1.)

def odometry_step(position, speed_m_s, yaw_rad, dt_s):
    return np.asarray(position)+speed_m_s*np.array([math.cos(yaw_rad),math.sin(yaw_rad)])*dt_s

if __name__=='__main__':run(Path('results/drive_navigation'))
