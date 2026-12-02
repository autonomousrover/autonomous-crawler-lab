# Independent review of the full-solar dynamics experiment

Review date2026-12-02. Frozen source `a0d35e4d167bf1c2aeab27a980ca1ddd594f975a`, stage `solar-loaded-018`,332 cases in `results/solar-dynamics`. This is a read-only diagnostic of existing source, compiled initial states and recorded traces. No frozen model, protocol, raw result or summary was changed. `mj_forward` collision queries reconstruct specified configurations; they do not integrate new motion trials.

## Findings

**High: the original full-payload versus unladen comparison changes both mass and wheel-interference geometry.** All296 loaded cases initially report eight contacts between `solar_14` (`mounts-0`) and right wheels1/3; all36 unladen controls have none. Initial distances are about−1.3e-13m: numerical tangency, not material penetration. It would be incorrect to call these initially deeply intersecting bodies. However, a kinematic suspension compression sweep gives3mm floor/tire penetration at8mm compression and7mm at12mm compression, with wall/flange/component contacts as well. The floor's bottom is chassis-local z=.010m; tire tops initially reach z=.005m, leaving only5mm vertical clearance. The modeled suspension permits12mm compression. At600g base plus886.00652g P126 payload, a simple four-spring300N/m static deflection estimate is12.15mm; contact constraints change that equilibrium. The original wheel model therefore cannot freely settle through its permitted travel under the full payload. The recorded short travel cannot be attributed to mass alone. These conservative AABB collision proxies also require verification against actual printed shapes and vehicle clearance before any physical fit conclusion.

**High: seven cross-slope passes check the wrong drift axis.** `experiments/solar_dynamics.py:68` takes groundX as `uphill`, `:75` projects progress only onto that axis, and`:84` tests `abs(distance)<.05` for cross-slope cases. Their downhill motion is primarily groundY. Seven of20 reported passes exceed50mm lateral travel; the exact IDs and distances are in the diagnostic output below. Frozen labels must remain preserved. A separately registered analysis can adjudicate the ground-planeXY drift of these same traces; no integrator rerun is needed to classify recorded motion correctly. State clearly whether the criterion uses endpoint or peak drift. The seven listed cases exceed either form.

**Moderate: `obstacle_cleared` is a rear-wheel-center criterion.** At`:83`,.4625m equals obstacle center.36 + halfwidth.025 + halfwheelbase.0775. A trailing tire edge requires another30mm radius, giving.4925m in this simplified model. The separate driven gate requires>.5m and is stricter, but the standalone cleared label can be optimistic between.4625 and.4925m. Any whole-assembly clearance statement needs the relevant trailing collision geometry too. Original cases do not lie in this interval; separately inspect the new counterfactual traces.

**Low: saturation denominator includes coasting.** `:72` counts saturated actuators over3000 steps and`:85` divides by12000 actuator-steps, including1000 zero-torque coast steps. It is valid as a full6s fraction. A powered4s saturation fraction would use8000; public descriptions must name the denominator. The calculated sampled mechanical energy at`:78` is not emitted, so it cannot support an energy-coupling claim.

Mass/CG checks pass across the332 compiled initial states to floating precision; full mass is present. Full inertia tensors are provided from the CAD handoff and checked for positive principal moments/triangle validity. Their uniform-AABB approximation remains declared. There is no evidence here of a missing-payload-mass bug. The most material scientific limitations are wheel clearance and the incorrect cross-slope acceptance axis.

## Proposed next control

Preserve this study. Preregister a new full-mass counterfactual with identical base/payload mass, COM, tensor, motor, tire, suspension, terrain and initial state, changing only payload-to-wheel collision eligibility. Keep payload-to-ground/obstacle collisions enabled. This isolates the effect of interference without claiming the resulting geometry is physically buildable. A second optional raised-mount series must translate collision shapes **and** their mass COM consistently and recompute inertia about the same COM; it answers a different design question and cannot silently replace the counterfactual. A clearance gate should query the entire declared suspension/steering travel with a finite clearance tolerance (e.g.1mm), rather than interpreting1e-13m tangencies as meaningful penetration. Root owns registration and implementation; no counterfactual was executed by this reviewer.

