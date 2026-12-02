"""Synthetic limiting cases only; never execute the registered420-case study."""
import copy
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

import mujoco
import numpy as np

from experiments import solar_revision_dynamics as study

ROOT=Path(__file__).resolve().parents[1]


def payload(case_id='revision-P126-camera100-upright'):
    return {'case_id':case_id,'nominal_payload_kg':.5,'conservative_payload_kg':.7,
        'payload_com_chassis_m':[.01,0,.08],'conservative_payload_com_chassis_m':[.02,.001,.09],
        'nominal_inertia_kg_m2':[[.002,.0001,0],[.0001,.0025,.0002],[0,.0002,.003]],
        'conservative_inertia_kg_m2':[[.003,.0002,0],[.0002,.0035,.0001],[0,.0001,.004]],
        'collision_boxes':[{'id':'roof','size_m':[.12,.08,.01],'center_chassis_m':[0,0,.1]},
                           {'id':'board','size_m':[.03,.02,.01],'center_chassis_m':[0,0,.04]}],
        'coordinates':{'chassis_origin_in_cad_mm':[95,65,-28],'shell_bottom_cad_mm':0,'shell_bottom_world_mm':83,'chassis_origin_world_mm':55},
        'camera_view':{'lens_center_mm':[101.5,65,200],'optical_axis_cad':[1,0,0],'up_axis_cad':[0,0,1]},
        'provenance':{'synthetic':True},'hard_envelope_pass':True,'represented_keepouts_pass':True}


