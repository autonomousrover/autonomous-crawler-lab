"""Stage 045. Behavioral SPICE trials, held-logic timeline and explicit energy balance."""
from functools import cache
from math import sqrt, floor, sin, tau
from pathlib import Path
import json
import re
import shutil
import subprocess

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


@cache
def settings():
    model=json.loads((ROOT/'configs/interconnect/model.json').read_text())
    parts={p['reference']:p for p in model['components']}
    def val(ref):
        value=parts[ref]['value']
        match=re.fullmatch(r'([.\d]+)(k|M|mOhm|nF|uF|F)?(?: .*)?',value)
        number,unit=match.groups()
        return float(number)*{None:1,'k':1000,'M':1e6,'mOhm':1e-3,'nF':1e-9,'uF':1e-6,'F':1}[unit]
    def divider(top,bottom):
        return 1+val(top)/val(bottom)
    ratio=val('R1013')/(val('R1012')+val('R1013'))
    code=floor(16*ratio)
    if code>7 or abs(ratio-(code+.5)/16)>.015:
        raise ValueError('LTC6994-1 DIV settings outside rising-edge selection table')
    r=val('R1003')/val('R1004')
    return dict(deadline=8**code*1e-6*val('R1011')/50000,divcode=code,ready=.405*(1+r),
                ready_lo=.405*.985*(1+r*.99/1.01),ready_hi=.405*1.015*(1+r*1.01/.99),
                charge=1.2*divider('R407','R408'), charge_lo=1.176*(1+val('R407')/val('R408')*.999/1.001),
                cut=.70*divider('R610','R611'),restart=.8*divider('R610','R611'),main_good=.405*divider('R1001','R1002'),
                held=.8*divider('R606','R607'), pi_pg=.405*divider('R811','R812'),
                dvdt=2e6/(val('C803')*1e12),ilim=3334/val('R808'),bleed=val('R810'),pi_c=val('C806'),
                fresh_c=4*val('C301')/2,bank_shunt=val('R301'),pi_shunt=val('R801'),
                wet=val('R719'),translator=val('R720')+val('R721'),wet_pull=val('R722'),ok_pull=val('R703'),
                hot_up=val('R517'),hot_down=val('R519'))


# Each trial retains the generated netlist, native console streams, ASCII vector file, and command.
ANALOG=('rail-nominal','rail-low','rail-dropout','inrush-nominal','inrush-large','inrush-overload',
        'isolated-data','isolated-aon','usb-injection','usb-isolated','esp-usb-injection','esp-usb-isolated',
        'stop-reset','stop-watchdog','stop-held-rearm','returns-intact','returns-unplugged','main-mate-open',
        'pack-forward-off','pack-reverse-off','pack-on','assist-body-diode','assist-reverse',
        'thermal-healthy','thermal-hot-open','thermal-cold-open','thermal-bias-lost','thermal-unplugged','thermal-stuck-high',
        'stop-wetting-6V','stop-wetting-8.4V','reserve-fresh','reserve-aged')


