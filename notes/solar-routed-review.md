# Independent routed-clearance and motion review — 2026-12-02

The review covers completed CAD stage `solar-routed-clearance-028` and motion stage `solar-routed-dynamics-029`. It reads the actual frozen source, outputs and native exports; it does not rerun either registered study or change original outcomes.

## Result

No blocking discrepancy was found between the declared modeled gates and the recorded results. Stage 028 clears all six represented hard/keepout checks after explicit routing and passage repairs. Stage 029 retains111 passes and309 failures out of420, with no numerical execution errors or geometry-invalid cases. These are uncalibrated model results, not physical installation, driving capability, braking, battery charging or branch-impact acceptance.

## Stage 028: passages, collisions and mass

Producing source: `cd66ba550a02d31703a8947cefb9b8f8503d8df4`. All302 output hashes/byte counts and22 committed inputs match. Manifest SHA-256: `8daeb2a2b4ea4976878683cdc83f2954cad1965fabe83cd4491e9f64cde93d15`.

Passages target copied printed parts only, after all printed additions. They cannot cut supplier panels, electronics or carbon tubes. Source/protocol dimensions bound every roof gland, tray channel, P126 rail arch, rear-mount window and coax hole. Removed volumes are recorded sequentially and their sum reconciles exactly with the mass reduction. The native source, previous failure reports and all151 inventory rows remain unchanged.

All six ledgers preserve151 input rows plus22 native material parts (173 rows). Native STEP volume/COM checks reproduce the reported material accounting. Nominal/high/low totals, weighted CG and cuboid/parallel-axis SI tensors independently agree; maximum tensor discrepancy is2.60e−18 kg·m². The P126 cases remove5.692477 g of printed material; P105 removes5.387677 g. Nominal100 mm/folded payloads are796.260689 g P126 and909.824241 g P105; the50 mm controls are795.381043 and908.944596 g. The glider is separate.

There is no blanket cable ignore. An independent AABB enumeration finds exactly every recorded candidate pair:35/35/43 for the P126100/50/folded poses and34/34/42 for P105. Every cable/part pair is checked, including shared-owner pairs. Exceptions are pair-specific, bounded connector/junction volumes. Maximum recorded positive overlap outside those volumes is zero. Exported-STEP booleans independently reproduce zero intersection for the former FPC/base, coax/bracket, P126 lead/support and P105 extension/tray failures.

Factory/extension budgets remain249.35+0 mm for P126 and95+200 mm for P105, with internal-junction allowances retained separately. CSI500 mm and coax200 mm remain unchanged; camera FPC joins have matched tangents. Row-total electronics/cable masses remain unchanged. The P126 service loop is approximately0.413 turn, so it must not be described as a full coil. All printed cut geometry remains a proposal: seal, reinforcement, strain relief, connector ratings, bending/twist and between-pose fatigue are unvalidated. The repair was informed by disclosed pre-freeze tests of all six known failures; it is not blind confirmatory validation.

## Stage 029: scientific readiness and actual traces

Producing source: `89ddf12f46a0d05b6c38e38ee10bd1313553050c`; committed result snapshot `8bd0ac97dd452be9d1249516aef95590d5153730`. All427 output hashes,339 committed inputs,420 compressed/uncompressed trace hashes and126420 raw rows pass independent audit. Manifest SHA-256: `de1ea1445f612cf44c1223275157c7e0a5e48ef9676d5f500248d0c389dc7e48`.

|Group|Cases|Modeled passes|Retained failures|
|---|---:|---:|---:|
|Grade, including12 unladen controls|156|39|117|
|Obstacle|96|47|49|
|Combined grade and obstacle|96|0|96|
|Cross-slope|72|25|47|
|Total|420|111|309|

