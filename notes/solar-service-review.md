# Independent review of solar service CAD revision — 2026-12-02

The six-case CAD study completed before this whole-study review. Frozen source: `267ba028da29f0b46a4f6fbdc74f2adc47352d5a`; study ID `solar-service-revision-023`; result root `results/solar-service-revision/`. The review read native STEP geometry, all input and output bytes, inventory ledgers, mass properties and physics payloads. It did not rerun project cases, modify frozen source/results, change labels, stop the producing run, alter the registry or commit files.

## Findings and publication boundary

**Blocking for a clean-installation or fully resolved-routing claim:** every case retains `hard_envelope_pass=false`. Each P126 pose has 12 failed native component pairs; each P105 pose has 11. Representative exported-STEP booleans independently confirm FPC/base intersection (~8.0664 mm³), coax/stalk-bracket intersection (~8.7721 mm³ P126,6.9472 mm³ P105), P126 PV lead/support intersection (~52.3745 mm³), and P105 extension/tray intersection (~12.2595 mm³). FPC also intersects hinge/collar/corner/frame and rear-mount geometry; full failed-pair identities and volumes remain in each original `report.json`. These are modeled native intersections, not merely conservative whole-assembly bounding-box overlap. Flexible routes require a new corrective design/protocol/stage; the frozen failures must remain intact.

There is no discovered numerical blocker to publishing this study **as failed CAD evidence with correctly accounted modeled mass**, or using its explicitly approximate mass properties in the subsequent motion sensitivity. Publishing it must retain those fit failures and the unknown hardware gates. The represented keepout checks and rigid mast/panel checks pass in their limited scopes; they cannot override the failed flexible routing or `full_installation_pass=false`.

**Known limitation, not a newly validated physical property:** inertia uses uniform group AABB cuboids plus parallel-axis terms, with native printed-part centers. It is not the exact inertia tensor of the STEP assembly or measured electronics. The panel body has a separately declared datasheet-sized mass-position surrogate, including unknown junction/internal-wire mass distribution. Native density mass means the stated modeled solid volume times assumed material density, not a weighed print. The review verifies these declared algorithms and their units, not physical accuracy.

The static wheel envelope reproduces a 3 mm minimum AABB gap at the assumed raised mounting pose and three spring positions (−12/0/+12 mm). This supports that stated geometric control only; the separate continuous motion preflight and real steering/suspension/mount measurements remain necessary.

## Integrity, completeness and independent calculations

All **302** manifest output files match their recorded byte counts and SHA-256 hashes. All **11** frozen input files match both their manifest hashes and exact `git show COMMIT:PATH` bytes. Run-manifest SHA-256: `78e6b9dd3c09019e6eb77980f96851a218d80fd2d2057c85f26b70828980866f`. Recorded producing tools and independent audit environment: Python 3.11.15, build123d 0.13.0, cadquery-ocp-novtk 8.0.1.1.0; audit NumPy 2.4.6. The only runtime warning was the audit CAD dependency being unable to save an optional cache outside the writable workspace.

Each case preserves **151 input rows +22 native material rows =173 ledger rows**. All151 inventory identities, manufacturer/allocated classifications, base/excluded rows and original metadata remain. There are137 selected payload rows per case, with P105 replacing P126 once. Six base rows are retained but uncounted as payload; the base boundary explicitly excludes the one payload battery and is a600 g provisional glider allocation, not a measured RTR mass. Electronics quantities are informational; row-total masses are never multiplied a second time.

All low/nominal/high allocated group masses reconcile to their selected inventory rows, and all22 printed/CF parts occur exactly once. The native material STEP exports independently reproduce reported volumes and centers: maximum volume error `0.000002132359895767877` mm³ and maximum center error `2.4831109612932778e-8` mm. All45 mass entries reconcile to the ledger. Independent vectorized weighted-CG and SI cuboid/parallel-axis tensor calculations match all three mass scenarios; worst tensor element discrepancy is3.903127820947816e−18 kg·m². All tensors are positive definite. Physics payload mass/CG/inertia and CAD-to-chassis translation match the declared conversion.