def deck(case):
    s=settings()
    step,end='0.1m','80m'
    if case.startswith('rail-'):
        low=case!='rail-nominal'
        pack=3.8 if case=='rail-dropout' else 5.45 if low else 7.4
        # Regulated source equivalents only. Current at their input is an imposed disturbance.
        body=f"""Vpack raw 0 {pack}
Rpack raw sys {0.16 if low else 0.07}
Istep sys 0 PULSE(.25 1.5 10m 10u 10u 100m 200m)
Baon aon 0 V=max(0,min(5,v(sys)-0.65))
Bheld held 0 V=(v(sys)>{s['cut']}) ? {s['held']*(.98 if low else 1)} : 0
Rreg held ef {0.12 if low else .035}
Rswitch ef jack {s['pi_shunt']+.0283+.02}
Rload jack ret 4.15
Rreturn ret 0 .025
Blogic logic 0 V=max(0,min(3.3,v(aon)-.4))
Bjack rail 0 V=v(jack,ret)"""
        vectors='v(sys) v(rail) v(logic) v(held)'
    elif case.startswith('inrush-'):
        extra=6800e-6 if case.endswith('large') else 470e-6
        load=1.4 if case.endswith('overload') else 10
        body=f"""Vheld src 0 {s['held']}
Vmeasure src input 0
Bramp target 0 V=min({s['held']},max(0,(time-.001)*{s['dvdt']}))
Bswitch input out I=min({s['ilim']},max(0,v(target,out)/.04))
Cload out 0 {extra+s['pi_c']}
Rwork out 0 {load}
Rbleed out 0 {s['bleed']}"""
        vectors='v(out) i(Vmeasure) v(target)'
    elif 'usb-' in case or case.startswith('isolated-'):
        isolated=case.endswith('isolated')
        data=case.startswith('isolated-')
        voltage=3.3 if data else 5
        rs='1e12' if isolated else ('330k' if data else '.12')
        body=f"""Vexternal src 0 {voltage}
Vmeasure src input 0
Rpath input a {rs}
"""
        if case.startswith('esp-usb'):
            body+='Dusb a off schottky\n.model schottky D(Is=1u N=1.1 Rs=.06)\n'
        else:
            body+='Rcontact a off .02\n'
        body+=f"Roff off 0 {10000 if data else 10}\nCoff off 0 10u"
        vectors='v(off) i(Vmeasure)'
    elif case.startswith('reserve-'):
        # Independent continuous depletion: stop interpretation at first loaded EN crossing.
        # The final tail deliberately holds a test load past cutoff to expose the crossing.
        c=12.6 if case=='reserve-aged' else s['fresh_c']
        r=(.034 if case=='reserve-aged' else .017)+s['bank_shunt']+.025
        body=f"""Cbank bank 0 {c} ic={s['ready']}
Rseries bank input {r}
Bload input 0 I=6.03/(.75*max(v(input),2.5))"""
        vectors='v(bank) v(input)'
        step,end='5m','10'
    elif case.startswith('stop-wetting'):
        pack=6 if case=='stop-wetting-6V' else 8.4
        body=f"""Vpack wet 0 {pack}
Vlogic aon 0 3.3
R719 wet 0 {s['wet']}
R720and721 wet 0 {s['translator']}
R722 aon 0 {s['wet_pull']}
R703 aon 0 {s['ok_pull']}"""
        vectors='v(wet) i(Vpack) i(Vlogic)'
    elif case.startswith('stop-'):
        # U704 D tied high, rising-edge clock and dominant asynchronous clear.
        watchdog=case=='stop-watchdog'
        held_button=case=='stop-held-rearm'
        # Last WDI edge at 15 ms, fixed nominal 200 ms interval on U701.
        wd='PWL(0 3.3 215m 3.3 215.01m 0)' if watchdog else '3.3'
        operator='3.3' if watchdog else 'PWL(0 3.3 50m 3.3 50.01m 0)'
        clock='PWL(0 0 5m 0 5.01m 3.3 6m 3.3 6.01m 0 34m 0 34.01m 3.3 35m 3.3 35.01m 0)'
        req=por='3.3'
        if held_button:
            clock=('PWL(0 0 5m 0 5.01m 3.3 36m 3.3 36.01m 0 42m 0 42.01m 3.3 '
                   '52m 3.3 52.01m 0 54m 0 54.01m 3.3 68m 3.3 68.01m 0 70m 0 70.01m 3.3)')
            req='PWL(0 3.3 39m 3.3 39.01m 0 48m 0 48.01m 3.3)'
            por='PWL(0 3.3 58m 3.3 58.01m 0 64m 0 64.01m 3.3)'
            operator='PWL(0 3.3 75m 3.3 75.01m 0)'
        if watchdog:end='250m'
        body=f"""Vpack pack 0 7.4
Voperator op 0 {operator}
Vesp esp 0 PWL(0 3.3 20m 3.3 20.01m 0 29m 0 29.01m 3.3)
Vwatch wd 0 {wd}
Vgpio9 req 0 {req}
Vpor por 0 {por}
Vrearm clk 0 {clock}
Vlogic aon 0 3.3
Senergy pack esc op 0 contact
Resc esc 0 8
Bsense clr 0 V=(min(min(v(req),v(por)),min(v(op),min(v(esp),v(wd))))<1.6) ? 3.3 : 0
Adigitize [aon clk clr] [d_data d_clk d_clear] adc
Aflipflop d_data d_clk NULL d_clear d_q NULL hc74
Aoutput [d_q] [q] dac
.model adc adc_bridge(in_low=1.65 in_high=1.65)
.model dac dac_bridge(out_low=0 out_high=3.3 t_rise=10n t_fall=10n)
.model hc74 d_dff(ic=0 clk_delay=10n reset_delay=10n)
.model contact sw(Ron=.02 Roff=1e12 Vt=1.65 Vh=.05)"""
        vectors='v(esc) v(q) v(esp) v(wd) v(op) v(req) v(por) v(clk) v(clr)'
    elif case.startswith('returns-') or case=='main-mate-open':
        # Floating cell and protected ground distinct. Open midpoint is never tied to either end of the cell stack.
        opened=case=='main-mate-open'
        sig='1e12' if case!='returns-intact' else '100k'
        body=f"""Vlower mid neg 3.7
Vupper pos mid 3.7
RmainP pos fused {'1e12' if opened else '.02'}
RmainN neg hub {'1e12' if opened else '.02'}
Rlowref neg 0 10meg
Rsense mid sense 100
Rvc1 sense hub 10meg
Vreturn hub 0 0
Rdrive fused esc .04
Resc esc eret 5
Rdedicated eret hub .04
Rsignal eret hub {sig}
Vbank cap hub 4.86
Rbankfeed cap mux .04
Rcompute mux cret 4
Rbankreturn cret hub .04
Rsignal2 cret hub {sig}
"""
        vectors='v(esc,eret) v(eret) v(cret) v(mux,cret) v(sense) i(Vupper)'
    elif case.startswith(('pack-','assist-')):
        # Back-to-back NMOS intrinsic diodes converge at FET_PAIR_D. Q103 source PACK_P, drain GATE_DSG.
        v=7.4 if case!='pack-reverse-off' and case!='assist-reverse' else -7.4
        body=f"""Vin src 0 {v}
Vmeas src a 0
Rload out 0 1000
.model body D(Is=1n N=1.4 Rs=.02)
"""
        if case.startswith('pack-'):
            r='.006' if case=='pack-on' else '1e11'
            body+=f"Dchg a drain body\nDdsg out drain body\nRch a drain {r}\nRds out drain {r}"
        else:
            body+='Dassist a out body\n'
        vectors='v(out) i(Vmeas)'
    elif case.startswith('thermal-'):
        bias=0 if case=='thermal-bias-lost' else 3.3
        hot='1e12' if case in ('thermal-hot-open','thermal-unplugged') else '.1'
        cold='1e12' if case in ('thermal-cold-open','thermal-unplugged') else '.1'
        stuck='.01' if case=='thermal-stuck-high' else '1e12'
        body=f"""Vbias vs 0 {bias}
Vlogic receiver 0 3.3
R517 vs hremote {s['hot_up']}
R518 vs cremote {s['hot_up']}
Rhot hremote hot {hot}
Rcold cremote cold {cold}
R519 hot 0 {s['hot_down']}
R520 cold 0 {s['hot_down']}
Rfault receiver hot {stuck}
Bsensor hdrive 0 V={3.3 if case=='thermal-stuck-high' else 0}
Ssensor hremote 0 hdrive 0 sensor
.model sensor sw(Ron=10 Roff=1e12 Vt=1.5)
Bpermit permit 0 V=(min(v(hot),v(cold))>2) ? 3.3 : 0"""
        vectors='v(hot) v(cold) v(permit)'
    else:
        raise ValueError(case)
    return f"""045 {case} | explicit engineering equivalents; see protocol
{body}
.control
set wr_singlescale
set wr_vecnames
tran {step} {end} 0 {step} uic
wrdata trace.dat {vectors}
quit
.endc
.end
"""


