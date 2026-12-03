"""Deterministic host model of local authority over a switched Pi task branch.

All timings/powers are assumptions. This is not firmware or a qualified switch,
watchdog, braking or shutdown-reserve circuit. C owns the one shared pack ledger,
whole-board sleep/active loads and actual capacitor transient qualification.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
import math


@dataclass(frozen=True)
class Policy:
    boot_s: float = 30.
    work_s: float = 30.
    shutdown_s: float = 5.
    boot_w: float = 6.
    work_w: float = 4.
    shutdown_w: float = 6.
    compute_efficiency: float = .85
    storage_to_bus_efficiency: float = .92
    switch_loss_wh: float = .002
    energy_margin: float = 1.25
    # Synthetic fixture default only: C must pass its calculated 48h Wh reserve.
    control_reserve_wh: float = .2
    # Non-Pi active board draw is supplied by C, without adding a second battery.
    session_other_w: float = 0.
    boot_timeout_s: float = 45.
    shutdown_timeout_s: float = 15.
    heartbeat_timeout_s: float = 10.
    cooldown_s: float = 300.
    max_boot_attempts: int = 3
    clock_error_s: float = 1.

    def __post_init__(self):
        if any(not isinstance(v, (float, int)) or not math.isfinite(v) or v < 0
               for v in asdict(self).values()):
            raise ValueError('Policy values must be finite and nonnegative')
        if not (0 < self.compute_efficiency <= 1 and 0 < self.storage_to_bus_efficiency <= 1):
            raise ValueError('Efficiencies must be in (0,1]')
        if (self.boot_timeout_s < self.boot_s or self.shutdown_timeout_s < self.shutdown_s
                or self.work_s <= 0 or self.energy_margin < 1 or self.max_boot_attempts < 1):
            raise ValueError('Positive work, bounded nominal phases, margin>=1 and attempts>=1 required')


@dataclass(frozen=True)
class Request:
    request_id: str
    requested_at_s: float
    expires_at_s: float
    source: str = 'local'
    purpose: str = 'bounded_observation'
    received_at_s: float | None = None

    def __post_init__(self):
        if (not self.request_id or self.source not in ('local', 'cloud') or
                not math.isfinite(self.requested_at_s) or not math.isfinite(self.expires_at_s)
                or self.expires_at_s <= self.requested_at_s or
                (self.received_at_s is not None and not math.isfinite(self.received_at_s))):
            raise ValueError('Request requires an ID, valid source and finite ordered lifetime')


@dataclass(frozen=True)
class Decision:
    accepted: bool
    reason: str
    state: str = 'off'
    required_storage_wh: float = 0.
    estimated_wait_s: float | None = None
    request_id: str | None = None

    def __bool__(self):
        return self.accepted


def nominal_session_energy_wh(policy: Policy | None = None, *, work_s: float | None = None,
                              efficiency: float | None = None) -> float:
    """Pi branch bus Wh: boot+inclusive camera/process/upload+shutdown+switch.

    No extra camera or Wi-Fi watts are added to the inclusive compute allocation.
    This excludes non-Pi board draw and storage discharge loss; C accounts them.
    """
    p = policy or Policy()
    work = p.work_s if work_s is None else work_s
    eta = p.compute_efficiency if efficiency is None else efficiency
    if not math.isfinite(work) or work < 0 or not 0 < eta <= 1:
        raise ValueError('Finite nonnegative work and valid conversion efficiency required')
    return (p.boot_w*p.boot_s+p.work_w*work+p.shutdown_w*p.shutdown_s)/3600/eta+p.switch_loss_wh


def required_storage_wh(policy: Policy) -> float:
    """Actual shared-pack Wh needed, including a bounded fault and control reserve.

    Admission reserves boot through boot timeout, all useful work, and shutdown
    through timeout, plus specified non-Pi board draw throughout that interval.
    Solar/recharge predictions never count as energy already stored.
    """
    p = policy
    seconds = p.boot_timeout_s+p.work_s+p.shutdown_timeout_s
    bus = ((p.boot_w*p.boot_timeout_s+p.work_w*p.work_s+p.shutdown_w*p.shutdown_timeout_s)
           /p.compute_efficiency+p.session_other_w*seconds)/3600+p.switch_loss_wh
    return p.control_reserve_wh+p.energy_margin*bus/p.storage_to_bus_efficiency


def energy_admission(available_wh: float, policy: Policy, reserve_qualified: bool = True,
                     inhibit: bool = False) -> Decision:
    """Single local A/C admission contract; available_wh is actual pack storage Wh.

    reserve_qualified is an externally supplied model qualification, not evidence
    of a physical capacitor. C must retain stage015 transient failure/inhibition.
    """
    if not math.isfinite(available_wh) or available_wh < 0:
        raise ValueError('Available shared-pack energy must be finite and nonnegative')
    required = required_storage_wh(policy)
    reason = ('local_inhibit' if inhibit else 'reserve_unqualified' if not reserve_qualified
              else 'insufficient_energy' if available_wh+1e-12 < required else 'energy_admitted')
    return Decision(reason == 'energy_admitted', reason, required_storage_wh=required)


def motor_permission(*, local_ready: bool, gnss_fresh: bool, observations_fresh: bool,
                     drive_capable: bool, local_inhibit: bool = False) -> bool:
    """No cloud or Pi packet can grant raw actuator authority."""
    return bool(local_ready and gnss_fresh and observations_fresh and drive_capable and not local_inhibit)


def poll_cloud(now_s: float, requests: list[Request], *, last_poll_s: float,
               connected: bool, poll_period_s: float = 300., latency_s: float = 30.,
               radio_awake_s: float = 2., reconnect_s: float = 5.,
               awake_board_w: float = .916/.85, sleep_board_w: float = .03/.85) -> dict:
    """Timer-woken radio poll, not instantaneous wake from an unpowered radio.

    Incremental energy replaces the sleeping controller for the returned active
    duration. C must add it once alongside its baseline sleep draw (or integrate
    actual awake power for that interval, but never both). Failed polls still
    pay reconnection time. Latency eligibility uses source issue time; replies
    become usable only at this poll. Local scheduled requests need no link.
    """
    values = [now_s, last_poll_s, poll_period_s, latency_s, radio_awake_s,
              reconnect_s, awake_board_w, sleep_board_w]
    if not all(math.isfinite(v) for v in values) or min(values[2:]) < 0 or poll_period_s <= 0:
        raise ValueError('Finite poll timing and nonnegative powers required')
    due = now_s-last_poll_s >= poll_period_s
    active = radio_awake_s+(0 if connected else reconnect_s) if due else 0.
    delivered = [replace(r, received_at_s=now_s) for r in requests
                 if due and connected and r.source == 'cloud'
                 and r.requested_at_s+latency_s <= now_s < r.expires_at_s]
    return dict(requests=delivered, polled=due, radio_awake_s=active,
                reconnect_s=reconnect_s if due and not connected else 0.,
                incremental_energy_wh=max(0., awake_board_w-sleep_board_w)*active/3600,
                next_poll_s=(now_s if due else last_poll_s)+poll_period_s)


class Supervisor:
    """One task at a time. All transitions and forced cuts remain in a raw log.

    advance takes actual external signals; READY/heartbeat/shutdown completion
    are separate. None switch feedback means the declared ideal-switch model,
    not measured isolation. Missing acknowledgement never means clean shutdown.
    """
    def __init__(self, policy: Policy | None = None):
        self.policy = policy or Policy()
        self.state = 'off'
        self.power_on = False
        self.active_request: Request | None = None
        self.attempts: dict[str, int] = {}
        self.completed_ids: set[str] = set()
        self.seen_requests: dict[str, dict] = {}
        self.consecutive_failures = 0
        self.cooldown_until_s = 0.
        self.entered_s = self.last_heartbeat_s = 0.
        self.last_now_s = -math.inf
        self.last_observation_s: float | None = None
        self.last_session_success = False
        self.work_succeeded = False
        self.session_fault: str | None = None
        self.log: list[dict] = []

    def _event(self, now, event, **extra):
        self.log.append(dict(t_s=now, state=self.state, event=event,
                             request_id=self.active_request.request_id if self.active_request else None,
                             **extra))

    def _decision(self, accepted, reason, now, request=None, wait=None):
        self._event(now, reason, accepted=accepted,
                    incoming_request_id=request.request_id if request else None)
        return Decision(accepted, reason, self.state, required_storage_wh(self.policy), wait,
                        request.request_id if request else None)

    def request(self, request: Request, now_s: float, available_wh: float, *,
                reserve_qualified: bool = True, inhibit: bool = False,
                expected_recharge_w: float = 0.) -> Decision:
        p = self.policy
        identity = {k:v for k,v in asdict(request).items() if k != 'received_at_s'}
        reason = None
        if request.requested_at_s > now_s+p.clock_error_s:
            reason = 'future_request'
        elif now_s >= request.expires_at_s:
            reason = 'stale_request'
        elif request.source == 'cloud' and (request.received_at_s is None
                or request.received_at_s > now_s or request.received_at_s < request.requested_at_s):
            reason = 'cloud_not_polled'
        elif request.request_id in self.seen_requests and self.seen_requests[request.request_id] != identity:
            reason = 'conflicting_request'
        elif request.request_id in self.completed_ids:
            reason = 'duplicate_request'
        elif self.state not in ('off', 'isolated'):
            reason = ('duplicate_request' if self.active_request and
                      self.active_request.request_id == request.request_id else 'busy_conflict')
        elif self.attempts.get(request.request_id, 0) >= p.max_boot_attempts or self.consecutive_failures >= p.max_boot_attempts:
            reason = 'retry_limit'
        elif now_s < self.cooldown_until_s:
            reason = 'cooldown'
        if reason:
            return self._decision(False, reason, now_s, request)
        admission = energy_admission(available_wh, p, reserve_qualified, inhibit)
        if not admission:
            wait = ((admission.required_storage_wh-available_wh)*3600/expected_recharge_w
                    if expected_recharge_w > 0 and admission.reason == 'insufficient_energy' else None)
            return self._decision(False, admission.reason, now_s, request, wait)
        self.active_request = request
        self.seen_requests[request.request_id] = identity
        self.state, self.entered_s = 'requested', now_s
        self.last_session_success = self.work_succeeded = False
        self.session_fault = None
        self._event(now_s, 'requested')
        return self._decision(True, 'admitted', now_s, request)

    def _shutdown(self, now_s, fault=None):
        if fault:
            self.session_fault = fault
            self.work_succeeded = False
            self._event(now_s, fault)
        self.state, self.entered_s = 'shutdown', now_s
        self._event(now_s, 'shutdown_requested')

    def _isolate(self, now_s, clean, switch_on_feedback):
        self.power_on = switch_on_feedback is True
        self.last_session_success = bool(clean and self.work_succeeded and not self.session_fault)
        if switch_on_feedback is True:
            self.state = 'fault'
            self.last_session_success = False
            self._event(now_s, 'switch_stuck_on')
        else:
            self.state = 'isolated'
            self._event(now_s, 'power_isolated', clean_shutdown=clean,
                        switch_feedback_assumed=switch_on_feedback is None)
        if self.last_session_success:
            self.completed_ids.add(self.active_request.request_id)
            self.consecutive_failures = 0
            self.last_observation_s = now_s
        else:
            self.consecutive_failures += 1
        self.cooldown_until_s = now_s+self.policy.cooldown_s
        self.entered_s = now_s

    def advance(self, now_s: float, *, available_wh: float | None = None,
                ready: bool = False, heartbeat: bool = False,
                work_complete: bool = False, shutdown_ack: bool = False,
                switch_on_feedback: bool | None = None, inhibit: bool = False) -> str:
        p = self.policy
        if not math.isfinite(now_s) or now_s < self.last_now_s:
            raise ValueError('Supervisor time must be finite and monotonic')
        self.last_now_s = now_s
        elapsed = now_s-self.entered_s
        if self.state in ('booting', 'ready', 'working'):
            shutdown_storage = p.shutdown_w*p.shutdown_timeout_s/3600/p.compute_efficiency/p.storage_to_bus_efficiency
            if inhibit or (available_wh is not None and available_wh < p.control_reserve_wh+shutdown_storage):
                self._shutdown(now_s, 'local_inhibit' if inhibit else 'energy_abort')
                return self.state
        if self.state == 'requested':
            admission = energy_admission(available_wh if available_wh is not None else 0., p, inhibit=inhibit)
            if not admission or now_s >= self.active_request.expires_at_s:
                self.state, self.entered_s = 'isolated', now_s
                self._event(now_s, 'admission_revoked_before_boot', reason=admission.reason)
                return self.state
            self.state, self.entered_s = 'booting', now_s
            self.power_on = True
            self.attempts[self.active_request.request_id] = self.attempts.get(self.active_request.request_id, 0)+1
            self._event(now_s, 'power_enabled_booting')
        elif self.state == 'booting':
            if ready and elapsed >= p.boot_s and elapsed <= p.boot_timeout_s:
                self.state, self.entered_s = 'ready', now_s
                self.last_heartbeat_s = now_s
                self._event(now_s, 'application_ready')
            elif elapsed >= p.boot_timeout_s:
                self._shutdown(now_s, 'boot_timeout')
            elif ready or shutdown_ack:
                self._event(now_s, 'startup_signal_ignored')
        elif self.state == 'ready':
            if now_s-self.last_heartbeat_s > p.heartbeat_timeout_s:
                self._shutdown(now_s, 'heartbeat_timeout')
                return self.state
            self.state, self.entered_s = 'working', now_s
            self.last_heartbeat_s = now_s
            self._event(now_s, 'bounded_work_started')
        elif self.state == 'working':
            if now_s-self.last_heartbeat_s > p.heartbeat_timeout_s:
                self._shutdown(now_s, 'heartbeat_timeout')
            elif elapsed >= p.work_s:
                self.work_succeeded = bool(work_complete)
                self._shutdown(now_s, None if work_complete else 'work_timeout')
            elif work_complete:
                self._event(now_s, 'early_completion_ignored')
            if heartbeat and self.state == 'working':
                self.last_heartbeat_s = now_s
        elif self.state == 'shutdown':
            if shutdown_ack and elapsed >= p.shutdown_s and elapsed <= p.shutdown_timeout_s:
                self._event(now_s, 'shutdown_acknowledged')
                self._isolate(now_s, True, switch_on_feedback)
            elif elapsed >= p.shutdown_timeout_s:
                self.session_fault = self.session_fault or 'shutdown_timeout'
                self._event(now_s, 'forced_cut_shutdown_timeout')
                self._isolate(now_s, False, switch_on_feedback)
        return self.state

    def reset(self, now_s: float, *, switch_on_feedback: bool):
        """A controller reset with a live Pi requires shutdown, never presumed OFF."""
        self.power_on = switch_on_feedback
        self.work_succeeded = self.last_session_success = False
        self.session_fault = 'controller_reset'
        self.state = 'shutdown' if switch_on_feedback else 'isolated'
        self.entered_s = now_s
        self.last_now_s = now_s
        self._event(now_s, 'controller_reset_live_pi' if switch_on_feedback else 'controller_reset_isolated')

    def snapshot(self) -> dict:
        """JSON-compatible persistent state for nights/restarts; no battery copy."""
        return dict(policy=asdict(self.policy), state=self.state, power_on=self.power_on,
                    active_request=asdict(self.active_request) if self.active_request else None,
                    attempts=dict(self.attempts), completed_ids=sorted(self.completed_ids),
                    seen_requests={k:dict(v) for k,v in self.seen_requests.items()},
                    consecutive_failures=self.consecutive_failures, cooldown_until_s=self.cooldown_until_s,
                    entered_s=self.entered_s, last_heartbeat_s=self.last_heartbeat_s,
                    last_now_s=self.last_now_s if math.isfinite(self.last_now_s) else None,
                    last_observation_s=self.last_observation_s,
                    last_session_success=self.last_session_success, work_succeeded=self.work_succeeded,
                    session_fault=self.session_fault, log=list(self.log))

    @classmethod
    def from_snapshot(cls, snapshot: dict) -> 'Supervisor':
        result = cls(Policy(**snapshot['policy']))
        for name, value in snapshot.items():
            if name != 'policy':
                setattr(result, name, value)
        result.active_request = Request(**snapshot['active_request']) if snapshot['active_request'] else None
        result.completed_ids = set(snapshot['completed_ids'])
        result.last_now_s = snapshot['last_now_s'] if snapshot['last_now_s'] is not None else -math.inf
        return result



def due_requests(now_s: float, *, daylight: bool, last_periodic_request_s: float,
                 last_observation_s: float | None, last_plan_s: float | None,
                 progress: dict | None = None, period_s: float = 1800.,
                 observation_max_age_s: float = 1800., plan_max_age_s: float = 1800.,
                 deadline_s: float = 1800.) -> list[Request]:
    """Local deterministic fallback triggers; admission still controls every wake.

    Periodic IDs identify a fixed daylight schedule slot. Freshness requests use
    the timestamp of the stale datum; repeated evaluation therefore preserves ID
    and lifetime instead of extending an old cloud/local request indefinitely.
    Local motion diagnosis is never generated for known traction/torque failures.
    """
    if min(period_s, observation_max_age_s, plan_max_age_s, deadline_s) <= 0:
        raise ValueError('Request periods, age bounds and deadline must be positive')
    causes = []
    slot_start = math.floor(now_s/period_s)*period_s
    if daylight and now_s-last_periodic_request_s >= period_s:
        causes.append(('periodic_observation', slot_start))
    for purpose, stamp, maximum in [('stale_observation',last_observation_s,observation_max_age_s),
                                     ('stale_plan',last_plan_s,plan_max_age_s)]:
        if stamp is None or now_s-stamp >= maximum:
            causes.append((purpose, slot_start if stamp is None else stamp+maximum))
    if progress and progress.get('wake_recommended') and progress.get('status') == 'insufficient_progress':
        causes.append(('progress_diagnosis', slot_start))
    return [Request(f'{purpose}:{issued:.6f}',issued,issued+deadline_s,purpose=purpose)
            for purpose, issued in causes if now_s < issued+deadline_s]


def classify_progress(samples: list[dict], *, window_s: float = 60., min_progress_m: float = .5,
                      gnss_max_age_s: float = 5.) -> dict:
    """Classify signed route progress against the sum of endpoint error bounds.

    Samples use t_s, position_m, uncertainty_m, gnss_age_s and commanded. Optional
    waiting/stall/slip/propulsion_sufficient are local drive-state evidence. A Pi
    request is recommended only for unexplained insufficient progress, never as
    a proposed remedy for known mechanics or lost/stale positioning.
    """
    if not samples:
        return dict(status='insufficient_history', wake_recommended=False)
    last = samples[-1]
    if last.get('waiting') or not last.get('commanded', False):
        status = 'intentional_wait'
    elif last.get('stall') or last.get('slip'):
        status = 'stall_slip'
    elif last.get('propulsion_sufficient') is False:
        status = 'insufficient_propulsion'
    elif last.get('gnss_age_s', math.inf) > gnss_max_age_s:
        status = 'stale_gnss'
    else:
        eligible = [r for r in samples if r['t_s'] <= last['t_s']-window_s]
        if not eligible:
            return dict(status='insufficient_history', wake_recommended=False)
        first = eligible[-1]
        if first.get('gnss_age_s', math.inf) > gnss_max_age_s:
            return dict(status='stale_gnss', wake_recommended=False)
        delta = last['position_m']-first['position_m']
        uncertainty = first['uncertainty_m']+last['uncertainty_m']
        if uncertainty < 0 or not all(math.isfinite(x) for x in [delta, uncertainty]):
            raise ValueError('Position and uncertainty must be finite with nonnegative error')
        if delta+uncertainty < -min_progress_m:
            status = 'rollback'
        elif delta-uncertainty >= min_progress_m:
            status = 'progressing'
        elif delta+uncertainty < min_progress_m:
            status = 'insufficient_progress'
        else:
            status = 'uncertain'
        return dict(status=status, wake_recommended=status == 'insufficient_progress',
                    displacement_m=delta, uncertainty_bound_m=uncertainty,
                    window_s=last['t_s']-first['t_s'])
    return dict(status=status, wake_recommended=False)


def run_fault_suite(policy: Policy | None = None) -> list[dict]:
    """Retain deterministic synthetic inputs/logs for stage039's recorder.

    This pure function writes no results. The integration owner freezes source,
    invokes it into a new experiment directory, and pins runtime/hash evidence.
    Contract success is not successful useful work or physical acceptance.
    """
    p = policy or Policy()
    available = required_storage_wh(p)+1
    work_end = p.boot_s+p.work_s
    normal = [(0., {}), (p.boot_s, {'ready':True,'heartbeat':True}),
              (p.boot_s, {'heartbeat':True})]
    pulse = p.heartbeat_timeout_s/2
    if pulse <= 0:
        raise ValueError('Fault suite requires positive heartbeat timeout')
    tick = p.boot_s+pulse
    while tick < work_end:
        normal.append((tick, {'heartbeat':True}))
        tick += pulse
    normal.append((work_end, {'heartbeat':True,'work_complete':True}))
    inputs = {
        'normal': normal+[(work_end+p.shutdown_s, {'shutdown_ack':True})],
        'boot_never_ready': [(0.,{}),(p.boot_timeout_s,{}),
                             (p.boot_timeout_s+p.shutdown_timeout_s,{})],
        'missing_heartbeat': normal[:3]+[(p.boot_s+p.heartbeat_timeout_s+1,{}),
                             (p.boot_s+p.heartbeat_timeout_s+1+p.shutdown_timeout_s,{})],
        'hung_shutdown': normal+[(work_end+p.shutdown_timeout_s,{})],
        'stuck_switch': normal+[(work_end+p.shutdown_s,
                                 {'shutdown_ack':True,'switch_on_feedback':True})],
        'startup_signal_glitch': [(0.,{}),(min(1.,p.boot_s/2),
                                          {'ready':True,'shutdown_ack':True})],
        'protection_inhibit': normal[:3]+[(p.boot_s+1,{'inhibit':True}),
                                          (p.boot_s+1+p.shutdown_s,{'shutdown_ack':True})],
        'energy_loss': normal[:3]+[(p.boot_s+1,{'available_wh':p.control_reserve_wh}),
                                   (p.boot_s+1+p.shutdown_s,{'shutdown_ack':True})],
    }
    records = []
    def record(name, machine, expected, decision=None, signals=None):
        records.append(dict(case=name, expected_state=expected, state=machine.state,
            contract_met=machine.state == expected,
            useful_task_completed=machine.last_session_success,
            decision=asdict(decision) if decision is not None else None,
            inputs=signals or [], log=machine.log,
            scope='Synthetic local-supervisor host contract; no physical acceptance'))
    for name, signals in inputs.items():
        machine = Supervisor(p)
        machine.request(Request(name,0.,1800.),0.,available)
        for now, flags in signals:
            machine.advance(now, **({'available_wh':available}|flags))
        expected = 'booting' if name == 'startup_signal_glitch' else 'fault' if name == 'stuck_switch' else 'isolated'
        record(name,machine,expected,signals=signals)
    for name, request, now, flags in [
        ('stale_cloud',Request('old',0.,1.,source='cloud',received_at_s=0.),2.,{}),
        ('unpolled_cloud',Request('unpolled',0.,1800.,source='cloud'),0.,{}),
        ('low_energy',Request('low',0.,1800.),0.,{'available_wh':0.}),
        ('reserve_unqualified',Request('reserve',0.,1800.),0.,{'reserve_qualified':False}),
    ]:
        machine=Supervisor(p)
        decision=machine.request(request,now,**({'available_wh':available}|flags))
        record(name,machine,'off',decision)
    machine=Supervisor(p);machine.reset(0.,switch_on_feedback=True)
    record('controller_reset_live_pi',machine,'shutdown')
    return records