|Case|Nominal payload g|High sensitivity payload g|Nominal CAD CG mm (X,Y,Z)|Failed pairs|
|---|---:|---:|---|---:|
|revision-P126-camera100-upright|801.953166|948.732060|95.236210, 63.610300, 51.424722|12|
|revision-P126-camera50-upright|801.073520|947.742458|95.227971, 63.625946, 50.328528|12|
|revision-P126-camera100-folded|801.953166|948.732060|96.293779, 63.610257, 50.025485|12|
|revision-P105-camera100-upright|915.211919|1072.930396|95.193400, 64.371635, 59.223442|11|
|revision-P105-camera50-upright|914.332273|1071.940795|95.183207, 64.394238, 58.242411|11|
|revision-P105-camera100-folded|915.211919|1072.930396|96.155276, 64.371332, 57.962049|11|

The payload table excludes the separately modeled glider. Low/high are sensitivity allocations, not statistical confidence intervals or manufacturer tolerances.

## User-steered geometry checks

**Panel face corrected.** Independent source import and rigid transforms locate P126 cells at Z110.4–110.5 mm beneath the upper transparent laminate surface Z112, while its junction is below at Z103.8999–108.9028. P105 cells are at Z111.0–111.02, upper laminate Z112 and junction Z104.0–109.0001. Thus the cell side faces up and the junction side faces down. P126 retains28 of34 native solids; P105 retains13 of18. Original source bytes are unchanged. STEP round-trip body volume differences are only4.81e−7 and6.49e−8 relative; the audit uses1e−6 relative tolerance and finds no geometry scaling.

**PV length and routed connection representation.** Source outer insulated-bundle axial bounds independently measure260 mm for P126 and100 mm for P105; the longer P126 wire core is not substituted for the outer-bundle budget. P126 preserves10.65 mm internal allowance plus249.35 mm rerouted external lead, no extension. P105 preserves5 mm internal allowance plus95 mm external factory lead, with a separately allocated200 mm extension. Native swept volume/cross-sectional area recovers249.350006 and294.999999 mm total routed lengths. Factory/extension solids connect within1.6e−13 mm for P105; native route pieces form connected graphs and touch the allocated input connector and charger envelope.

The PV exit is an assumed external-junction endpoint derived from source geometry, not a supplier-approved rework. Minimum distance from the cable to *panel plastic surfaces* is approximately0.303/0.305 mm; that diagnostic can reflect clearance in a cable opening and is not an electrical-contact measurement. This review does not infer an open circuit or an electrically qualified termination from that distance. The manufacturing splice, insulation, connector ratings, strain relief and real bend radius remain unvalidated.

The79/188 g manufacturer panel total is counted once, split between the allocated body and rerouted external factory lead; modeled lead mass is not a second manufacturer mass. The added8 g branch-harness/connector row is a distinct allowance, including P105's required extension.

**Light antenna and internal coax.** ANT1 is10.6 g once, replacing the old75 g magnetic antenna/3 m coax allocation. A4 g,200 mm short-pigtail allowance and2 g bulkhead allowance are separate. The native stalk is18.5 mm diameter and41.85 mm overall; it is a dimensional envelope proxy, not manufacturer-supplied antenna CAD. Its coax connects to the antenna and board proxies; the coil section bounds are within the enclosure cavity (approximately X137.4–150.6,Y81.4–94.6,Z83.4–86.46 mm). The short outside segment reaches the edge-mounted stalk. The retained bracket/coax intersection still needs routing or a real clearance feature. GPS L1-only coverage, MAX-M10S gain configuration and antenna current/gain at the existing reduced feed bias remain unresolved electrical gates.

**Camera poses and empty rear mount.** The front camera assembly center is (95,65,200) mm for100 mm above the lid and (95,65,150) mm for50 mm above the lid. The folded100 mm pose is (145,65,122), lens downward and explicitly parked. Native camera bounds reproduce the pose report. There is exactly one camera inventory row, split8/2 g into body/lens, and one empty rear mount with no second camera/lens or second CSI cable. The500 mm CSI cable is counted once at an explicit5 g allowance. Its route pieces are connected and reach the camera/Pi proxies, but their hard intersections prevent calling the route a finished installation. The rigid mast's stated2 mm panel clearance and5° sampled fixed-structure checks do not establish flexible-cable survival, detent release force, branch protection, stiffness, optics or weatherproofing.

## Old evidence and validation limits

`git diff` found no changes to the earlier solar energy/assembly/dynamics results or original energy/packaging model inputs in the reviewed comparison from `0968301dc845d7f25a7bc9d1ba5c6fefe4f0826c` to the frozen source, and no working-tree modifications to those tracked paths. Source/input hashes were rechecked against the frozen producing commit. Only this review note was written by the reviewer.