def solve(case,out):
    out=Path(out)
    out.mkdir(parents=True,exist_ok=False)
    (out/'case.cir').write_text(deck(case))
    executable=shutil.which('ngspice') or '/opt/homebrew/bin/ngspice'
    argv=[executable,'-b','case.cir']
    result=subprocess.run(argv,cwd=out,capture_output=True)
    (out/'stdout.txt').write_bytes(result.stdout)
    (out/'stderr.txt').write_bytes(result.stderr)
    (out/'command.json').write_text(json.dumps(dict(argv=argv,exit=result.returncode),indent=2)+'\n')
    result.check_returncode()
    if b'aborted' in result.stderr.lower():
        raise RuntimeError(f'{case} transient aborted')
    data=np.loadtxt(out/'trace.dat',skiprows=1,ndmin=2)
    if data.shape[0]<200 or data[-1,0]<.07999 or not np.isfinite(data).all():
        raise RuntimeError(f'{case} incomplete nonfinite transient')
    return data


# Time after source loss/request = 1 s. Boolean inputs are stimuli at real circuit boundaries.
LIFECYCLE={
    'held-fresh':{}, 'fresh-esp-absent':{'esp_lost':True}, 'source-recovery':{'recover':2.5,'esp_lost':True},
    'unheld':{'unheld':True}, 'main-healthy-esp-absent':{'esp_lost':True,'keep_main':True,'done':None},
    'stale-boot':{'stale_boot':True},'stale-done':{'stale_done':True,'keep_main':True,'manual':True},
    'no-completion':{'done':None,'keep_main':True,'manual':True},'aged-timeout':{'aged':True,'done':None},
    'fresh-full-timeout':{'done':None},'aged-five-seconds':{'aged':True,'done':5},
    'corner-five-seconds':{'aged':True,'corner':True,'done':5},
    'never-ready':{'admission_corner':True},'rebound':{'aged':True,'done':None,'recover':10,'ripple':.025},
    'held-request-on-recovery':{'done':1,'recover':3},'gpio40':{'keep_main':True,'off_req':True},
    'stale-then-fresh':{'stale_done':True,'done_low':1.5,'done':2},
    'slow-source-warning':{'done':5,'aged':True,'delay':.20},
    'capgd-only':{'aged':True,'weak_admission':True,'done':5},
    'gpio1-low':{'keep_main':True,'done':None,'disable_interface':(1,2)},
    'por-config-missing':{'no_config':True},'rail-dips-at-done':{'done':1,'false_pg':True,'keep_main':True,'manual':True},
}