All301 rows per trace include the initial state and end at6 s. Quaternions are normalized, recorded chassis/wheel poses are finite, and torque is zero after the4 s driven period. Independent final forward distance, ground-XY displacement, coast rollback and all-wheel obstacle bounds reproduce summary metrics within1.78e−15 m; classifications reproduce all111 passes. Integrator peak tilt summaries bound sampled peak tilts. Fatal warning counts are zero.

The CAD manifest, exact source closure, mass/CG/full tensor handoffs and separate collision boxes are checked before motion. Missing/false/nonboolean CAD clearance declarations or a nonpositive continuous-stroke wheel bound prevent total model PASS. The full25-point spring grid covers every wheel/part pair; subtracting half grid spacing gives a2.500000 mm minimum continuous wheel-gap lower bound. Worst compiled mass, CG, payload tensor and assembly tensor errors are respectively2.22e−16 kg,4.16e−17 m,3.64e−17 kg·m² and2.15e−16 kg·m².

Three focused native regression tests and all16 synthetic scientific/replay tests passed without executing another registered six-case CAD build or420-case motion run:

```sh
/private/tmp/solar-cad-venv/bin/python -m unittest tests.test_solar_revision_clearance.CableRepairRegressionTests.test_passages_cut_only_printed_parts_after_added_geometry tests.test_solar_revision_clearance.CableRepairRegressionTests.test_bounded_terminal_does_not_hide_remote_wire_interference tests.test_solar_revision_clearance.CableRepairRegressionTests.test_retained_023_fpc_crossbar_failure_is_reproduced_then_repaired
/private/tmp/crawler-execution-venv/bin/python -m unittest tests.test_solar_revision_dynamics
```

Only grade has unladen controls; mass, CG, inertia and geometry are coupled. Drift and rollback are final-displacement metrics, not peak excursion. The six-second schedule includes four seconds of velocity control and two of zero torque, with no active brake. Soil, drive torque, chassis parameters, power sag, mast flex and actual mounts remain uncalibrated. The native mesh viewer replays direct recorded poses; the virtual lens viewpoint is not camera imagery or calibrated visibility evidence.

## Preservation and publication

The failed six-case023 study remains immutable and must retain its failed-fit interpretation. Unexecuted024 is superseded, not an executed experiment. The026 energy ledger is independent of motion mass and does not gain physical calibration from these runs. The old023 viewer must remain pinned to `cd66ba550a02d31703a8947cefb9b8f8503d8df4`, because the current viewer defaults to028.

Canonical023/026/028/029 actual screenshots were visually inspected, and their separate source/time/tool metadata is retained under `results/visual-captures-solar-revision-20261202/`. Screenshots supplement native exports, plots and raw traces; they do not establish a physical vehicle. The integration owner must retain all failures, complete source/manual links, and run the combined publication validators.

<details><summary>Complete reproducible read-only CAD audit</summary>

Run from the FAST lab root:

