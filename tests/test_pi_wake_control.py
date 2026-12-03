"""Host-only lifecycle, admission, freshness and progress fault contracts."""
import importlib
import unittest


class SupervisorTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(importlib.util.find_spec('experiments.pi_wake_control'),
                             'Pi supervision model not implemented')
        self.m=importlib.import_module('experiments.pi_wake_control')
        self.p=self.m.Policy();self.s=self.m.Supervisor(self.p)
    def req(self,ident='task',now=0,**kw):return self.m.Request(ident,now,now+1800,**kw)
    def boot(self):
        self.assertTrue(self.s.request(self.req(),0,2).accepted)
        self.s.advance(0,available_wh=2)
        self.assertEqual(self.s.state,'booting')
        self.s.advance(30,ready=True,heartbeat=True,available_wh=2)
        self.assertEqual(self.s.state,'ready')
        self.s.advance(30,heartbeat=True,available_wh=2)
        self.assertEqual(self.s.state,'working')
    def test_nominal_energy_counts_phases_and_conversion_once(self):
        self.assertAlmostEqual(self.m.nominal_session_energy_wh(),(6*30+4*30+6*5)/3600/.85+.002)
    def test_admission_protects_actual_reserve_and_bounded_fault_budget(self):
        needed=self.m.required_storage_wh(self.p)
        out=self.s.request(self.req(),0,needed-1e-8,expected_recharge_w=1)
        self.assertFalse(out.accepted);self.assertIn('insufficient_energy',out.reason)
        self.assertGreater(out.estimated_wait_s,0);self.assertEqual(self.s.state,'off')
        self.assertTrue(self.s.request(self.req(),0,needed).accepted)
    def test_normal_lifecycle_ack_precedes_clean_isolation(self):
        self.boot();self.s.advance(40,heartbeat=True,available_wh=2);self.s.advance(50,heartbeat=True,available_wh=2);self.s.advance(60,heartbeat=True,work_complete=True,available_wh=2)
        self.assertEqual(self.s.state,'shutdown')
        self.s.advance(65,shutdown_ack=True,available_wh=2)
        self.assertEqual(self.s.state,'isolated');self.assertTrue(self.s.last_session_success)
        events=[r['event'] for r in self.s.log]
        self.assertLess(events.index('shutdown_acknowledged'),events.index('power_isolated'))
        self.assertFalse(self.s.power_on)
    def test_startup_glitches_cannot_bypass_boot(self):
        self.s.request(self.req(),0,2);self.s.advance(0,available_wh=2)
        self.s.advance(1,ready=True,shutdown_ack=True,available_wh=2)
        self.assertEqual(self.s.state,'booting');self.assertFalse(self.s.last_session_success)
    def test_missing_heartbeat_and_hung_shutdown_remain_faults(self):
        self.boot();self.s.advance(41,available_wh=2)
        self.assertEqual(self.s.state,'shutdown');self.s.advance(57,available_wh=2)
        self.assertEqual(self.s.state,'isolated');self.assertFalse(self.s.last_session_success)
        self.assertIn('forced_cut_shutdown_timeout',[r['event'] for r in self.s.log])
    def test_boot_failures_enforce_cooldown_and_three_attempt_limit(self):
        req=self.req()
        for i in range(3):
            now=i*400;self.assertTrue(self.s.request(req,now,2).accepted)
            self.s.advance(now,available_wh=2);self.s.advance(now+46,available_wh=2)
            self.assertEqual(self.s.state,'shutdown');self.s.advance(now+62,available_wh=2)
            self.assertEqual(self.s.state,'isolated')
            if i<2:self.assertEqual(self.s.request(req,now+63,2).reason,'cooldown')
        self.assertEqual(self.s.request(req,1300,2).reason,'retry_limit')
    def test_stale_duplicate_conflicting_future_requests_rejected(self):
        self.assertEqual(self.s.request(self.m.Request('old',0,1),2,2).reason,'stale_request')
        self.assertEqual(self.s.request(self.req(now=10),0,2).reason,'future_request')
        req=self.req();self.s.request(req,0,2)
        self.assertEqual(self.s.request(req,1,2).reason,'duplicate_request')
        self.assertEqual(self.s.request(self.req('other'),1,2).reason,'busy_conflict')
    def test_cloud_poll_latency_cost_and_local_energy_gate(self):
        req=self.m.Request('cloud',0,1800,source='cloud')
        self.assertEqual(self.s.request(req,0,2).reason,'cloud_not_polled')
        early=self.m.poll_cloud(10,[req],last_poll_s=0,connected=True)
        self.assertEqual(early['requests'],[])
        polled=self.m.poll_cloud(300,[req],last_poll_s=0,connected=True)
        self.assertEqual(len(polled['requests']),1)
        self.assertGreater(polled['radio_awake_s'],0)
        self.assertGreater(polled['incremental_energy_wh'],0)
        self.assertFalse(self.s.request(polled['requests'][0],300,.01).accepted)
        offline=self.m.poll_cloud(600,[req],last_poll_s=300,connected=False)
        self.assertEqual(offline['requests'],[]);self.assertGreater(offline['reconnect_s'],0)
    def test_local_fallback_needs_no_cloud(self):
        self.assertTrue(self.s.request(self.req(source='local'),0,2).accepted)
    def test_local_inhibit_overrides_ongoing_work_and_motor(self):
        self.assertEqual(self.s.request(self.req(),0,2,inhibit=True).reason,'local_inhibit')
        self.boot();self.s.advance(35,heartbeat=True,inhibit=True,available_wh=2)
        self.assertEqual(self.s.state,'shutdown');self.assertFalse(self.s.last_session_success)
        self.assertFalse(self.m.motor_permission(local_ready=True,gnss_fresh=True,
                         observations_fresh=True,drive_capable=True,local_inhibit=True))
    def test_energy_loss_aborts_before_protected_reserve(self):
        self.boot();self.s.advance(35,heartbeat=True,available_wh=self.p.control_reserve_wh)
        self.assertEqual(self.s.state,'shutdown')
        self.assertIn('energy_abort',[r['event'] for r in self.s.log])
    def test_stuck_switch_and_controller_reset_remain_faults(self):
        self.boot();self.s.advance(40,heartbeat=True,available_wh=2);self.s.advance(50,heartbeat=True,available_wh=2);self.s.advance(60,heartbeat=True,work_complete=True,available_wh=2)
        self.s.advance(65,shutdown_ack=True,switch_on_feedback=True,available_wh=2)
        self.assertEqual(self.s.state,'fault');self.assertFalse(self.s.last_session_success)
        self.assertTrue(self.s.power_on)
        other=self.m.Supervisor(self.p);other.reset(0,switch_on_feedback=True)
        self.assertEqual(other.state,'shutdown');self.assertFalse(other.last_session_success)
    def test_snapshot_preserves_retry_cooldown_and_request(self):
        self.s.request(self.req(),0,2);self.s.advance(0,available_wh=2)
        restored=self.m.Supervisor.from_snapshot(self.s.snapshot())
        self.assertEqual(restored.state,self.s.state);self.assertEqual(restored.attempts,self.s.attempts)
        self.assertEqual(restored.active_request,self.s.active_request);self.assertEqual(restored.log,self.s.log)
    def test_local_recheck_blocks_boot_after_admission_conditions_change(self):
        self.s.request(self.req(),0,2)
        self.s.advance(1,inhibit=True,available_wh=2)
        self.assertFalse(self.s.power_on);self.assertEqual(self.s.state,'isolated')
        other=self.m.Supervisor(self.p);other.request(self.req(),0,2)
        other.advance(1,available_wh=0)
        self.assertFalse(other.power_on);self.assertEqual(other.state,'isolated')
    def test_late_heartbeat_cannot_hide_an_elapsed_deadline(self):
        self.boot();self.s.advance(41,heartbeat=True,available_wh=2)
        self.assertEqual(self.s.state,'shutdown')
    def test_ready_state_cannot_extend_heartbeat_deadline(self):
        self.s.request(self.req(),0,2);self.s.advance(0,available_wh=2)
        self.s.advance(30,ready=True,heartbeat=True,available_wh=2)
        self.s.advance(41,available_wh=2)
        self.assertEqual(self.s.state,'shutdown')
    def test_conflicting_id_payload_and_completed_duplicate_rejected(self):
        req=self.req();self.s.request(req,0,2);self.s.advance(0,available_wh=2)
        self.s.advance(46,available_wh=2);self.s.advance(62,available_wh=2)
        changed=self.m.Request('task',0,1800,purpose='other')
        self.assertEqual(self.s.request(changed,400,2).reason,'conflicting_request')
        self.s=self.m.Supervisor(self.p);self.boot()
        self.s.advance(40,heartbeat=True,available_wh=2)
        self.s.advance(50,heartbeat=True,available_wh=2)
        self.s.advance(60,heartbeat=True,work_complete=True,available_wh=2)
        self.s.advance(65,shutdown_ack=True,available_wh=2)
        self.assertEqual(self.s.request(req,400,2).reason,'duplicate_request')
    def test_request_causes_are_bounded_and_mechanics_do_not_trigger_wake(self):
        causes=self.m.due_requests(1800,daylight=True,last_periodic_request_s=0,
            last_observation_s=0,last_plan_s=0,progress={'status':'insufficient_progress','wake_recommended':True})
        self.assertEqual({r.purpose for r in causes},{'periodic_observation','stale_observation','stale_plan','progress_diagnosis'})
        none=self.m.due_requests(1800,daylight=False,last_periodic_request_s=0,
            last_observation_s=1800,last_plan_s=1800,progress={'status':'stall_slip','wake_recommended':False})
        self.assertEqual(none,[])
    def test_shared_admission_matches_supervisor_and_retains_reserve_inhibit(self):
        policy=self.m.Policy(control_reserve_wh=3.2,session_other_w=1.2)
        for available in [0,3.2,3.4,4,8]:
            pure=self.m.energy_admission(available,policy)
            machine=self.m.Supervisor(policy)
            self.assertEqual(bool(pure),machine.request(self.req(),0,available).accepted)
        self.assertFalse(self.m.energy_admission(8,policy,reserve_qualified=False))
    def test_fault_suite_retains_raw_logs_without_hardware_claim(self):
        records=self.m.run_fault_suite()
        self.assertGreaterEqual(len(records),10)
        self.assertTrue(all(r['contract_met'] for r in records))
        self.assertTrue(all(r['log'] for r in records))
        normal=next(r for r in records if r['case']=='normal')
        self.assertTrue(normal['useful_task_completed'])
        for row in records:
            if row['case']!='normal':self.assertFalse(row['useful_task_completed'])
    def test_work_without_completion_is_not_successful(self):
        self.boot();self.s.advance(40,heartbeat=True,available_wh=2);self.s.advance(50,heartbeat=True,available_wh=2);self.s.advance(60,heartbeat=True,available_wh=2)
        self.assertEqual(self.s.state,'shutdown');self.s.advance(65,shutdown_ack=True,available_wh=2)
        self.assertFalse(self.s.last_session_success)


class ProgressTests(unittest.TestCase):
    def test_waiting_stale_uncertain_rollback_mechanical_and_progress_distinct(self):
        m=importlib.import_module('experiments.pi_wake_control')
        cases=[({'waiting':True},'intentional_wait'),({'gnss_age_s':20},'stale_gnss'),
               ({'uncertainty_m':2},'uncertain'),({'position_m':-2},'rollback'),
               ({'stall':True},'stall_slip'),({'propulsion_sufficient':False},'insufficient_propulsion'),
               ({'position_m':2},'progressing'),({},'insufficient_progress')]
        for updates,status in cases:
            samples=[dict(t_s=0,position_m=0,uncertainty_m=.1,gnss_age_s=0,commanded=True),
                     dict(t_s=60,position_m=0,uncertainty_m=.1,gnss_age_s=0,commanded=True)]
            samples[-1].update(updates)
            with self.subTest(status=status):
                out=m.classify_progress(samples);self.assertEqual(out['status'],status)
                self.assertEqual(out['wake_recommended'],status=='insufficient_progress')

if __name__=='__main__':unittest.main()