def lifecycle(case,dt=.005):
    cfg=LIFECYCLE[case]
    s=settings()
    c=12.6 if cfg.get('aged') else s['fresh_c']
    eta=.75
    r=(.034 if cfg.get('aged') else .017)+s['bank_shunt']+.025
    start_v=s['ready']
    ready_v=s['ready']
    cut=s['cut']
    if cfg.get('corner'):
        start_v=ready_v=s['ready_lo']
        cut=4.22
    if cfg.get('admission_corner'):
        ready_v,start_v=s['ready_hi'],s['charge_lo']
    if cfg.get('weak_admission'):
        start_v=ready_v=.92*s['charge']
    v=start_v
    on=pending=armed=old_done=old_boot=False
    converter=False
    started=0
    status='never-started'
    since=None
    loss_load=loss_conv=loss_r=0.
    output=[]
    def bank_current(load_w,cap_v):
        input_w=load_w/eta
        return 2*input_w/(cap_v+sqrt(max(0,cap_v*cap_v-4*r*input_w)))

    for i in range(round(13/dt)+1):
        t=i*dt
        normal_main=cfg.get('keep_main') or t<1 or t>=cfg.get('recover',99)
        boot=t>=(0 if cfg.get('stale_boot') else .25)
        esp=not (cfg.get('esp_lost') and t>=1)
        ready=t>=.15 and normal_main and esp and v>=ready_v-1e-9 and not cfg.get('no_config')
        gate_low=cfg.get('disable_interface')
        gpio1=esp and not (gate_low and gate_low[0]<=t<gate_low[1])
        main_ok=bool(normal_main or t<1+cfg.get('delay',0))
        demand=(6 if on else 0)+.030
        current=bank_current(demand,v) if converter and not normal_main else 0.
        ripple=cfg.get('ripple',0)*sin(tau*7*t) if not normal_main else 0.
        terminal=v-current*r+ripple
        tripped=bool(not normal_main and converter and terminal<cut)
        if normal_main:
            converter=True
        elif tripped:
            converter=False
        elif not converter and terminal>=s['restart']:
            converter=True
        held=bool(converter and (normal_main or not cfg.get('unheld')))
        if boot and not old_boot and ready and held and esp:
            on=True
            started+=1
            status='still-on'
        old_boot=boot
        if on and not held:
            status='lost-control' if cfg.get('unheld') else 'undervoltage'
            on=False
        if on and not pending and (not main_ok or (t>=1 and (cfg.get('manual') or cfg.get('off_req')))):
            pending=True
            since=t
        done=bool(cfg.get('stale_done'))
        if 'done_low' in cfg and t>=1+cfg['done_low']:
            done=False
        dt_done=cfg.get('done',2)
        if dt_done is not None and t>=1+dt_done:done=True
        pg_valid=not(cfg.get('false_pg') and 1.98<t<2.1)
        pg=on and pg_valid
        if pending and pg and not done:armed=True
        if not pg:armed=False
        clean=bool(on and pending and pg and armed and done and not old_done)
        old_done=done
        timeout=bool(pending and t-since>=s['deadline'])
        if on and (clean or timeout):
            on=False
            status='clean' if clean else 'timeout'
        if not on:
            armed=pending=False
        # Record the settled digital state at t and the capacitor state/energy
        # accumulated over [0,t). Transition causes are separate, instantaneous columns.
        pg=on and pg_valid
        out_w=(6 if on else 0)+.030
        ia=bank_current(out_w,v) if converter and not normal_main else 0.
        bank_terminal=v-ia*r
        output.append(dict(time_s=t,main_present=int(bool(normal_main)),esp_present=int(esp),boot=int(boot),
                           converter=int(converter),held_control=int(held),ready=int(bool(ready)),pi_on=int(on),
                           pending=int(pending),pi_if_enable=int(gpio1),data_oe=int(gpio1 and pg and not pending),
                           shutdown_low=int(on and pending),rail_good=int(pg),done=int(done),armed=int(armed),
                           event_clean=int(clean),event_timeout=int(timeout),event_uvlo=int(tripped),
                           event_uvlo_input_v=terminal if tripped else None,cap_v=v,bank_terminal_v=bank_terminal,
                           input_v=7.4 if normal_main else bank_terminal+ripple,bank_current_a=ia,
                           cutoff_v=cut,restart_v=s['restart'],load_j=loss_load,capacitor_loss_j=loss_r))
        if i < round(13/dt) and ia:
            # Forward Euler: use start-of-interval current for the next interval [t,t+dt).
            inp_w=out_w/eta
            v-=ia*dt/c
            loss_load+=out_w*dt
            loss_conv+=(inp_w-out_w)*dt
            loss_r+=ia*ia*r*dt
    delta=.5*c*(start_v**2-v*v)
    return dict(end=status,boot_edges=started,capacitance_f=c,start_v=start_v,ready_v=ready_v,cutoff_v=cut,
                load_j=loss_load,conversion_loss_j=loss_conv,series_loss_j=loss_r,capacitor_delta_j=delta,
                energy_error_j=abs(delta-loss_load-loss_conv-loss_r),esr_plus_path_ohm=r,deadline_s=s['deadline']),output


