"""Engineering repair regressions informed by retained stage023 failures.

These are explicit pre-freeze repair tests, not blind confirmatory experiments.
The earlier geometry and recorded results remain unchanged.
"""
import importlib.util
import json
from pathlib import Path
import unittest

from experiments import solar_revision as prior
from experiments import solar_revision_clearance as repair


@unittest.skipUnless(importlib.util.find_spec('build123d'),'requires pinned CAD environment')
class CableRepairRegressionTests(unittest.TestCase):
    def test_retained_023_fpc_crossbar_failure_is_reproduced_then_repaired(self):
        b=prior.base._cad()
        before=[[87,65,200],[81,65,203],[81,-2,203],[81,-2,139],
                [81,-2,104],[96,4,104],[96,4,88]]
        old_parts,_=prior.routed_auxiliary(before,[[65,25,64]],[40,26,82],10,1.2,500,16)
        crossbar=prior.tube_between([81,1,200],[81,129,200],4,3)
        self.assertGreater(prior.intersection_volume(b.Compound(children=old_parts),crossbar),20)
        case={'camera_height_mm':100,'fold_angle_deg':0,'panel_variant':'P126'}
        new_parts,report=repair.camera_route(case)
        self.assertLess(prior.intersection_volume(b.Compound(children=new_parts),crossbar),1e-6)
        self.assertAlmostEqual(report['realized_length_mm'],500,places=4)
        self.assertEqual(report['start_mm'],[87,65,200])
        self.assertEqual(report['end_mm'],[65,25,64])

    def test_passages_cut_only_printed_parts_after_added_geometry(self):
        part=prior.base._box([20,20,10]);parts={'base':part}
        cuts=[{'id':'known-wire-passage','targets':['base'],'min':[4,4,-1],'size':[8,8,12]}]
        result,ledger=repair.apply_passages(parts,cuts)
        self.assertAlmostEqual(part.volume,4000)
        self.assertAlmostEqual(result['base'].volume,3360)
        self.assertAlmostEqual(ledger[0]['removed_volume_mm3'],640)
        with self.assertRaises(ValueError):
            repair.apply_passages(parts,[{'id':'forbidden','targets':['pv-panel-body'],'min':[0,0,0],'size':[1,1,1]}])

    def test_bounded_terminal_does_not_hide_remote_wire_interference(self):
        wire=prior.base._box([20,1,1]);component=prior.base._box([20,3,3],[0,-1,-1])
        terminal=prior.base._box([2,4,4],[-1,-2,-2])
        total,outside=repair.intersection_outside_regions(wire,component,[terminal])
        self.assertAlmostEqual(total,20)
        self.assertGreater(outside,18)

    def test_all_six_known_cases_repair_clearance_and_conserve_inventory(self):
        protocol=json.loads(repair.DEFAULT_PROTOCOL.read_text())
        cases,inventory,base_protocol=repair.resolve_cases(protocol);failures=[]
        self.assertEqual(len(cases),6)
        for case in cases:
            result=repair.build_case(case,inventory,base_protocol['material_density_g_cm3']);report=result['report']
            remaining=[(r['a'],r['b'],r.get('outside_termination_region_mm3',r.get('intersection_mm3')))for r in report['component_pair_checks']+report['printed_material_checks']if not r['pass']]
            print(case['id'],'remaining',remaining,'native_valid',report['all_native_shapes_valid'],flush=True)
            if not report['hard_envelope_pass']or not report['represented_keepouts_pass']:
                failures.append((case['id'],remaining,report['all_native_shapes_valid']))
            self.assertGreater(len(report['repair_regression']['prior_failed_pairs']),0)
            self.assertGreater(report['printed_mass_removed_g'],0)
            self.assertFalse(report['full_installation_pass'])
            self.assertAlmostEqual(report['routes']['camera_csi']['realized_length_mm'],500,places=4)
            self.assertAlmostEqual(report['routes']['gnss_coax']['realized_length_mm'],200,places=4)
            self.assertAlmostEqual(sum(r['counted_payload_nominal_g']for r in result['component_ledger']),
                                   report['mass_properties']['nominal_mass_g'],places=5)
            self.assertGreaterEqual(report['wheel_sweep']['minimum_aabb_gap_mm'],3-1e-6)
        self.assertEqual(failures,[],'Known023 repair regressions must clear all represented geometry before freeze')


if __name__=='__main__':unittest.main()
