"""Synthetic geometry tests only: these never execute project packaging cases."""
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

try:
    from experiments import packaging_cad as cad
except ImportError:
    cad = None


class PackagingGeometryTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(cad, 'packaging CAD implementation is missing')

    def test_signed_gap_distinguishes_overlap_touching_and_diagonal_separation(self):
        a = {'min': [0, 0, 0], 'size': [10, 10, 10]}
        self.assertEqual(cad.signed_gap(a, {'min': [8, 1, 1], 'size': [5, 2, 2]}), -2)
        self.assertEqual(cad.signed_gap(a, {'min': [10, 2, 2], 'size': [1, 1, 1]}), 0)
        self.assertEqual(cad.signed_gap(a, {'min': [13, 14, 0], 'size': [1, 1, 1]}), 5)

    def test_containment_requires_margin_and_retains_oversize_failure(self):
        inner = {'min': [2, 2, 2], 'size': [36, 26, 16]}
        self.assertTrue(cad.contained({'min': [3, 3, 3], 'size': [34, 24, 14]}, inner, 1))
        self.assertFalse(cad.contained({'min': [2, 2, 2], 'size': [40, 30, 1]}, inner, 0))

    @unittest.skipUnless(importlib.util.find_spec("build123d"), "requires isolated CAD environment")
    def test_open_shell_volume_matches_subtracted_cavity(self):
        shell = cad.open_shell([40, 30, 20], wall=2, floor=2)
        self.assertTrue(shell.is_valid)
        self.assertAlmostEqual(shell.volume, 40*30*20 - 36*26*18, places=5)

    def test_placement_resolution_preserves_rotated_envelope_and_single_mass(self):
        protocol={'cases':[{'components':[{'id':'one','part_id':'source','min':[0,0,0],'rotate_xy':True}]}]}
        parts={'parts':[{'id':'source','source_ids':['primary'],
                         'model_allocation':{'hard_envelope_mm':[10,20,5],'mass_allowance_g':7}}]}
        component=cad.resolve_cases(protocol,parts)[0]['components'][0]
        self.assertEqual(component['size'],[20,10,5])
        self.assertEqual(component['mass_g'],7)

    @unittest.skipUnless(importlib.util.find_spec("build123d"), "requires isolated CAD environment")
    def test_service_keepout_failure_survives_hard_envelope_pass(self):
        case={'id':'synthetic-service','outer_mm':[40,30,20],'wall_mm':2,
              'floor_mm':2,'lid_mm':2,'tray_z_mm':None,'tray_mm':2,'flanges':False,
              'ports':[],'carrier_kind':'synthetic',
              'components':[{'id':'a','min':[4,4,4],'size':[8,8,5],'mass_g':1},
                            {'id':'b','min':[16,4,4],'size':[8,8,5],'mass_g':1}],
              'keepouts':[{'id':'a-plug','owner':'a','kind':'synthetic','min':[12,4,4],'size':[8,8,5]}]}
        result=cad.build_case(case)
        self.assertTrue(result['report']['hard_envelope_pass'])
        self.assertFalse(result['report']['represented_keepouts_pass'])
        self.assertFalse(result['report']['full_installation_pass'])

    def test_mass_replaces_shell_allowance_and_weighted_cg(self):
        m = cad.mass_properties([
            {'name': 'plastic', 'mass_g': 10, 'com_mm': [0, 0, 0]},
            {'name': 'electronics', 'mass_g': 30, 'com_mm': [20, 0, 40]}], .25)
        self.assertEqual(m['nominal_mass_g'], 40)
        self.assertEqual(m['conservative_mass_g'], 50)
        self.assertEqual(m['nominal_com_mm'], [15, 0, 30])
        self.assertEqual(m['conservative_com_mm'], [15, 0, 30])
        with self.assertRaises(ValueError):
            cad.mass_properties([{'name': 'bad', 'mass_g': -1, 'com_mm': [0,0,0]}], .25)

    def test_physics_coordinates_use_declared_deck_and_chassis_frames(self):
        p = cad.physics_payload({'nominal_mass_g': 100, 'conservative_mass_g':125,
                                'nominal_com_mm':[60,40,20]},
                                {'min':[-10,0,0], 'size':[150,90,100]},
                                [120,80,70], 125, 55, {'test':'synthetic'})
        self.assertEqual(p['payload_size_m'], [.15,.09,.1])
        self.assertEqual(p['payload_com_chassis_m'], [0,0,.09])
        self.assertEqual(p['payload_box_center_chassis_m'], [.005,.005,.12])
        self.assertNotEqual(p['payload_box_center_chassis_m'],p['payload_com_chassis_m'])
        self.assertEqual(p['nominal_payload_kg'], .1)

    @unittest.skipUnless(importlib.util.find_spec("build123d"), "requires isolated CAD environment")
    def test_synthetic_printed_parts_and_mesh_exports_are_real_closed_solids(self):
        case = {'id':'synthetic-only', 'outer_mm':[40,30,20], 'wall_mm':2,
                'floor_mm':2, 'lid_mm':2, 'tray_z_mm':10, 'tray_mm':2,
                'flanges':True, 'ports':[], 'components':[], 'keepouts':[],
                'carrier_kind':'synthetic'}
        result = cad.build_case(case, material_density_g_cm3=1.27)
        self.assertTrue(all(s.is_valid and s.volume > 0 for s in result['printed_shapes'].values()))
        self.assertEqual(set(result['printed_shapes']), {'base','lid','tray'})
        with tempfile.TemporaryDirectory() as tmp:
            files = cad.export_case(result, Path(tmp))
            self.assertTrue((Path(tmp)/'assembly.step').stat().st_size > 100)
            self.assertEqual((Path(tmp)/'assembly.glb').read_bytes()[:4], b'glTF')
            mesh = json.loads((Path(tmp)/'assembly-meshes.json').read_text())
            self.assertEqual(mesh['units'], 'mm')
            self.assertEqual(len(mesh['objects']), 3)
            self.assertTrue(all(obj['triangles'] for obj in mesh['objects']))
            self.assertEqual(len([p for p in files if p.endswith('.stl')]), 3)

    @unittest.skipUnless(importlib.util.find_spec("build123d"), "requires isolated CAD environment")
    def test_overlapping_synthetic_parts_fail_but_failures_are_returned(self):
        case={'id':'synthetic-overlap', 'outer_mm':[40,30,20], 'wall_mm':2,
              'floor_mm':2, 'lid_mm':2, 'tray_z_mm':None, 'tray_mm':2,
              'flanges':False, 'ports':[], 'keepouts':[], 'carrier_kind':'synthetic',
              'components':[{'id':'a','min':[4,4,4],'size':[10,10,5],'mass_g':1},
                            {'id':'b','min':[8,4,4],'size':[10,10,5],'mass_g':1}]}
        result=cad.build_case(case, material_density_g_cm3=1.27)
        self.assertFalse(result['report']['hard_envelope_pass'])
        self.assertTrue(any(x['a']=='a' and x['b']=='b' and x['gap_mm']<0
                            for x in result['report']['component_pair_checks']))