def qualifications():
    s=settings()
    out={}
    for name,sys,bank,config,permit in [('ltc-empty-healthy',7.4,0,True,True),('ltc-low-bias',4.25,0,True,True),
                                       ('ltc-no-differential',4.95,4.85,True,True),('ltc-manager-por',7.4,0,False,True),
                                       ('ltc-bank-alone',0,4.86,True,True)]:
        # Bench bias allowance for internal LDO headroom is a declared assumption, not a guaranteed transfer.
        driver=min(5,max(0,sys-.25))
        qualifies=bool(sys>=4.5 and driver>=4.45 and driver>=4.35 and sys-bank>=.225 and config and permit)
        out[name]=dict(qualified=qualifies,sys_v=sys,bank_v=bank,assumed_intvcc_v=driver,charge_side_only=True)
    out['bq33100-cold']=dict(qualified=s['charge']>=5.5,bank_v=s['charge'],worst_required_v=5.5)
    for name,jp in [('reset-open-link',False),('reset-retained-link',True)]:
        out[name]=dict(charge_enabled=jp,permit_high=True,register_charge_limit_a=1.0,bench_target_a=.37,installed_authorized=False)
    for name,hot,cold,bias in [('hot-wire-open',False,True,True),('cold-wire-open',True,False,True),
                                 ('sensor-unplugged',False,False,False),('sensor-bias-lost',True,True,False)]:
        out[name]=dict(permitted=bool(hot and cold and bias),gpi_telemetry_in_range=True)
    out['return-open']=dict(detection='unsupported',reason='Biased remote outputs can float or return through protection structures.')
    out['output-short-high']=dict(detection='unsupported',reason='High can mask a trip; output driver contention is outside the simplified switch model.')
    out['original-stop-contact']=dict(qualified=False,voltage_v=3.3,current_a=.00033,reason='Below microload minimum; original standard contact also inappropriate.')
    return out
