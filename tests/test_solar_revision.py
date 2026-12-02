"""Synthetic and source-orientation checks; never execute the registered six cases."""
import importlib.util
import math
from pathlib import Path
import tempfile
import unittest

from experiments import solar_revision as cad


class RevisionMathTests(unittest.TestCase):
    def test_folded_camera_clears_front_plane_through_whole_sampled_sweep(self):
        for angle in range(0,91,5):
            pose=cad.camera_pose(100,angle)
            self.assertGreaterEqual(pose['bounds_mm']['min'][2],114-1e-8)
        folded=cad.camera_pose(100,90)
        self.assertEqual([round(x,6)for x in folded['center_mm']],[145,65,122])
        self.assertEqual([round(x,6)for x in folded['lens_direction']],[0,0,-1])
        self.assertEqual(cad.camera_pose(50,0)['center_mm'],[95,65,150])

    def test_complete_ledger_preserves_excluded_rows_and_one_panel_total(self):
        rows=[{'id':'pv-panel','scope':'payload','mass_nominal_g':79,'mass_low_g':71.1,'mass_high_g':86.9},
              {'id':'pv-panel-P105','scope':'excluded','mass_nominal_g':188,'mass_low_g':169.2,'mass_high_g':206.8},
              {'id':'base','scope':'base','mass_nominal_g':600,'mass_low_g':350,'mass_high_g':840}]
        derived=[{'name':'carbon','mass_g':2,'mass_low_g':1.75,'mass_high_g':2.25,'basis':'native volume'}]
        ledger=cad.component_ledger({'components':rows},['pv-panel-P105'],derived)
        self.assertEqual(len(ledger),4)
        self.assertEqual(sum(r['counted_payload_nominal_g']for r in ledger),190)
        self.assertEqual(next(r for r in ledger if r['id']=='pv-panel')['counted_payload_nominal_g'],0)
        self.assertEqual(next(r for r in ledger if r['id']=='pv-panel-P105')['input_scope'],'excluded')

    def test_realized_wire_budget_requires_extension_instead_of_stretching(self):
        with self.assertRaises(ValueError):cad.solve_coil_turns(100,0,lambda turns:150+60*turns)
        turns=cad.solve_coil_turns(100,200,lambda turns:150+60*turns)
        self.assertAlmostEqual(turns,2.5,places=6)