class ServiceOpeningTests(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec("build123d"), "requires isolated CAD environment")
    def test_service_port_cuts_added_tray_support_ledge(self):
        case={'id':'synthetic-ledge-port','outer_mm':[50,40,30],
              'wall_mm':2,'floor_mm':2,'lid_mm':2,'tray_mm':2,
              'tray_z_mm':18,'flanges':False,
              'ports':[{'min':[45,8,14],'size':[6,12,8]}]}
        solids=cad._printed(case)
        probe=cad._box([2,8,3],[46,10,15])
        common=solids['base'] & probe
        self.assertLess(0 if common is None else common.volume,1e-6)


class ExecutionGuardTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(cad, 'packaging CAD implementation is missing')

    def test_guard_rejects_uncommitted_and_changed_input_in_synthetic_git_repo(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            subprocess.run(['git','init','-q',str(root)],check=True)
            (root/'input.json').write_text('{}')
            with self.assertRaises(RuntimeError): cad.committed_snapshot(root, ['input.json'])
            subprocess.run(['git','-C',tmp,'add','input.json'],check=True)
            subprocess.run(['git','-C',tmp,'-c','user.name=Test','-c','user.email=test@example.invalid',
                            'commit','-qm','Synthetic input'],check=True)
            snap=cad.committed_snapshot(root, ['input.json'])
            self.assertEqual(len(snap['commit']),40)
            (root/'input.json').write_text('{"changed":true}')
            with self.assertRaises(RuntimeError): cad.committed_snapshot(root, ['input.json'])

    def test_fresh_output_guard_refuses_existing_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileExistsError): cad.require_fresh_output(Path(tmp))


if __name__ == '__main__':
    unittest.main()