```sh
/private/tmp/solar-cad-venv/bin/python - <<'PY'
from pathlib import Path
import json,hashlib,subprocess,collections,itertools,math
import numpy as np
import build123d as b
ROOT=Path.cwd();OUT=ROOT/'results/solar-routed-clearance';OLD=ROOT/'results/solar-service-revision'
FROZEN='cd66ba550a02d31703a8947cefb9b8f8503d8df4'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
m=json.loads((OUT/'run-manifest.json').read_text())
assert m['source_snapshot']['commit']==FROZEN
for r in m['outputs']:
 p=OUT/r['path'];assert p.stat().st_size==r['bytes'] and sha(p)==r['sha256'],r['path']
for r in m['source_snapshot']['inputs']:
 p=ROOT/r['path'];assert sha(p)==r['sha256']
 assert p.read_bytes()==subprocess.check_output(['git','show',FROZEN+':'+r['path']],cwd=ROOT)
summary=json.loads((OUT/'summary.json').read_text());assert len(summary['cases'])==6
inventory=json.loads((ROOT/'configs/solar/revision-inventory.json').read_text())['components'];ids={x['id']:x for x in inventory}
proto=json.loads((ROOT/'configs/solar/clearance-cad-protocol.json').read_text())
assert set(c['case_id']for c in summary['cases'])==set(proto['case_ids'])
CABLES={'camera-cable','gnss-coax','pv-factory-lead','pv-extension-harness'}
def bounds(s):
 bb=s.bounding_box();return np.array(list(bb.min)),np.array(list(bb.max))
def center(s):return np.array(list(s.center(b.CenterOf.MASS)))
answer=[];max_tensor_error=0.;max_native_volume_error=0.;max_native_center_error=0.;max_outside=0.
for r in summary['cases']:
 ident=r['case_id'];path=OUT/ident;old=json.loads((OLD/ident/'report.json').read_text())
 assert r==json.loads((path/'report.json').read_text())
 assert r['hard_envelope_pass']is True and r['represented_keepouts_pass']is True
 assert r['all_native_shapes_valid']is True and r['full_installation_pass']is False
 rows=json.loads((path/'component-ledger.json').read_text());inputs=[x for x in rows if x['origin']=='frozen_inventory_row_total'];native=[x for x in rows if x['origin']=='native_material_volume']
 assert len(rows)==173 and len(inputs)==151 and len(native)==22
 for x in inputs:assert all(x[k]==v for k,v in ids[x['id']].items())
 assert {x['id']for x in inputs}==set(ids)
 entries=r['mass_properties']['entries'];before={x['name']:x for x in old['mass_properties']['entries']}
 assert len(entries)==45 and {x['name']for x in entries}==set(before)
 removed=sum(x['removed_mass_g']for x in r['passage_cuts']);assert abs(removed-r['printed_mass_removed_g'])<1e-10
 for label,key in [('nominal','mass_g'),('conservative','mass_high_g'),('low','mass_low_g')]:
  w=np.array([x[key]for x in entries]);p=np.array([x['com_mm']for x in entries]);size=np.array([x['size_mm']for x in entries])/1000
  total=w.sum();cg=(w[:,None]*p).sum(axis=0)/total;d=(p-cg)/1000;kg=w/1000
  I=np.eye(3)*np.sum(kg*np.sum(d*d,axis=1))-np.einsum('n,ni,nj->ij',kg,d,d)
  I+=np.diag(np.sum(kg[:,None]*(np.sum(size*size,axis=1)[:,None]-size*size)/12,axis=0))
  mp=r['mass_properties'];assert abs(total-mp[label+'_mass_g'])<1e-8 and np.max(abs(cg-mp[label+'_com_mm']))<1e-9
  error=float(np.max(abs(I-mp[label+'_inertia_kg_m2'])));max_tensor_error=max(max_tensor_error,error);assert error<1e-14
  assert abs(old['mass_properties'][label+'_mass_g']-total-removed)<1e-5
 for e in entries:
  if e.get('material')!='PETG':
   assert all(e[k]==before[e['name']][k]for k in ['mass_g','mass_low_g','mass_high_g'])
 assert abs(sum(x['counted_payload_nominal_g']for x in rows)-r['mass_properties']['nominal_mass_g'])<1e-8
 assembly=b.import_step(path/'assembly.step');o={x.label:x for x in assembly.children}
 for e in entries:
  if 'material'not in e:continue
  s=b.import_step(path/(e['name']+'.step'));ve=abs(s.volume-e['volume_mm3']);ce=float(np.max(abs(center(s)-e['com_mm'])))
  assert ve<1e-4 and ce<1e-4
  max_native_volume_error=max(max_native_volume_error,ve);max_native_center_error=max(max_native_center_error,ce)
  density=1.27 if e['material']=='PETG'else 1.6
  assert abs(s.volume*density/1000-e['mass_g'])<1e-6
 # Every sequential passage begins/ends at the recorded native material volumes.
 for name in {x['printed_part']for x in r['passage_cuts']}:
  cuts=[x for x in r['passage_cuts']if x['printed_part']==name]
  assert abs(cuts[0]['before_volume_mm3']-before[name]['volume_mm3'])<1e-4
  assert abs(cuts[-1]['after_volume_mm3']-o[name].volume)<1e-4
  for a,c in zip(cuts,cuts[1:]):assert abs(a['after_volume_mm3']-c['before_volume_mm3'])<1e-6
  assert all(x['removed_volume_mm3']>=0 and x['after_volume_mm3']>0 for x in cuts)
 # Reconstruct the complete cable/part AABB candidate set independently.
 expected=set()
 for a,c in itertools.combinations(o,2):
  if not({a,c}&CABLES):continue
  alo,ahi=bounds(o[a]);clo,chi=bounds(o[c]);overlap=np.minimum(ahi,chi)-np.maximum(alo,clo)
  if np.min(overlap)>1e-7:expected.add(frozenset((a,c)))
 checks=[x for x in r['component_pair_checks']+r['printed_material_checks']if 'outside_termination_region_mm3'in x]
 assert {frozenset((x['a'],x['b']))for x in checks}==expected
 assert all(x['pass']and x['outside_termination_region_mm3']<1e-6 for x in checks)
 max_outside=max(max_outside,max(x['outside_termination_region_mm3']for x in checks))
 assert all(x['pass']for x in r['component_pair_checks']+r['printed_material_checks']+r['keepout_checks'])
 # Length and row-total preservation; no post hoc cable shortening.
 pv=r['routes']['pv'];oldpv=old['routes']['pv']
 assert pv['factory_external_length_mm']==oldpv['factory_external_length_mm'] and pv['extension_length_mm']==oldpv['extension_length_mm']
 assert abs(pv['realized_length_mm']-pv['factory_external_length_mm']-pv['extension_length_mm'])<1e-6
 assert abs(r['routes']['camera_csi']['realized_length_mm']-500)<1e-6 and r['routes']['camera_csi']['g1_join_tangents_match']
 assert abs(r['routes']['gnss_coax']['realized_length_mm']-200)<1e-6
 assert all(x['endpoint_continuity_pass']for x in r['routes'].values())
 assert sum(x['mass_g']for x in entries if 'ANT1'in x.get('inventory_ids',[]))==10.6
 assert sum(x['mass_g']for x in entries if 'CBL_CSI'in x.get('inventory_ids',[]))==5
 payload=json.loads((path/'payload-for-physics.json').read_text());assert payload['hard_envelope_pass']is True and payload['represented_keepouts_pass']is True
 assert payload['nominal_payload_kg']==r['mass_properties']['nominal_mass_g']/1000
 assert payload['nominal_inertia_kg_m2']==r['mass_properties']['nominal_inertia_kg_m2']
 # Representative prior collisions, independently intersected after STEP export.
 pair_checks=[]
 if 'camera100-upright'in ident:
  pairs=[('base','camera-cable'),('gnss-stalk-bracket','gnss-coax')]
  pairs+=[('panel-support-2','pv-factory-lead')]if 'P126'in ident else[('tray','pv-extension-harness')]
  for a,c in pairs:
   v=0.
   for sa in o[a].solids():
    for sc in o[c].solids():
     common=sa&sc
     if common is not None:v+=max(0,float(common.volume))
   assert v<1e-6,(ident,a,c,v);pair_checks.append({'a':a,'b':c,'intersection_mm3':v})
 answer.append({'case':ident,'mass_g':r['mass_properties']['nominal_mass_g'],'high_g':r['mass_properties']['conservative_mass_g'],'removed_g':removed,'passage_records':len(r['passage_cuts']),'cable_pair_candidates':len(expected),'native_pair_checks':pair_checks})
 print('case checked',ident,flush=True)
print(json.dumps({'manifest_sha256':sha(OUT/'run-manifest.json'),'source':FROZEN,'outputs':len(m['outputs']),'inputs':len(m['source_snapshot']['inputs']),'max_tensor_error_kg_m2':max_tensor_error,'max_native_volume_error_mm3':max_native_volume_error,'max_native_center_error_mm':max_native_center_error,'max_outside_terminal_region_mm3':max_outside,'cases':answer},indent=2))

PY
```

