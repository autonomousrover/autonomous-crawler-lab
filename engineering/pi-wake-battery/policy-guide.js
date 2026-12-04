/* Explain captured scheduling rules; never advance a mission or change results. */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.PiPolicyGuide = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';
  const labels = {
    fixed_soc: 'Run until low battery: 70% → 20%',
    bounded: 'Short jobs, then power off',
    forecast: 'Short jobs + sunshine forecast',
    service_first: 'Short jobs; driving waits for tasks'
  };
  const fmt = (n, d=2) => Number.isFinite(n) ? n.toFixed(d) : 'unknown';
  const minutes = s => `${fmt(s/60,0)} minutes`;
  function describe(item) {
    const p=item.policy_parameters, s=item.summary || {}, policy=item.policy;
    if (!p || !labels[policy]) return {available:false,label:labels[policy]||policy,on:'Captured policy inputs are unavailable for this record.',off:'Read the pinned producing configuration; no thresholds are inferred.'};
    const capacity=s.usable_wh, reserve=s.control_reserve_wh;
    const other=(p.controller_awake_rail_w+p.carrier_active_rail_w)/p.aon_efficiency+p.esc_idle_bus_w;
    const seconds=p.boot_timeout_s+p.work_s+p.shutdown_timeout_s;
    const bus=((p.pi_boot_rail_w*p.boot_timeout_s+p.pi_run_rail_w*p.work_s+p.pi_shutdown_rail_w*p.shutdown_timeout_s)/p.compute_efficiency+other*seconds)/3600+p.switch_loss_wh;
    const taskAllowance=p.admission_margin*bus/p.eta_discharge;
    const wake=policy==='fixed_soc' ? capacity*p.restart_soc : reserve+taskAllowance;
    const percent=100*wake/capacity, duration=p.boot_s+p.work_s+p.shutdown_s;
    const common='A daylight observation request must be pending, the shutdown backup must qualify, and parking must not have failed.';
    let on,off,delay,motor;
    if(policy==='fixed_soc') {
      on=`${common} Turn on at ${fmt(100*p.restart_soc,0)}% of this pack’s modeled usable capacity (${fmt(wake,3)} Wh).`;
      off=`Keep the Pi awake between jobs. Request shutdown when the active Pi reaches ${fmt(100*p.stop_soc,0)}% (${fmt(capacity*p.stop_soc,3)} Wh) or night begins; normal shutdown takes ${fmt(p.shutdown_s,0)} seconds before power isolation. This is not continuous power throughout the journey.`;
      delay=`Observation requests arrive every ${minutes(p.task_interval_s)} of daylight. After a low-energy shutdown, wait for daylight, a pending request and ${fmt(100*p.restart_soc,0)}% charge again. This comparator uses percentage thresholds instead of the fixed ${fmt(reserve,3)} Wh control-reserve admission rule.`;
      motor='Driving may proceed while the Pi is running, or while it is off if the last observation is still fresh and motor energy is available. Pi off and rover stopped are separate states.';
    } else {
      on=`${common} Actual stored battery energy must be at least ${fmt(wake,3)} Wh (${fmt(percent,1)}% of this pack): ${fmt(reserve,3)} Wh for control/recovery + ${fmt(taskAllowance,3)} Wh for the task and shutdown allowance.`;
      off=`Shut down after the ${fmt(p.work_s,0)}-second useful job, then isolate Pi power. A normal session is ${fmt(p.boot_s,0)} s boot → ${fmt(p.work_s,0)} s work → ${fmt(p.shutdown_s,0)} s shutdown (${fmt(duration,0)} s total). It does not stay on until the battery reaches 20%.`;
      delay=`Requests arrive every ${minutes(p.task_interval_s)} of daylight; this does not guarantee a boot every ${minutes(p.task_interval_s)}. A request waits if energy or the backup is insufficient, the cooldown of ${minutes(p.cooldown_s)} is active, or daylight ends. An unserved request misses its deadline after ${minutes(p.task_deadline_s)}.`;
      motor=policy==='service_first' ? 'Pause driving while a task is waiting, including while energy accumulates for its boot. Resume only when the task is handled and the normal energy, daylight and fresh-observation rules allow motion.' : 'Driving can spend available energy between Pi jobs, even while a task is waiting for enough boot energy. That competition can delay useful work. Motion pauses during the short Pi session.';
      if(policy==='forecast') {
        on+=` Also require the model’s solar-surplus forecast for the next ${fmt(p.forecast_h,0)} hours to reach ${fmt(p.forecast_min_wh,2)} Wh. Future harvest is not counted as energy already stored.`;
        delay+=' A weak forecast can defer an otherwise funded task.';
      }
    }
    return {available:true,label:labels[policy],on,off,delay,motor,wake_wh:wake,wake_soc:percent,stop_wh:policy==='fixed_soc'?capacity*p.stop_soc:null,
      continuous_power:false,session_s:duration,task_allowance_wh:taskAllowance,reserve_wh:reserve,
      pending_task_motor_pause:policy==='service_first',forecast_h:policy==='forecast'?p.forecast_h:null,
      forecast_min_wh:policy==='forecast'?p.forecast_min_wh:null,wake_reachable:capacity>=wake,
      capacity_note:capacity>=wake ? `A fully charged modeled pack can reach this Pi wake threshold. This alone does not establish enough range or reliable task service.` : `This modeled pack cannot reach the ${fmt(wake,3)} Wh wake threshold even when full (${fmt(capacity,3)} Wh usable). Changing the timer cannot overcome that energy rule.`};
  }
  return {labels,label:policy=>labels[policy]||String(policy).replace(/_/g,' '),describe};
});