## Exact diagnostic reproduction

Run from the lab repository with the frozen source/input files present. The command verifies source bytes from the immutable registration commit against the frozen run, then loads the original model definitions. It separately reports working files changed since that run. It verifies every preserved output hash, examines all332 initial states, scans all332 raw traces, reconstructs selected recorded states for collision-depth queries, and lists all reported cross-slope passes exceeding the lateral criterion.

```sh
/private/tmp/crawler-execution-venv/bin/python - <<'PY'
import collections, hashlib, json, platform, subprocess
from pathlib import Path
import mujoco
import numpy as np
root = Path('.')
folder = root / 'results/solar-dynamics'
manifest = json.loads((folder/'run-manifest.json').read_text())
assert manifest['source_commit'] == 'a0d35e4d167bf1c2aeab27a980ca1ddd594f975a'
changed_working_inputs = []
frozen_sources = {}
for name, expected in manifest['inputs'].items():
    raw = subprocess.check_output(['git','show',f"{manifest['source_commit']}:{name}"])
    assert hashlib.sha256(raw).hexdigest() == expected, name
    frozen_sources[name] = raw
    if hashlib.sha256((root/name).read_bytes()).hexdigest() != expected:
        changed_working_inputs.append(name)
# Imported mechanics and loaded_crawler are dependencies of this frozen model.
for name in ['experiments/mechanics.py','experiments/loaded_crawler.py']:
    assert (root/name).read_bytes() == frozen_sources[name], name
scope = dict(__file__=str((root/'experiments/solar_dynamics.py').resolve()),
             __name__='frozen_solar_dynamics_review')
exec(compile(frozen_sources['experiments/solar_dynamics.py'],'frozen_solar_dynamics.py','exec'),scope)
model_xml, static_check = scope['model_xml'], scope['static_check']
for name, expected in manifest['outputs'].items():
    assert hashlib.sha256((folder/name).read_bytes()).hexdigest() == expected, name
cases = json.loads((folder/'case-inventory.json').read_text())
payloads = json.loads((folder/'payloads.json').read_text())
summaries = json.loads((folder/'summary.json').read_text())
counts = collections.Counter()
initial_parts = collections.Counter()
initial_depths = []
errors = []
trace_part_cases = collections.Counter()
false_passes = []
representatives = []
for case, summary in zip(cases, summaries):
    assert case == summary['config']
    payload = payloads['P126' if case['panel']=='none' else case['panel']]
    model = mujoco.MjModel.from_xml_string(model_xml(case, payload))
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    check = static_check(model, data, case, payload)
    errors.append(check)
    counts['cases'] += 1
    counts['unladen' if case['panel']=='none' else 'loaded'] += 1
    wheel_hits = []
    for contact in data.contact:
        a, b = model.geom(contact.geom1).name, model.geom(contact.geom2).name
        if not (a.startswith('solar_') or b.startswith('solar_')):
            continue
        solar, other = (a,b) if a.startswith('solar_') else (b,a)
        part = payload['collision_boxes'][int(solar.split('_')[1])]['id']
        initial_parts[(part,other)] += 1
        initial_depths.append(float(contact.dist))
        if other.startswith('wheel_collision'):
            wheel_hits.append(float(contact.dist))
    counts['initial_payload_wheel_touch_cases'] += bool(wheel_hits)
    counts['initial_material_penetration_gt1um_cases'] += any(x < -1e-6 for x in wheel_hits)
    rows = json.loads((folder/'traces'/f"{case['name']}.json").read_text())
    parts = set()
    for row in rows:
        for a,b in row['contact_pairs']:
            if a.startswith('solar_') or b.startswith('solar_'):
                solar, other = (a,b) if a.startswith('solar_') else (b,a)
                if other.startswith('wheel_collision'):
                    parts.add(payload['collision_boxes'][int(solar.split('_')[1])]['id'])
    trace_part_cases.update(parts)
    if case['group']=='cross_slope':
        cross = data.geom_xmat[model.geom('ground').id].reshape(3,3)[:,1]
        # Initial chassis position is the pre-step reference; use every recorded position.
        delta = np.array([r['position_m'] for r in rows])-data.xpos[model.body('chassis').id]
        lateral = delta@cross
        if summary['modeled_gate_met'] and np.max(np.abs(lateral))>.05:
            false_passes.append(dict(case=case['name'],reported_gate=True,
                uphill_endpoint_m=summary['distance_m'],
                lateral_endpoint_m=float(lateral[-1]),lateral_peak_abs_m=float(np.max(np.abs(lateral)))))
    if case['name']=='grade_b0.6_P126_nominal_g0_mu0.6_h0_side0':
        for row in [rows[0],rows[5],rows[50],rows[199],rows[-1]]:
            data.qpos[:]=model.qpos0
            data.qpos[:3]=row['position_m'];data.qpos[3:7]=row['quaternion_wxyz']
            for i in range(4):
                data.qpos[model.jnt_qposadr[model.joint(f'axle{i}').id]]=row['wheel_angles_rad'][i]
                data.qpos[model.jnt_qposadr[model.joint(f'spring{i}').id]]=row['suspension_m'][i]
            mujoco.mj_forward(model,data)
            contacts=[]
            for contact in data.contact:
                a,b=model.geom(contact.geom1).name,model.geom(contact.geom2).name
                if not (a.startswith('solar_') or b.startswith('solar_')):continue
                solar,other=(a,b) if a.startswith('solar_') else (b,a)
                if other.startswith('wheel_collision'):
                    contacts.append(dict(part=payload['collision_boxes'][int(solar.split('_')[1])]['id'],
                                         wheel=other,distance_m=float(contact.dist)))
            representatives.append(dict(time_s=row['t_s'],suspension_m=row['suspension_m'],
                min_payload_wheel_dist_m=min((x['distance_m'] for x in contacts),default=None),
                active_parts=sorted({x['part'] for x in contacts})))
flat = next(c for c in cases if c['name']=='grade_b0.6_P126_nominal_g0_mu0.6_h0_side0')
payload=payloads['P126'];model=mujoco.MjModel.from_xml_string(model_xml(flat,payload));data=mujoco.MjData(model)
sweep=[]
for compression in [0,.001,.003,.005,.008,.012,-.012]:
    data.qpos[:]=model.qpos0
    for i in range(4):data.qpos[model.jnt_qposadr[model.joint(f'spring{i}').id]]=compression
    mujoco.mj_forward(model,data)
    minima={}
    for contact in data.contact:
        a,b=model.geom(contact.geom1).name,model.geom(contact.geom2).name
        if not (a.startswith('solar_') or b.startswith('solar_')):continue
        solar,other=(a,b) if a.startswith('solar_') else (b,a)
        if not other.startswith('wheel_collision'):continue
        part=payload['collision_boxes'][int(solar.split('_')[1])]['id']
        minima[part]=min(minima.get(part,0),float(contact.dist))
    sweep.append(dict(compression_m=compression,min_distance_by_part_m=minima))
report=dict(source_commit=manifest['source_commit'],
    runtime=dict(python=platform.python_version(),mujoco=mujoco.__version__,numpy=np.__version__),
    verified_input_hashes=len(manifest['inputs']),verified_output_hashes=len(manifest['outputs']),
    changed_working_inputs=changed_working_inputs,counts=dict(counts),initial_parts=[dict(part=k[0],other=k[1],contact_points=v) for k,v in initial_parts.items()],
    initial_contact_distance_range_m=[min(initial_depths),max(initial_depths)],
    max_mass_error_kg=max(x['mass_error_kg'] for x in errors),
    max_cg_error_m=max(x['cg_error_m'] for x in errors),
    recorded_cases_with_wheel_contact_by_part=dict(trace_part_cases),
    false_cross_slope_passes=false_passes,representative_recorded_contact_replay=representatives,
    kinematic_compression_sweep=sweep,
    original_obstacle_center_label_border_cases=sum(.4625<x.get('distance_m',0)<=.4925
        for x in summaries if x['config']['obstacle_m']))
print(json.dumps(report,indent=2))
PY
```