@unittest.skipUnless(importlib.util.find_spec('build123d'),'requires isolated CAD environment')
class NativeRevisionTests(unittest.TestCase):
    def test_synthetic_assembly_reconciles_every_input_and_exports_native_assets(self):
        allocation=[('pv-panel',79,[27,9,104],[136,112,8]),
                    ('camera',10,[87,50,135],[16,30,30]),
                    ('camera-cable',5,[0,0,0],[1,1,1]),
                    ('gnss-antenna',10.6,[170.75,129.75,118],[18.5,18.5,41.85]),
                    ('gnss-coax',4,[0,0,0],[1,1,1]),
                    ('pv-harness',8,[154,100,5],[30,24,15])]
        rows=[];components=[]
        for name,mass,pos,size in allocation:
            ident='pv-branch-harness'if name=='pv-harness'else name
            rows.append({'id':ident,'group':name,'scope':'payload','mass_nominal_g':mass,
                         'mass_low_g':mass*.8,'mass_high_g':mass*1.2})
            components.append({'id':name,'mass_g':mass,'mass_low_g':mass*.8,'mass_high_g':mass*1.2,
                               'mass_basis':'synthetic row total','inventory_ids':[ident],
                               'min':pos,'size':size,'external':name!='pv-harness'})
        case={'id':'synthetic-revision-only','outer_mm':[190,130,100],'wall_mm':2,'floor_mm':2,
              'lid_mm':2,'tray_mm':2,'tray_z_mm':44,'flanges':False,'ports':[],
              'components':components,'keepouts':[],'panel_supports':[],'mounts':[],
              'panel_spec':cad.PANEL_DEFAULTS['P126'],'panel_variant':'P126',
              'camera_height_mm':50,'fold_angle_deg':0,'mass_inventory_ids':[r['id']for r in rows]}
        result=cad.build_case(case,{'components':rows})
        total=sum(r['counted_payload_nominal_g']for r in result['component_ledger'])
        self.assertAlmostEqual(total,result['report']['mass_properties']['nominal_mass_g'])
        self.assertEqual(len([r for r in result['component_ledger']if r['origin']=='frozen_inventory_row_total']),6)
        self.assertAlmostEqual(result['report']['routes']['camera_csi']['realized_length_mm'],500,places=4)
        self.assertGreaterEqual(result['report']['fold_sweep']['continuous_panel_vertical_gap_lower_bound_mm'],2-1e-6)
        self.assertIn('fixed_structure_checks',result['report']['fold_sweep'])
        with tempfile.TemporaryDirectory()as tmp:
            cad.export_case(result,Path(tmp))
            self.assertEqual((Path(tmp)/'assembly.glb').read_bytes()[:4],b'glTF')
            self.assertTrue((Path(tmp)/'component-ledger.csv').exists())

    def test_hollow_carbon_tube_native_volume_sets_all_three_masses(self):
        shape=cad.tube_between([0,0,0],[0,0,64],4,3)
        entry=cad.native_mass_entry('tube',shape,1.6,1.4,1.8,'carbon')
        volume=math.pi*(4**2-3**2)/4*64
        self.assertAlmostEqual(shape.volume,volume,places=5)
        self.assertAlmostEqual(entry['mass_g'],volume*1.6/1000)
        self.assertAlmostEqual(entry['mass_low_g'],volume*1.4/1000)
        self.assertAlmostEqual(entry['mass_high_g'],volume*1.8/1000)

    def test_rounded_native_path_preserves_endpoints_and_swept_cable(self):
        path=cad.rounded_path([[0,0,0],[30,0,0],[30,30,0]],5)
        self.assertAlmostEqual(path.length,50+math.pi*5/2,places=5)
        shape=cad.sweep_cable(path,1)
        self.assertTrue(shape.is_valid)
        self.assertGreater(shape.volume,0)

    def test_routed_lead_has_exact_budget_and_distinct_extension_geometry(self):
        result=cad.routed_lead([110,65,107],249.35,0)
        self.assertAlmostEqual(result['report']['realized_length_mm'],249.35,places=4)
        self.assertGreater(result['report']['coil_turns'],.2)
        self.assertTrue(all(s.is_valid for s in result['factory_shapes']))
        self.assertEqual(len(result['extension_shapes']),0)
        short=cad.routed_lead([145,65,107],95,200)
        self.assertAlmostEqual(short['report']['realized_length_mm'],295,places=4)
        self.assertGreater(len(short['extension_shapes']),0)
        self.assertAlmostEqual(short['report']['extension_length_mm'],200)

    def test_wide_frame_fpc_and_coax_keep_full_allocated_lengths(self):
        for angle in (0,90):
            before=[cad.rotate_y([87,65,200],angle),cad.rotate_y([81,65,203],angle),
                    cad.rotate_y([81,-20,203],angle),[81,-20,139],[81,-20,104],[96,4,104],[96,4,88]]
            shapes,report=cad.routed_auxiliary(before,[[65,25,64]],[40,26,82],10,1.2,500,16)
            self.assertAlmostEqual(report['realized_length_mm'],500,places=4)
            self.assertTrue(report['endpoint_continuity_pass'])
            self.assertTrue(all(s.is_valid for s in shapes))
        _,coax=cad.routed_auxiliary([[180,157,118],[174,124,90]],
                                   [[116,40,88],[116,40,56],[116,44,56]],[144,88,84],6,2,200)
        self.assertAlmostEqual(coax['realized_length_mm'],200,places=4)

    def test_body_orientation_and_solid_map_preserve_sources(self):
        for panel in ['P126','P105']:
            result=cad.panel_body(cad.PANEL_DEFAULTS[panel],112,[95,65])
            self.assertGreater(result['orientation']['front_z_mm'],result['orientation']['junction_top_z_mm'])
            self.assertAlmostEqual(result['orientation']['front_z_mm'],112,places=5)
            self.assertGreaterEqual(result['orientation']['junction_bottom_z_mm'],103.8)
            self.assertTrue(set(result['retained_indices']).isdisjoint(result['removed_indices']))
            self.assertGreater(result['factory_external_length_mm'],0)

    def test_per_solid_aabb_gate_rejects_touching_and_finds_penetration(self):
        a=cad.base._box([10,10,10]);touch=cad.base._box([10,10,10],[10,0,0])
        overlap=cad.base._box([10,10,10],[9,0,0])
        self.assertEqual(cad.intersection_volume(a,touch),0)
        self.assertAlmostEqual(cad.intersection_volume(a,overlap),100)

    def test_raised_pose_clears_full_wheel_spring_sweep_and_old_pose_fails(self):
        flange=cad.base._box([190,130,8],[0,0,-8])
        raised=cad.wheel_sweep_clearance({'flange':flange},[95,65,-28])
        old=cad.wheel_sweep_clearance({'flange':flange},[95,65,-10])
        self.assertAlmostEqual(raised['minimum_aabb_gap_mm'],3,places=5)
        self.assertTrue(raised['clearance_goal_met'])
        self.assertFalse(old['clearance_goal_met'])


if __name__=='__main__':unittest.main()