class RevisionDynamicsTests(unittest.TestCase):
    def setUp(self):self.protocol=json.loads((ROOT/'configs/solar/revision-dynamics-protocol.json').read_text())
    def case(self,profile='nominal'):
        return next(c for c in study.generate_cases(self.protocol) if c['profile']==profile and c['group']=='grade' and c['slope_deg']==0 and c['friction']==.6)

    def test_exact_frozen_matrix_and_unladen_controls(self):
        cases=study.generate_cases(self.protocol)
        self.assertEqual(len(cases),420);self.assertEqual(len({c['name'] for c in cases}),420)
        self.assertEqual(sum(c['profile']=='unladen' for c in cases),12)
        self.assertEqual({group:sum(c['group']==group for c in cases) for group in ['grade','obstacle','combined','cross_slope']},
                         {'grade':156,'obstacle':96,'combined':96,'cross_slope':72})
        self.assertEqual({c['base_mass_kg'] for c in cases},{.6})
        self.assertTrue(all(c['collision_mode']=='full' for c in cases))
        self.assertEqual(len({c['cad_case_id'] for c in cases if c['profile']!='unladen'}),6)

    def test_routed_protocol_is_new_history_and_uses_generic_cli(self):
        routed=json.loads((ROOT/'configs/solar/routed-dynamics-protocol.json').read_text())
        self.assertEqual(routed['stage_id'],'solar-routed-dynamics-029')
        self.assertEqual(routed['cad_study_id'],'solar-routed-clearance-028')
        self.assertEqual(len(study.generate_cases(routed)),420)
        self.assertTrue(all(item['payload_path'].startswith('results/solar-routed-clearance/') and item['mesh_path'].startswith('results/solar-routed-clearance/') for item in routed['variants']))
        self.assertEqual(self.protocol['stage_id'],'solar-mast-dynamics-024')
        self.assertEqual(self.protocol['cad_study_id'],'solar-service-camera-023')
        args=study.parse_args(['--protocol','configs/solar/routed-dynamics-protocol.json'])
        self.assertEqual(args.protocol,Path('configs/solar/routed-dynamics-protocol.json'))
        self.assertEqual(args.output,ROOT/'results/solar-routed-dynamics')
        self.assertFalse(args.execute)
        self.assertEqual(study.PROTOCOL,ROOT/'configs/solar/routed-dynamics-protocol.json')

    def test_cad_failures_and_unknowns_block_total_gate_even_when_motion_passes(self):
        case=self.case();result={'config':case,'finite':True,'numerically_valid':True,'overturned':False,
            'distance_m':.8,'coast_rollback_m':0,'ground_xy_drift_m':0,'peak_world_tilt_deg':0,'all_wheel_bounds_beyond_block':True}
        preflight={'wheel_clearance_valid':True,'validity':'clear-in-represented-wheel-sweep'}
        for field in ['hard_envelope_pass','represented_keepouts_pass']:
            for value in [False,None,'true']:
                item=payload(case['cad_case_id'])
                if value is None:item.pop(field)
                else:item[field]=value
                with self.subTest(field=field,value=value):
                    classified=study.classify_result(case,result,item,preflight,self.protocol['acceptance'])
                    self.assertTrue(classified['motion_criteria_met'])
                    self.assertFalse(classified['modeled_geometry_gate_met'])
                    self.assertFalse(classified['modeled_gate_met'])
                    self.assertIn('conditional',classified['motion_criteria_scope'])
                    self.assertEqual(classified['physical_installation_status'],'unvalidated_real_vehicle')
        passed=study.classify_result(case,result,payload(case['cad_case_id']),preflight,self.protocol['acceptance'])
        self.assertTrue(passed['modeled_gate_met'])
        self.assertTrue(passed['cad_hard_envelope_pass']);self.assertTrue(passed['cad_keepouts_pass'])
        self.assertEqual(passed['physical_installation_status'],'unvalidated_real_vehicle')
        unladen=study.classify_result(case|{'profile':'unladen'},result,None,preflight,self.protocol['acceptance'])
        self.assertTrue(unladen['modeled_geometry_gate_met'])
        self.assertIsNone(unladen['cad_hard_envelope_pass'])

    def test_compiled_mass_cg_and_full_tensor_for_both_profiles(self):
        for profile,mass in [('nominal',1.1),('conservative',1.3)]:
            case=self.case(profile);p=payload(case['cad_case_id'])
            model=mujoco.MjModel.from_xml_string(study.model_xml(case,p));data=mujoco.MjData(model);mujoco.mj_forward(model,data)
            check=study.static_check(model,data,case,p)
            self.assertAlmostEqual(check['compiled_mass_kg'],mass)
            self.assertLess(check['cg_error_m'],1e-10)
            self.assertLess(check['payload_tensor_error_kg_m2'],1e-12)
            self.assertLess(check['assembly_tensor_error_kg_m2'],1e-12)
            self.assertTrue(all(model.geom_contype[model.geom('solar_'+str(i)).id] for i in range(2)))

    def test_mass_only_disabled_geometry_and_bad_handoffs_are_rejected(self):
        case=self.case();p=payload(case['cad_case_id'])
        with self.assertRaisesRegex(ValueError,'full|mass-only'):study.model_xml(case|{'collision_mode':'mass-only'},p)
        for key,value in [('nominal_payload_kg',float('nan')),('nominal_inertia_kg_m2',[[1,1,0],[0,1,0],[0,0,1]])]:
            bad=copy.deepcopy(p);bad[key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):study.validate_payload(bad,self.protocol,case['cad_case_id'])
        bad=copy.deepcopy(p);bad['coordinates']['chassis_origin_in_cad_mm']=[95,65,-10]
        with self.assertRaisesRegex(ValueError,'origin'):study.validate_payload(bad,self.protocol,case['cad_case_id'])

    def test_preflight_checks_every_part_wheel_across_entire_stroke(self):
        case=self.case();p=payload(case['cad_case_id'])
        result=study.preflight_payload(p,self.protocol)
        self.assertTrue(result['wheel_clearance_valid'])
        self.assertEqual(len(result['pairs']),8)
        self.assertTrue(all(len(pair['stroke_gaps'])==25 for pair in result['pairs']))
        bad=copy.deepcopy(p)
        bad['collision_boxes'][0]={'id':'stroke-only','size_m':[.006,.006,.004],'center_chassis_m':[.0775,.055,.016]}
        result=study.preflight_payload(bad,self.protocol)
        self.assertGreater(result['minimum_initial_gap_m'],0)
        self.assertLess(result['minimum_sample_gap_m'],0)
        self.assertFalse(result['wheel_clearance_valid'])
        self.assertEqual(result['validity'],'interference-invalid')

    def test_cross_xy_and_all_rear_wheel_bounds_are_in_criteria(self):
        summary={'finite':True,'overturned':False,'distance_m':.8,'coast_rollback_m':0,
                 'peak_world_tilt_deg':30,'ground_xy_drift_m':.2,'all_wheel_bounds_beyond_block':True}
        self.assertFalse(study.motion_criteria({'drive':False,'obstacle_m':0},summary))
        summary['ground_xy_drift_m']=.01
        self.assertTrue(study.motion_criteria({'drive':False,'obstacle_m':0},summary))
        summary['all_wheel_bounds_beyond_block']=False
        self.assertFalse(study.motion_criteria({'drive':True,'obstacle_m':.02},summary))
        self.assertFalse(study.wheel_bounds_beyond_block([[.4,0,0]]*4,[1,0,0])[0])
        self.assertTrue(study.wheel_bounds_beyond_block([[.5,0,0]]*4,[1,0,0])[0])

    def test_short_synthetic_trace_records_direct_world_wheel_poses_and_initial_state(self):
        case=self.case();p=payload(case['cad_case_id'])
        summary,rows=study.simulate(case,p,self.protocol,duration_s=.02)
        self.assertEqual(rows[0]['t_s'],0)
        self.assertAlmostEqual(rows[-1]['t_s'],.02)
        self.assertEqual(len(rows[0]['wheel_poses']),4)
        self.assertTrue(summary['wheel_clearance_valid'])
        for wheel in rows[0]['wheel_poses']:
            self.assertAlmostEqual(np.linalg.norm(wheel['quaternion_wxyz']),1)
        self.assertAlmostEqual(rows[0]['wheel_poses'][0]['position_m'][0],.0775)
        self.assertAlmostEqual(rows[0]['wheel_poses'][0]['position_m'][2],.03)
        self.assertAlmostEqual(rows[0]['camera_pose']['position_m'][0],.0065)
        self.assertAlmostEqual(rows[0]['camera_pose']['position_m'][2],.283)
        self.assertEqual(rows[0]['camera_pose']['direction_world'],[1.,0.,0.])
        self.assertIn('contact_pairs',rows[-1]);self.assertEqual(len(rows[-1]['suspension_m']),4)

    def test_interference_motion_is_retained_without_a_mass_attribution_or_pass(self):
        case=self.case();p=payload(case['cad_case_id'])
        p['collision_boxes'][0]={'id':'interference','size_m':[.01,.01,.01],'center_chassis_m':[.0775,.055,-.025]}
        summary,rows=study.simulate(case,p,self.protocol,duration_s=.002)
        self.assertFalse(summary['wheel_clearance_valid'])
        self.assertFalse(summary['modeled_gate_met']);self.assertTrue(rows)
        self.assertIn('interference',summary['interpretation_boundary'])

    def test_cad_manifest_hash_closure_is_checked(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);(root/'case').mkdir();(root/'case/data.json').write_text('{}')
            manifest={'outputs':[{'path':'case/data.json','sha256':study.sha256(root/'case/data.json'),'bytes':2}]}
            (root/'run-manifest.json').write_text(json.dumps(manifest))
            self.assertEqual(len(study.verify_cad_manifest(root/'run-manifest.json')),2)
            (root/'case/data.json').write_text('changed')
            with self.assertRaisesRegex(ValueError,'hash|Hash'):study.verify_cad_manifest(root/'run-manifest.json')

    def test_native_replay_transform_and_recorded_pose_are_direct(self):
        import shutil
        if shutil.which('node') is None:self.skipTest('Node unavailable for pure replay transform test')
        module=(ROOT/'web/solar/revision-dynamics.js').as_uri()
        code=f"""import * as THREE from {json.dumps((ROOT/'web/solar/vendor/three.module.js').as_uri())};
import {{cadPoint,applyRecordedPose,followRecordedPose,replaceRecordedObstacle,isFiniteRecordedPose}} from {json.dumps(module)};
const point=cadPoint([195,65,72],[95,65,-28]);
if(Math.abs(point[0]-.1)>1e-12||Math.abs(point[2]-.1)>1e-12)throw Error('CAD frame mismatch');
const body=new THREE.Group();applyRecordedPose(body,{{position_m:[1,2,3],quaternion_wxyz:[.5,.5,.5,.5]}});
if(body.position.z!==3||body.quaternion.w!==.5)throw Error('Recorded pose changed');
const camera=new THREE.PerspectiveCamera();camera.position.set(1,0,0);const orbit={{target:new THREE.Vector3()}};
followRecordedPose(camera,orbit,{{position_m:[0,0,0],quaternion_wxyz:[1,0,0,0]}},{{position_m:[2,0,0],quaternion_wxyz:[Math.SQRT1_2,0,0,Math.SQRT1_2]}});
if(Math.abs(camera.position.x-2)>1e-12||Math.abs(camera.position.y-1)>1e-12)throw Error('Camera did not follow recorded rigid pose');
const obstacles=new THREE.Group();replaceRecordedObstacle(obstacles,{{size_m:[.05,.6,.02],position_m:[.36,0,.01],quaternion_wxyz:[1,0,0,0]}});
if(obstacles.children.length!==1)throw Error('Missing recorded block');replaceRecordedObstacle(obstacles,null);if(obstacles.children.length)throw Error('Stale obstacle leaked into grade');
if(isFiniteRecordedPose({{position_m:[null,0,0],quaternion_wxyz:[1,0,0,0],wheel_poses:[]}}))throw Error('Nonfinite raw state must not become a zero-valued replay pose');
console.log('Native CAD and direct recorded pose transforms verified');"""
        result=subprocess.run(['node','--input-type=module','-e',code],cwd=ROOT,text=True,capture_output=True)
        self.assertEqual(result.returncode,0,result.stderr)

    def test_warning_or_time_reset_is_a_retained_numerical_failure(self):
        self.assertIsNone(study.numerical_failure(.1,.102,.002,{}))
        self.assertIn('warning',study.numerical_failure(.1,.102,.002,{'mjWARN_BADQACC':1}))
        self.assertIn('time',study.numerical_failure(.1,.002,.002,{}))
        self.assertIn('time',study.numerical_failure(.1,.1,.002,{}))

    def test_handoffs_must_belong_to_the_verified_native_cad_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);protocol=copy.deepcopy(self.protocol)
            snapshot={'commit':'a'*40,'inputs':[{'path':'native-protocol.json','sha256':'b'*64}]}
            manifest={'study_id':protocol['cad_study_id'],'source_snapshot':snapshot}
            hashes={}
            for variant in protocol['variants']:
                item=payload(variant['id']);item['collision_boxes'].append({'id':'floor','center_chassis_m':[0,0,.0295],'size_m':[.17,.1,.003]});item['provenance']={'study_id':manifest['study_id'],**snapshot}
                for field,data in [('payload_path',item),('mesh_path',{'units':'mm','objects':[]})]:
                    target=root/variant[field];target.parent.mkdir(parents=True,exist_ok=True);target.write_text(json.dumps(data));hashes[str(target.resolve())]=study.sha256(target)
            self.assertEqual(len(study.load_handoffs(root,protocol,hashes,manifest)),6)
            hashes.pop(str((root/protocol['variants'][0]['mesh_path']).resolve()))
            with self.assertRaisesRegex(ValueError,'manifest'):study.load_handoffs(root,protocol,hashes,manifest)
            mesh=root/protocol['variants'][0]['mesh_path'];hashes[str(mesh.resolve())]=study.sha256(mesh)
            source=root/protocol['variants'][0]['payload_path'];bad=json.loads(source.read_text());bad['collision_boxes'][-1]['center_chassis_m'][2]=.02;source.write_text(json.dumps(bad));hashes[str(source.resolve())]=study.sha256(source)
            with self.assertRaisesRegex(ValueError,'floor|83'):study.load_handoffs(root,protocol,hashes,manifest)

    def test_new_trace_gzip_is_deterministic_and_roundtrips_all_raw_state(self):
        import gzip
        case=self.case();summary,rows=study.simulate(case,payload(case['cad_case_id']),self.protocol,duration_s=.02)
        with tempfile.TemporaryDirectory() as directory:
            first=Path(directory)/'first.json.gz';second=Path(directory)/'second.json.gz'
            a=study.write_trace(first,rows);b=study.write_trace(second,rows)
            self.assertEqual(first.read_bytes(),second.read_bytes())
            raw=gzip.decompress(first.read_bytes())
            self.assertEqual(json.loads(raw),rows)
            self.assertEqual(first.read_bytes()[4:8],b'\0'*4)
            self.assertEqual(a['sha256'],b['sha256'])
            self.assertEqual(a['uncompressed_sha256'],study.hashlib.sha256(raw).hexdigest())
            self.assertEqual(a['uncompressed_bytes'],len(raw))
            import base64,shutil
            if shutil.which('node'):
                encoded=base64.b64encode(first.read_bytes()).decode()
                module=(ROOT/'web/solar/revision-dynamics.js').as_uri()
                script=f"""import {{decodeRecordedJSON}} from {json.dumps(module)};
const bytes=Uint8Array.from(Buffer.from({json.dumps(encoded)},'base64')),original=bytes.slice();
const decoded=await decodeRecordedJSON(bytes,{json.dumps(a['sha256'])},true);
if(decoded.length!=={len(rows)}||decoded[0].wheel_poses.length!==4)throw Error('Compressed raw poses changed');
bytes[bytes.length-1]^=1;let rejected=false;try{{await decodeRecordedJSON(bytes,{json.dumps(a['sha256'])},true)}}catch(error){{rejected=error.message.includes('hash')}}if(!rejected)throw Error('Compressed-byte hash was not verified first');
globalThis.DecompressionStream=undefined;rejected=false;try{{await decodeRecordedJSON(original,{json.dumps(a['sha256'])},true)}}catch(error){{rejected=error.message.includes('Download')}}if(!rejected)throw Error('No unsupported-browser download fallback');"""
                result=subprocess.run(['node','--input-type=module','-e',script],cwd=ROOT,text=True,capture_output=True)
                self.assertEqual(result.returncode,0,result.stderr)

        self.assertTrue(case['trace_path'].endswith('.json.gz'))
        self.assertEqual(self.protocol['trace_encoding']['gzip_mtime'],0)

    def test_registered_study_refuses_execution_without_explicit_authorization(self):
        with tempfile.TemporaryDirectory() as directory:
            output=Path(directory)/'never-created'
            with self.assertRaisesRegex(RuntimeError,'authorization|go-ahead'):study.run(output,authorized=False)
            self.assertFalse(output.exists())

    def test_uncommitted_execution_inputs_cannot_run(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);(root/'protocol.json').write_text('{}')
            subprocess.run(['git','init','-q'],cwd=root,check=True)
            subprocess.run(['git','add','.'],cwd=root,check=True)
            subprocess.run(['git','-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-qm','Synthetic preregistration'],cwd=root,check=True)
            source,inputs=study.committed_inputs(root,['protocol.json'])
            self.assertEqual(len(source),40);self.assertIn('protocol.json',inputs)
            (root/'protocol.json').write_text('{"changed":true}')
            with self.assertRaisesRegex(RuntimeError,'Uncommitted'):study.committed_inputs(root,['protocol.json'])