## Actual diagnostic output

```json
{
  "source_commit": "a0d35e4d167bf1c2aeab27a980ca1ddd594f975a",
  "runtime": {
    "python": "3.11.15",
    "mujoco": "4.0.1",
    "numpy": "2.4.6"
  },
  "verified_input_hashes": 9,
  "verified_output_hashes": 336,
  "changed_working_inputs": [
    "experiments/solar_dynamics.py",
    "tests/test_solar_dynamics.py",
    "web/solar/dynamics.html",
    "web/solar/dynamics.js"
  ],
  "counts": {
    "cases": 332,
    "unladen": 36,
    "initial_payload_wheel_touch_cases": 296,
    "initial_material_penetration_gt1um_cases": 0,
    "loaded": 296
  },
  "initial_parts": [
    {
      "part": "mounts-0",
      "other": "wheel_collision1",
      "contact_points": 1184
    },
    {
      "part": "mounts-0",
      "other": "wheel_collision3",
      "contact_points": 1184
    }
  ],
  "initial_contact_distance_range_m": [
    -1.4691506512022333e-13,
    -1.3219558249273104e-13
  ],
  "max_mass_error_kg": 2.220446049250313e-16,
  "max_cg_error_m": 2.7972416050126014e-17,
  "recorded_cases_with_wheel_contact_by_part": {
    "floor": 296,
    "mounts-0": 296,
    "mounts-1": 280,
    "wall-y1": 2,
    "flange-1": 1,
    "wall-y0": 1,
    "wall-x1": 1
  },
  "false_cross_slope_passes": [
    {
      "case": "cross_slope_b0.6_P126_nominal_g0_mu0.6_h0_side30",
      "reported_gate": true,
      "uphill_endpoint_m": -0.0022968275703892736,
      "lateral_endpoint_m": -0.21877803078621375,
      "lateral_peak_abs_m": 0.21877803078621375
    },
    {
      "case": "cross_slope_b0.6_P126_conservative_g0_mu0.6_h0_side-20",
      "reported_gate": true,
      "uphill_endpoint_m": -0.00020818970469416363,
      "lateral_endpoint_m": 0.052605598836205546,
      "lateral_peak_abs_m": 0.052605598836205546
    },
    {
      "case": "cross_slope_b0.6_P126_conservative_g0_mu0.6_h0_side30",
      "reported_gate": true,
      "uphill_endpoint_m": -0.0177845841042367,
      "lateral_endpoint_m": -0.2504753902209129,
      "lateral_peak_abs_m": 0.2504753902209129
    },
    {
      "case": "cross_slope_b0.6_P105_nominal_g0_mu0.6_h0_side-20",
      "reported_gate": true,
      "uphill_endpoint_m": -0.0006348864844214092,
      "lateral_endpoint_m": 0.05286753476734319,
      "lateral_peak_abs_m": 0.05286753476734319
    },
    {
      "case": "cross_slope_b0.6_P105_nominal_g0_mu0.6_h0_side30",
      "reported_gate": true,
      "uphill_endpoint_m": -0.011000228783351638,
      "lateral_endpoint_m": -0.26115788392639117,
      "lateral_peak_abs_m": 0.26115788392639117
    },
    {
      "case": "cross_slope_b0.6_P105_conservative_g0_mu0.6_h0_side-20",
      "reported_gate": true,
      "uphill_endpoint_m": -0.0003304015162330953,
      "lateral_endpoint_m": 0.05643707500765017,
      "lateral_peak_abs_m": 0.05643707500765017
    },
    {
      "case": "cross_slope_b0.6_P105_conservative_g0_mu0.6_h0_side30",
      "reported_gate": true,
      "uphill_endpoint_m": -0.006369807513519174,
      "lateral_endpoint_m": -0.20436994699291108,
      "lateral_peak_abs_m": 0.20436994699291108
    }
  ],
  "representative_recorded_contact_replay": [
    {
      "time_s": 0.002,
      "suspension_m": [
        0.00011471614361366598,
        4.16488637031093e-06,
        0.0001233093629628055,
        1.1379586141655168e-05
      ],
      "min_payload_wheel_dist_m": -1.468963851657025e-13,
      "active_parts": [
        "mounts-0"
      ]
    },
    {
      "time_s": 0.10200000000000008,
      "suspension_m": [
        0.00461508527665672,
        0.0003765871566393533,
        0.004903071411343858,
        0.0007574938048846377
      ],
      "min_payload_wheel_dist_m": -1.4691617810733495e-13,
      "active_parts": [
        "mounts-0",
        "mounts-1"
      ]
    },
    {
      "time_s": 1.0020000000000007,
      "suspension_m": [
        0.0036780864308701977,
        0.003675662921043684,
        0.005002771848917155,
        0.005001471405589403
      ],
      "min_payload_wheel_dist_m": -2.7718489172603595e-06,
      "active_parts": [
        "floor",
        "mounts-0",
        "mounts-1"
      ]
    },
    {
      "time_s": 3.981999999999783,
      "suspension_m": [
        0.004999233687574894,
        0.004999027413590026,
        0.005000727688990425,
        0.005000657487916073
      ],
      "min_payload_wheel_dist_m": -7.276890082525328e-07,
      "active_parts": [
        "floor",
        "mounts-0",
        "mounts-1"
      ]
    },
    {
      "time_s": 5.981999999999563,
      "suspension_m": [
        0.005002528082153752,
        0.005001919816134134,
        0.005002727791718634,
        0.005002119517942947
      ],
      "min_payload_wheel_dist_m": -2.727791736477067e-06,
      "active_parts": [
        "floor",
        "mounts-0",
        "mounts-1"
      ]
    }
  ],
  "kinematic_compression_sweep": [
    {
      "compression_m": 0,
      "min_distance_by_part_m": {
        "mounts-0": -1.4689638394571602e-13
      }
    },
    {
      "compression_m": 0.001,
      "min_distance_by_part_m": {
        "mounts-0": -1.4689638394571602e-13
      }
    },
    {
      "compression_m": 0.003,
      "min_distance_by_part_m": {
        "mounts-0": -1.4689638394571602e-13
      }
    },
    {
      "compression_m": 0.005,
      "min_distance_by_part_m": {
        "floor": -3.756177229041082e-09,
        "mounts-0": -1.4689638394571602e-13
      }
    },
    {
      "compression_m": 0.008,
      "min_distance_by_part_m": {
        "floor": -0.0030000000000489635,
        "wall-y1": -0.0009999999999608516,
        "wall-y0": -0.0010000000000489756,
        "mounts-0": -1.3220674555114442e-13
      }
    },
    {
      "compression_m": 0.012,
      "min_distance_by_part_m": {
        "floor": -0.007000000000048953,
        "wall-x1": -0.0005847511924023043,
        "wall-y1": -0.002000000000146898,
        "flange-1": -0.0016932936157846494,
        "wall-y0": -0.001999999999877586,
        "mounts-0": -1.1261824806041432e-13,
        "bms": -0.0020000000000195695,
        "wall-x0": -0.0005847511924023043,
        "flange-0": -0.0016932936157846494,
        "battery": -0.0020000000000195695
      }
    },
    {
      "compression_m": -0.012,
      "min_distance_by_part_m": {}
    }
  ],
  "original_obstacle_center_label_border_cases": 0
}
```