The project-level command `python3 scripts/check_research.py` was attempted but could not validate this FAST checkout because its configured documentation source checkout is absent: `Source repository checkout required: https://github.com/pwdel/autonomous-crawler-docs`. This is an environment limitation, not a passed publication gate. The integration owner must run the normal combined-project validation after recording results. No complete publication readiness, physical installation, charging, RF, structural or driving capability is claimed here.

## Complete reproducible read-only audit

Run from `/private/tmp/crawler-network-qa/autonomous-crawler-lab`. It writes no results and does not call the project-case runner:

```sh
/private/tmp/solar-cad-venv/bin/python - <<'PY'
import json,hashlib,subprocess,math,collections
from pathlib import Path
import numpy as np
import build123d as b
ROOT=Path.cwd();OUT=ROOT/'results/solar-service-revision';FROZEN='267ba028da29f0b46a4f6fbdc74f2adc47352d5a'
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
manifest=json.loads((OUT/'run-manifest.json').read_text());assert manifest['source_snapshot']['commit']==FROZEN
assert len(manifest['outputs'])==302
for row in manifest['outputs']:
 p=OUT/row['path'];assert p.stat().st_size==row['bytes'];assert digest(p)==row['sha256'],row['path']
for row in manifest['source_snapshot']['inputs']:
 p=ROOT/row['path'];assert digest(p)==row['sha256'],row['path']
 assert p.read_bytes()==subprocess.check_output(['git','show',FROZEN+':'+row['path']],cwd=ROOT),row['path']
protocol=json.loads((ROOT/'configs/solar/revision-cad-protocol.json').read_text())
inventory=json.loads((ROOT/'configs/solar/revision-inventory.json').read_text())['components']
input_by_id={x['id']:x for x in inventory};assert len(input_by_id)==151
summary=json.loads((OUT/'summary.json').read_text());assert len(summary['cases'])==6
def center(s):return np.array(list(s.center(b.CenterOf.MASS)))
def bounds(s):
 q=s.bounding_box();return np.array(list(q.min)),np.array(list(q.max))
case_results=[];native_max={'volume_error_mm3':0.,'center_error_mm':0.};mapping_checks=[]
for case in protocol['cases']:
 name=case['id'];path=OUT/name
 report=json.loads((path/'report.json').read_text());ledger=json.loads((path/'component-ledger.json').read_text())
 assert report==next(x for x in summary['cases'] if x['case_id']==name)
 inputs=[x for x in ledger if x['origin']=='frozen_inventory_row_total'];derived=[x for x in ledger if x['origin']=='native_material_volume']
 assert len(inputs)==151 and len(derived)==22 and len(ledger)==173
 assert {x['id'] for x in inputs}==set(input_by_id)
 selected=set(report['selected_payload_inventory_ids']);assert len(selected)==137
 for row in inputs:
  src=input_by_id[row['id']]
  assert all(row[k]==v for k,v in src.items()),row['id']
  assert row['counted_payload_nominal_g']==(src['mass_nominal_g'] if row['id'] in selected else 0)
  assert row['counted_payload_high_g']==(src['mass_high_g'] if row['id'] in selected else 0)
 es=report['mass_properties']['entries'];names=[x['name']for x in es];assert len(names)==len(set(names))==45
 assert {x['id']for x in derived}=={x['name']for x in es if 'material'in x}
 group_fractions=collections.defaultdict(float)
 for x in es:
  for ident in x.get('inventory_ids',[]):group_fractions[ident]+=x.get('mass_fraction_of_group',1)
 assert set(group_fractions)==selected
 group_entries=collections.defaultdict(list)
 for entry in es:
  if entry.get('inventory_ids'):group_entries[tuple(entry['inventory_ids'])].append(entry)
 for ids,entries in group_entries.items():
  for entry_key,input_key in [('mass_g','mass_nominal_g'),('mass_low_g','mass_low_g'),('mass_high_g','mass_high_g')]:
   assert abs(sum(e[entry_key]for e in entries)-sum(input_by_id[i][input_key]for i in ids))<1e-8,(ids,entry_key)
 errs={}
 for label,key in [('nominal','mass_g'),('conservative','mass_high_g'),('low','mass_low_g')]:
  masses=np.array([x[key]for x in es]);pos=np.array([x['com_mm']for x in es]);size=np.array([x['size_mm']for x in es])/1000
  total=masses.sum();cg=(masses[:,None]*pos).sum(axis=0)/total;d=(pos-cg)/1000;m=masses/1000
  tensor=np.eye(3)*np.sum(m*np.sum(d*d,axis=1))-np.einsum('n,ni,nj->ij',m,d,d)
  tensor+=np.diag(np.sum(m[:,None]*(np.sum(size*size,axis=1)[:,None]-size*size)/12,axis=0))
  old=report['mass_properties'];assert abs(total-old[label+'_mass_g'])<1e-9;assert np.max(abs(cg-old[label+'_com_mm']))<1e-9
  assert np.max(abs(tensor-old[label+'_inertia_kg_m2']))<1e-14
  assert np.linalg.eigvalsh(tensor).min()>0
  errs[label]=float(np.max(abs(tensor-old[label+'_inertia_kg_m2'])))
 assert abs(sum(x['counted_payload_nominal_g']for x in ledger)-report['mass_properties']['nominal_mass_g'])<1e-8
 payload=json.loads((path/'payload-for-physics.json').read_text());origin=np.array(protocol['chassis_origin_in_cad_mm'])
 assert np.max(abs(np.array(payload['payload_com_chassis_m'])-(np.array(report['mass_properties']['nominal_com_mm'])-origin)/1000))<1e-12
 assert payload['nominal_payload_kg']==report['mass_properties']['nominal_mass_g']/1000
 assert np.max(abs(np.array(payload['nominal_inertia_kg_m2'])-report['mass_properties']['nominal_inertia_kg_m2']))<1e-14
 shape=b.import_step(path/'assembly.step');objects={x.label:x for x in shape.children}
 assert len(objects)==len(shape.children)==(46 if case['panel_variant']=='P105' else 45)
 for entry in es:
  if 'material'not in entry:continue
  native=b.import_step(path/(entry['name']+'.step'))
  vol=float(native.volume);error=abs(vol-entry['volume_mm3']);ce=float(np.max(abs(center(native)-entry['com_mm'])))
  native_max['volume_error_mm3']=max(native_max['volume_error_mm3'],error);native_max['center_error_mm']=max(native_max['center_error_mm'],ce)
  assert error<1e-4 and ce<1e-4
  density=1.27 if entry['material']=='PETG'else 1.6
  assert abs(vol*density/1000-entry['mass_g'])<1e-6
  assert abs(float(objects[entry['name']].volume)-vol)<1e-4
 assert abs(sum(x['mass_g']for x in es if 'ANT1'in x.get('inventory_ids',[]))-10.6)<1e-10
 assert abs(sum(x['mass_g']for x in es if 'CBL_CSI'in x.get('inventory_ids',[]))-5)<1e-10
 assert abs(sum(x['mass_g']for x in es if 'CAM1'in x.get('inventory_ids',[]))-10)<1e-10
 assert [x for x in names if x in ['camera-body','camera-lens']]==['camera-body','camera-lens']
 assert 'camera-rear-empty-mount'in objects and not any('rear-camera-body'in n or 'rear-camera-lens'in n for n in names)
 camera_parts=[objects['camera-body'],objects['camera-lens']]
 lo=np.minimum.reduce([bounds(x)[0]for x in camera_parts]);hi=np.maximum.reduce([bounds(x)[1]for x in camera_parts])
 pose=report['camera_pose'];assert np.max(abs(lo-pose['bounds_mm']['min']))<1e-6
 assert np.max(abs(hi-lo-pose['bounds_mm']['size']))<1e-6
 if not case['fold_angle_deg']:assert pose['center_mm']==[95.,65,100+case['camera_height_mm']]
 else:assert np.max(abs(np.array(pose['center_mm'])-[145,65,122]))<1e-8
 mesh=json.loads((path/'assembly-meshes.json').read_text());meshmap={x['name']:x for x in mesh['objects']}
 assert set(meshmap)==set(objects)
 for n,obj in objects.items():
  a,z=bounds(obj);r=meshmap[n]['bounds_mm']
  assert np.max(abs(a-r['min']))<1e-5 and np.max(abs(z-a-r['size']))<1e-5,n
 # Independent native sweep volume/area length check, using a circular 1.6 mm PV bundle.
 pv=report['routes']['pv'];pv_length=(float(objects['pv-factory-lead'].volume)+float(objects['pv-extension-harness'].volume)if'pv-extension-harness'in objects else float(objects['pv-factory-lead'].volume))/(math.pi*1.6**2)
 assert abs(pv_length-pv['realized_length_mm'])<.02
 assert abs(pv['realized_length_mm']-pv['factory_external_length_mm']-pv['extension_length_mm'])<1e-6
 assert abs(report['routes']['gnss_coax']['realized_length_mm']-200)<1e-6
 assert abs(report['routes']['camera_csi']['realized_length_mm']-500)<1e-6
 # Native solid union distance proves centerline-connected pieces reach actual endpoint shapes.
 lead=b.Compound(children=[objects[n]for n in ['pv-factory-lead','pv-extension-harness']if n in objects])
 gap_to_panel=lead.distance_to(objects['pv-panel-body'])
 partition_gap=objects['pv-factory-lead'].distance_to(objects['pv-extension-harness'])if'pv-extension-harness'in objects else 0.
 assert partition_gap<1e-6
 # Clearance to plastic surfaces is diagnostic; it does not measure electrical contact.
 gap_to_connector=lead.distance_to(objects['pv-input-connector']);connector_to_charger=objects['pv-input-connector'].distance_to(objects['charger'])
 coax_gap=objects['gnss-coax'].distance_to(objects['gnss-antenna']);pi_gap=objects['camera-cable'].distance_to(objects['pi']);camera_gap=objects['camera-cable'].distance_to(objects['camera-body'])
 assert max(gap_to_connector,connector_to_charger,coax_gap,pi_gap,camera_gap)<1e-6
 antenna_low,antenna_hi=bounds(objects['gnss-antenna']);assert abs(antenna_hi[2]-antenna_low[2]-41.85)<1e-6
 allocated_center_max_error=0.
 for entry in es:
  n=entry['name']
  if 'material' in entry:continue
  if n=='pv-panel-body':
   assert entry['com_mm']==[95,65,112-case['panel_spec']['body_size_mm'][2]/2]
   continue
  native=objects['pv-input-connector']if n=='pv-branch-connector'else objects[n]
  if n=='pv-extension-harness':native=b.Compound(children=[native,objects['pv-input-connector']])
  err=float(np.max(abs(center(native)-entry['com_mm'])))
  allocated_center_max_error=max(allocated_center_max_error,err)
  assert err<.01,(n,err)
 # Independent geometry checks: wheel AABBs, connected route pieces and coil interior.
 gaps=[]
 for spring in [-12,0,12]:
  for sx in [-1,1]:
   for sy in [-1,1]:
    wc=np.array([95+sx*77.5,65+sy*55,-28-25+spring])
    wlo,wmax=wc-np.array([30,10,30]),wc+np.array([30,10,30])
    for obj in objects.values():
     alo,ahi=bounds(obj);outside=np.maximum(np.maximum(wlo-ahi,alo-wmax),0)
     gap=np.linalg.norm(outside)if np.any(outside>0)else -np.min(np.minimum(ahi,wmax)-np.maximum(alo,wlo))
     gaps.append(float(gap))
 assert abs(min(gaps)-report['wheel_sweep']['minimum_aabb_gap_mm'])<1e-5
 assert min(gaps)>=3-1e-5
 route_piece_max_gap=0.
 for route_name in ['pv-factory-lead','pv-extension-harness','gnss-coax','camera-cable']:
  if route_name not in objects:continue
  solids=list(objects[route_name].solids());reached={0}
  while True:
   newer={j for j in range(len(solids))if j not in reached and any(solids[i].distance_to(solids[j])<1e-5 for i in reached)}
   if not newer:break
   reached|=newer
  assert len(reached)==len(solids),route_name
 # The three route sections are before/coil/after in the STEP hierarchy.
 coil_lo,coil_hi=bounds(objects['gnss-coax'].solids()[1])
 assert np.all(coil_lo>=[2,2,2])and np.all(coil_hi<=[188,128,98])
 # Recompute representative intersections from exported solids; preserve failure labels.
 native_failure_checks=[]
 if case['camera_height_mm']==100 and case['fold_angle_deg']==0:
  pairs=[('base','camera-cable'),('gnss-stalk-bracket','gnss-coax')]
  pairs+=[('panel-support-2','pv-factory-lead')]if case['panel_variant']=='P126'else[('tray','pv-extension-harness')]
  for an,bn in pairs:
   overlap=0.
   for sa in objects[an].solids():
    for sb in objects[bn].solids():
     common=sa&sb
     if common is not None:overlap+=max(0,float(common.volume))
   assert overlap>1e-6
   native_failure_checks.append(dict(a=an,b=bn,intersection_mm3=overlap))
 # Coil interior bounds expose its intentionally routed exterior endpoint only.
 coax_inside_points=report['routes']['gnss_coax']['start_mm'],report['routes']['gnss_coax']['end_mm']
 case_results.append(dict(case=name,mass_g=report['mass_properties']['nominal_mass_g'],high_g=report['mass_properties']['conservative_mass_g'],cg_mm=report['mass_properties']['nominal_com_mm'],inertia_max_error=errs,ledger_rows=len(ledger),native_material_parts=len(derived),camera_center=pose['center_mm'],hard_fit=report['hard_envelope_pass'],failed_pairs=len([x for x in report['component_pair_checks']if not x['pass']]),pv_native_volume_length_mm=pv_length,endpoint_distance_mm=[gap_to_panel,partition_gap,gap_to_connector,connector_to_charger,coax_gap,pi_gap,camera_gap],wheel_aabb_min_mm=min(gaps),allocated_center_max_error_mm=allocated_center_max_error,native_failure_checks=native_failure_checks,coax_coil_bounds_mm=[coil_lo.tolist(),coil_hi.tolist()]))
 print('case checked',name,flush=True)
# Independent source mapping: apply recorded rigid transforms directly, not the production panel helper.
for spec in [protocol['cases'][0]['panel_spec'],protocol['cases'][3]['panel_spec']]:
 source=b.import_step(ROOT/spec['path']);solids=list(source.solids());oriented=[]
 for s in solids:
  for axis,angle in zip([b.Axis.X,b.Axis.Y,b.Axis.Z],spec['rotation_deg']):
   if angle:s=s.rotate(axis,angle)
  oriented.append(s)
 kept=b.Compound(children=[s for i,s in enumerate(oriented)if i not in spec['removed_indices']]);low,high=bounds(kept)
 translation=np.array([95,65,112])-(low+high)/2;translation[2]=112-high[2]
 moved=[s.translate(translation.tolist())for s in oriented]
 cell_bounds=[bounds(moved[i])for i in spec['front_indices']];junction=bounds(moved[spec['junction_index']]);laminate=bounds(moved[0 if spec['id']=='P126'else 11])
 cell_min=min(x[0][2]for x in cell_bounds);cell_max=max(x[1][2]for x in cell_bounds)
 assert cell_min>junction[1][2] and cell_max<=112+1e-6
 assert abs(laminate[1][2]-112)<1e-6
 assert junction[1][2]<=laminate[0][2]+.01
 outpanel=b.import_step(OUT/('revision-'+spec['id']+'-camera100-upright')/'assembly.step')
 body=next(x for x in outpanel.children if x.label=='pv-panel-body')
 assert len(body.solids())==len(solids)-len(spec['removed_indices'])
 assert abs(body.volume-kept.volume)/kept.volume<1e-6
 mapping_checks.append(dict(panel=spec['id'],source_solids=len(solids),retained_solids=len(body.solids()),export_volume_relative_error=abs(body.volume-kept.volume)/kept.volume,cell_z=[cell_min,cell_max],junction_z=[float(junction[0][2]),float(junction[1][2])],laminate_z=[float(laminate[0][2]),float(laminate[1][2])]))
print(json.dumps(dict(manifest_sha256=digest(OUT/'run-manifest.json'),outputs_verified=len(manifest['outputs']),inputs_verified=len(manifest['source_snapshot']['inputs']),native_import_max_errors=native_max,cases=case_results,orientation=mapping_checks),indent=2))

PY
```

The successful audit printed six `case checked` lines,302 verified outputs,11 verified inputs,173 ledger rows and22 native material parts per case, the numeric table above, the independently reproduced representative failed intersections and the panel layer coordinates. Its scope is all six completed CAD cases. Intermediate reviewer assertions that assumed cells themselves lie at the cover's outer surface or demanded serialization-exact compound volume were corrected to distinguish embedded cells from the outer cover and allow1e−6 relative STEP round-trip tolerance; no study code, results or outcome labels were adjusted.

