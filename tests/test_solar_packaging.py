"""Synthetic mass conservation and geometry tests, never registered case execution."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

from experiments import solar_packaging as cad


class MassTests(unittest.TestCase):
    def test_physics_handoff_transforms_each_box_and_both_weighted_centers(self):
        mass=cad.aggregate_mass([{'name':'a','mass_g':100,'mass_low_g':80,
                                 'mass_high_g':120,'com_mm':[90,65,30],'size_mm':[10,20,30]}])
        result={'case':{'id':'synthetic'},'report':{'mass_properties':mass,
                'collision_boxes_mm':[{'id':'a','min':[85,55,15],'size':[10,20,30]}],
                'hard_envelope_pass':True,'represented_keepouts_pass':True}}
        payload=cad.physics_payload(result,{'chassis_origin_in_cad_mm':[90,65,-10]}, {})
        self.assertEqual(payload['payload_com_chassis_m'],[0,0,.04])
        self.assertEqual(payload['collision_boxes'][0]['center_chassis_m'],[0,0,.04])
        self.assertEqual(payload['nominal_payload_kg'],.1)
        self.assertEqual(payload['conservative_payload_kg'],.12)

    def test_collision_boxes_include_outboard_shelf_and_flange_overhang(self):
        case={'outer_mm':[60,40,30],'wall_mm':2,'floor_mm':2,'lid_mm':2,
              'tray_mm':2,'tray_z_mm':15,'flanges':True,'components':[],
              'roof_shelf':{'min':[10,38,30],'size':[35,30,2]}}
        boxes=cad.collision_boxes(case)
        self.assertTrue(any(b['id']=='roof-shelf' and b['size']==[35,30,2] for b in boxes))
        self.assertTrue(any(b['min'][0]<0 for b in boxes))

    def test_inventory_row_totals_are_not_multiplied_by_quantity(self):
        groups={'groups':[{'id':'bank','size':[20,10,10],'min':[0,0,0]}]}
        inventory={'components':[{'id':'cells','group':'bank','scope':'payload','quantity':8,
                                  'mass_nominal_g':32,'mass_low_g':30,'mass_high_g':40}]}
        case=cad.resolve_cases({'cases':[{'id':'synthetic','placements':[]}]},groups,inventory)[0]
        self.assertEqual(case['components'][0]['mass_g'],32)
        self.assertEqual(case['components'][0]['mass_high_g'],40)

    def test_missing_and_duplicate_mass_allocations_are_rejected(self):
        row={'id':'a','group':'absent','scope':'payload','mass_nominal_g':2,
             'mass_low_g':1,'mass_high_g':3}
        with self.assertRaises(ValueError):
            cad.resolve_cases({'cases':[{}]}, {'groups':[]}, {'components':[row]})
        row['group']='one'
        with self.assertRaises(ValueError):
            cad.resolve_cases({'cases':[{}]}, {'groups':[{'id':'one'},{'id':'one'}]},
                              {'components':[row]})

    def test_antenna_and_coil_subparts_split_one_inventory_mass(self):
        groups={'groups':[{'id':'antenna','min':[0,0,0],'size':[40,10,10],
                          'subparts':[{'id':'housing','offset_mm':[0,0,0],
                                       'size':[10,10,10],'mass_fraction':.6},
                                      {'id':'coil','offset_mm':[20,0,0],
                                       'size':[10,10,5],'mass_fraction':.4}]}]}
        inventory={'components':[{'id':'antenna','group':'antenna','scope':'payload',
                                  'mass_nominal_g':75,'mass_low_g':75,'mass_high_g':90}]}
        parts=cad.resolve_cases({'cases':[{}]},groups,inventory)[0]['components']
        self.assertEqual([p['id'] for p in parts],['housing','coil'])
        self.assertEqual(sum(p['mass_g'] for p in parts),75)
        self.assertEqual(sum(p['mass_high_g'] for p in parts),90)

    def test_panel_variant_replaces_primary_with_exact_excluded_alternative_row(self):
        groups={'groups':[{'id':'pv-panel','min':[0,0,0],'size':[1,1,1]}]}
        rows=[{'id':'pv-panel','group':'pv-panel','scope':'payload','mass_nominal_g':79,
               'mass_low_g':71.1,'mass_high_g':86.9},
              {'id':'pv-panel-P105','group':'pv-panel','scope':'excluded','mass_nominal_g':188,
               'mass_low_g':169.2,'mass_high_g':206.8}]
        protocol={'cases':[{'inventory_group_overrides':{'pv-panel':'pv-panel-P105'}}]}
        case=cad.resolve_cases(protocol,groups,{'components':rows})[0]
        self.assertEqual(case['components'][0]['mass_g'],188)
        self.assertEqual(case['mass_inventory_ids'],['pv-panel-P105'])

    def test_separated_mass_highs_change_cg_and_parallel_axis_inertia(self):
        entries=[{'name':'a','mass_g':100,'mass_low_g':90,'mass_high_g':100,
                  'com_mm':[0,0,0],'size_mm':[10,10,10]},
                 {'name':'b','mass_g':100,'mass_low_g':90,'mass_high_g':300,
                  'com_mm':[100,0,0],'size_mm':[10,10,10]}]
        result=cad.aggregate_mass(entries)
        self.assertEqual(result['nominal_mass_g'],200)
        self.assertEqual(result['conservative_mass_g'],400)
        self.assertEqual(result['nominal_com_mm'],[50,0,0])
        self.assertEqual(result['conservative_com_mm'],[75,0,0])
        self.assertAlmostEqual(result['nominal_inertia_kg_m2'][1][1], .0005033333333333333)
        self.assertGreater(result['conservative_inertia_kg_m2'][1][1],
                           result['nominal_inertia_kg_m2'][1][1])


@unittest.skipUnless(importlib.util.find_spec('build123d'),'requires isolated CAD environment')
class NativeGeometryTests(unittest.TestCase):
    def case(self):
        return {'id':'synthetic','outer_mm':[60,40,30],'wall_mm':2,'floor_mm':2,
                'lid_mm':2,'tray_mm':2,'tray_z_mm':None,'flanges':False,'ports':[],
                'components':[{'id':'board','min':[5,5,5],'size':[20,10,5],
                               'mass_g':10,'mass_low_g':8,'mass_high_g':15}],
                'keepouts':[],'panel_supports':[],'mounts':[]}

    def test_print_mass_counted_once_and_shell_airspace_not_collision_cube(self):
        result=cad.build_case(self.case(),1.27)
        printed=sum(s.volume*1.27/1000 for s in result['printed_shapes'].values())
        self.assertAlmostEqual(result['report']['mass_properties']['nominal_mass_g'],printed+10)
        boxes=result['report']['collision_boxes_mm']
        self.assertGreaterEqual(len(boxes),7)
        self.assertFalse(any(b['size']==[60,40,30] for b in boxes))
        self.assertTrue(result['report']['hard_envelope_pass'])

    def test_native_panel_import_keeps_dimensions_and_source_mass(self):
        b=cad.base._cad()
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'panel.step'
            b.export_step(cad.base._box([30,20,2],[-10,-20,-5]),path)
            case=self.case()
            case['components'].append({'id':'panel','min':[15,10,40],'size':[30,20,2],
                                       'native_step_path':str(path),'external':True,
                                       'datasheet_size_mm':[30,20,3],'mass_g':7,
                                       'mass_low_g':7,'mass_high_g':8})
            result=cad.build_case(case)
            check=result['report']['native_source_checks'][0]
            self.assertEqual([round(x,5) for x in check['native_size_mm']],[30,20,2])
            self.assertFalse(check['matches_datasheet_within_0_1_mm'])
            mass=next(e for e in result['report']['mass_properties']['entries'] if e['name']=='panel')
            self.assertEqual(mass['mass_g'],7)
            self.assertNotIn('volume_mm3',mass)
            cad.export_case(result,Path(tmp)/'out')
            mesh=json.loads((Path(tmp)/'out/assembly-meshes.json').read_text())
            self.assertTrue(next(o for o in mesh['objects'] if o['name']=='panel')['triangles'])
            self.assertEqual((Path(tmp)/'out/assembly.glb').read_bytes()[:4],b'glTF')

    def test_retains_failed_hard_fit_and_optical_keepout(self):
        case=self.case()
        case['components'][0]['min']=[50,5,5]
        case['keepouts']=[{'id':'sightline','kind':'optical','owner':'camera',
                           'min':[0,0,0],'size':[20,20,20]}]
        report=cad.build_case(case)['report']
        self.assertFalse(report['hard_envelope_pass'])
        self.assertFalse(report['represented_keepouts_pass'])
        self.assertFalse(report['full_installation_pass'])


if __name__=='__main__':
    unittest.main()