</details>

<details><summary>Complete reproducible read-only motion audit</summary>

```sh
/private/tmp/crawler-execution-venv/bin/python - <<'PY'
from pathlib import Path
import json,gzip,hashlib,subprocess,collections,math
import numpy as np
ROOT=Path.cwd();OUT=ROOT/'results/solar-routed-dynamics'
m=json.loads((OUT/'run-manifest.json').read_text());assert m['source_commit']=='89ddf12f46a0d05b6c38e38ee10bd1313553050c'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for a in m['outputs']:
 p=OUT/a['path'];assert p.stat().st_size==a['bytes']and sha(p)==a['sha256']
tree={}
for line in subprocess.check_output(['git','ls-tree','-rz',m['source_commit']]).split(b'\0'):
 if line:
  info,p=line.split(b'\t',1);tree[p.decode()]=info.split()[2].decode()
for name,h in m['inputs'].items():
 p=ROOT/name;raw=p.read_bytes();assert hashlib.sha256(raw).hexdigest()==h
 assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==tree[name],name
s=json.loads((OUT/'summary.json').read_text());cases=json.loads((OUT/'case-inventory.json').read_text());pre=json.loads((OUT/'wheel-clearance-preflight.json').read_text());payloads=json.loads((OUT/'payloads.json').read_text())
p=json.loads((ROOT/'configs/solar/routed-dynamics-protocol.json').read_text());a=p['acceptance']
assert len(s)==len(cases)==m['case_count']==420 and len({x['config']['name']for x in s})==420
assert collections.Counter(x['config']['group']for x in s)=={'grade':156,'obstacle':96,'combined':96,'cross_slope':72}
for ident,q in pre.items():
 assert q['wheel_clearance_valid']is True and len(q['pairs'])==4*len(payloads[ident]['collision_boxes'])
 for pair in q['pairs']:
  assert len(pair['stroke_gaps'])==25
  assert abs(min(x['signed_gap_m']for x in pair['stroke_gaps'])-q['half_sample_spacing_m']-pair['continuous_gap_lower_bound_m'])<1e-12
 assert min(x['continuous_gap_lower_bound_m']for x in q['pairs'])==q['continuous_stroke_gap_lower_bound_m']>0
def rotation(q):
 w,x,y,z=q
 return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
traces={x['case_name']:x for x in m['traces']};assert len(traces)==420
count=0;rows_total=0;max_metric_error=0.;groups=collections.defaultdict(lambda:dict(cases=0,passes=0))
for r,case in zip(s,cases):
 assert r['config']==case and not r.get('execution_error') and r['finite']and r['numerically_valid']
 assert not any(r['numerical_warnings'].values())
 for key,limit in [('mass_error_kg',1e-9),('cg_error_m',1e-9),('payload_tensor_error_kg_m2',1e-10),('assembly_tensor_error_kg_m2',1e-10)]:assert r[key]<=limit
 t=traces[case['name']];data=(OUT/t['path']).read_bytes();assert hashlib.sha256(data).hexdigest()==t['sha256']and data[4:8]==b'\0'*4
 raw=gzip.decompress(data);assert len(raw)==t['uncompressed_bytes']and hashlib.sha256(raw).hexdigest()==t['uncompressed_sha256']
 rows=json.loads(raw);assert len(rows)==301;rows_total+=len(rows)
 time=np.array([x['t_s']for x in rows]);assert time[0]==0 and abs(time[-1]-6)<1e-9 and np.max(abs(np.diff(time)-.02))<1e-9
 pos=np.array([x['position_m']for x in rows]);quat=np.array([x['quaternion_wxyz']for x in rows]);wpos=np.array([[w['position_m']for w in x['wheel_poses']]for x in rows]);wquat=np.array([[w['quaternion_wxyz']for w in x['wheel_poses']]for x in rows])
 assert np.isfinite(pos).all()and np.isfinite(quat).all()and np.isfinite(wpos).all()and np.isfinite(wquat).all()
 assert np.max(abs(np.linalg.norm(quat,axis=-1)-1))<1e-8 and np.max(abs(np.linalg.norm(wquat,axis=-1)-1))<1e-8
 ground=rotation(r['terrain_quaternion_wxyz']);delta=pos[-1]-pos[0];distance=float(delta@ground[:,0]);drift=float(np.linalg.norm(delta@ground[:,:2]));at4=np.argmin(abs(time-4));rollback=float((pos[at4]-pos[-1])@ground[:,0])
 err=max(abs(distance-r['distance_m']),abs(drift-r['ground_xy_drift_m']),abs(rollback-r['coast_rollback_m']));max_metric_error=max(max_metric_error,err);assert err<1e-9
 assert r['peak_world_tilt_deg']+1e-8>=max(x['tilt_deg']for x in rows)
 assert r['peak_ground_relative_tilt_deg']+1e-8>=max(x['relative_tilt_deg']for x in rows)
 assert r['overturned']==(r['peak_ground_relative_tilt_deg']>a['ground_relative_overturn_deg'])
 ctrl=np.array([x['torque_nm']for x in rows]);assert np.max(abs(ctrl[time>4.002]))==0
 if not case['drive']:assert np.max(abs(ctrl))==0
 clear=True
 if case['obstacle_m']:
  bounds=wpos[-1]@ground[:,0]-a['wheel_support_bound_m'];clear=bool(np.min(bounds)>=a['obstacle_downstream_m'])
  assert clear==r['all_wheel_bounds_beyond_block']and np.max(abs(bounds-r['trailing_wheel_bounds_m']))<1e-10
 motion=not r['overturned']and ((drift<a['static_ground_xy_drift_m']and r['peak_world_tilt_deg']<a['world_tilt_static_deg'])if not case['drive']else(distance>a['driven_travel_m']and rollback<a['coast_rollback_m']and clear))
 geometry=True if case['profile']=='unladen'else(payloads[case['cad_case_id']]['hard_envelope_pass']is True and payloads[case['cad_case_id']]['represented_keepouts_pass']is True and pre[case['cad_case_id']]['wheel_clearance_valid']is True)
 assert motion==r['motion_criteria_met']and geometry==r['modeled_geometry_gate_met']and bool(motion and geometry)==r['modeled_gate_met']
 assert r['physical_installation_status']=='unvalidated_real_vehicle'
 count+=r['modeled_gate_met'];groups[case['group']]['cases']+=1;groups[case['group']]['passes']+=r['modeled_gate_met']
assert count==111==m['modeled_passes']and m['execution_errors']==m['geometry_invalid_cases']==0
print(json.dumps({'manifest_sha256':sha(OUT/'run-manifest.json'),'source_commit':m['source_commit'],'outputs_verified':len(m['outputs']),'committed_inputs_verified':len(m['inputs']),'traces_verified':len(traces),'raw_rows_verified':rows_total,'modeled_passes':count,'failed_cases':len(s)-count,'execution_errors':0,'geometry_invalid_cases':0,'max_final_metric_error_m':max_metric_error,'minimum_continuous_wheel_gap_m':min(x['continuous_stroke_gap_lower_bound_m']for x in pre.values()),'max_mass_error_kg':max(x['mass_error_kg']for x in s),'max_cg_error_m':max(x['cg_error_m']for x in s),'max_payload_tensor_error_kg_m2':max(x['payload_tensor_error_kg_m2']for x in s),'max_assembly_tensor_error_kg_m2':max(x['assembly_tensor_error_kg_m2']for x in s),'groups':groups},indent=2))

PY
```

</details>

