"""Limiting/synthetic checks only: never executes the production case matrix."""
import importlib
import importlib.util
import json
import math

import mujoco
import numpy as np
import pytest


def module():
    assert importlib.util.find_spec('experiments.loaded_crawler'), 'loaded study module is missing'
    return importlib.import_module('experiments.loaded_crawler')


@pytest.fixture
def payload():
    return dict(nominal_payload_kg=.314, conservative_payload_kg=.472,
                payload_size_m=[.18, .115, .065], payload_com_chassis_m=[0., 0., .10],
                payload_box_center_chassis_m=[.012,-.008,.11],
                provenance={'kind': 'synthetic_test_only'})


def test_matrix_is_dynamic_unique_and_declared(payload):
    lab = module()
    cases = lab.generate_cases(payload)
    assert len(cases) == 336
    assert len({c['name'] for c in cases}) == len(cases)
    grades = [c for c in cases if c['group'] == 'grade']
    assert len(grades) == 216
    assert {c['payload_kg'] for c in grades} == {0., .2, .314, .472, .65, .8}
    assert {c['base_mass_kg'] for c in grades} == {.35, .6, .84}
    assert all(c['payload_size_m'] == payload['payload_size_m'] for c in cases)
    assert {c['group'] for c in cases} == {'grade', 'cross_slope', 'offset', 'root', 'reverse'}
    payload['nominal_payload_kg'] = payload['conservative_payload_kg'] = .65
    assert len([c for c in lab.generate_cases(payload) if c['group'] == 'grade']) == 144


def test_unknown_payload_values_are_rejected(payload, tmp_path):
    lab = module()
    for key in ['nominal_payload_kg', 'payload_size_m', 'payload_com_chassis_m', 'payload_box_center_chassis_m']:
        bad = dict(payload, **{key: None})
        path = tmp_path / 'payload.json'
        path.write_text(json.dumps(bad))
        with pytest.raises(ValueError):
            lab.load_payload(path)


def test_mass_cg_gravity_and_positive_inertia(payload):
    lab = module()
    for base in [.35, .6, .84]:
        c = dict(base_mass_kg=base, payload_kg=.472,
                 payload_size_m=payload['payload_size_m'], payload_com_chassis_m=[.025, .02, .1])
        model = mujoco.MjModel.from_xml_string(lab.model_xml(c))
        data = mujoco.MjData(model)
        mujoco.mj_forward(model, data)
        check = lab.static_check(model, data, c)
        assert check['mass_error_kg'] < 1e-12
        assert check['cg_error_m'] < 1e-12
        assert check['positive_inertia']
        assert np.all(model.body_inertia[1:] > 0)
        assert np.allclose(model.geom('payload_collision').size, np.asarray(payload['payload_size_m']) / 2)
        assert np.allclose(model.body('payload').ipos, [0,0,0])
        assert math.isclose(sum(model.body_mass), base + .472, abs_tol=1e-12)
        assert math.isclose(data.qfrc_bias[2], (base + .472) * 9.81, rel_tol=1e-12)
        expected_z = .055 + (-.24 * .025 + .472 * .1) / (base + .472)
        assert math.isclose(check['analytic_cg_world_m'][2], expected_z, abs_tol=1e-12)
    with pytest.raises(ValueError, match='positive chassis'):
        lab.model_xml(dict(base_mass_kg=.24))


def test_zero_payload_omits_fictitious_inertia():
    lab = module()
    model = mujoco.MjModel.from_xml_string(lab.model_xml(dict(payload_kg=0.)))
    assert math.isclose(sum(model.body_mass), .84, abs_tol=1e-12)
    assert 'payload' not in [model.body(i).name for i in range(model.nbody)]


def test_zero_drive_flat_rest_and_mirror_symmetry():
    lab = module()
    result, rows = lab.simulate_case(dict(payload_kg=.3, drive=False), duration=.5)
    assert result['finite']
    assert abs(result['signed_progress_m']) < .005
    assert abs(result['cross_slope_drift_m']) < .005
    assert result['actuator_saturation_fraction'] == 0
    assert abs(rows[-1]['roll_deg']) < 1e-6
    normal_load = sum(rows[-1][f'normal_force_wheel_{n}_n'] for n in range(4))
    assert math.isclose(normal_load, result['total_mass_kg'] * 9.81, rel_tol=.05)
    mirrored_cg = []
    for side, y in [(15,.02),(-15,-.02)]:
        c = dict(side_slope_deg=side, payload_com_chassis_m=[0,y,.1], drive=False)
        model = mujoco.MjModel.from_xml_string(lab.model_xml(c))
        data = mujoco.MjData(model)
        mujoco.mj_forward(model, data)
        mirrored_cg.append(lab.static_check(model, data, c)['analytic_cg_world_m'])
    assert np.allclose(mirrored_cg[0], np.asarray(mirrored_cg[1]) * [1,-1,1], atol=1e-12)
    left, _ = lab.simulate_case(dict(side_slope_deg=15, payload_com_chassis_m=[0,.02,.1], drive=False), duration=.15)
    right, _ = lab.simulate_case(dict(side_slope_deg=-15, payload_com_chassis_m=[0,-.02,.1], drive=False), duration=.15)
    # Discrete contact ordering need not be bitwise mirror symmetric.
    # Bound response differences to0.1degree and0.1mm in this short rest limit.
    assert math.isclose(left['peak_tilt_deg'], right['peak_tilt_deg'], abs_tol=.1)
    assert math.isclose(left['cross_slope_drift_m'], -right['cross_slope_drift_m'], abs_tol=.0001)


def test_signed_progress_and_rollback_criterion():
    lab = module()
    result, rows = lab.simulate_case(dict(command_rad_s=-9., drive_duration_s=.15), duration=.2)
    assert result['signed_progress_m'] < 0
    assert result['outcome'] == 'rollback_or_reverse'
    assert rows[0]['t_s'] <= .0021
    assert all(r['actuator_0_nm'] == 0 for r in rows if r['t_s'] > .152)
    assert 'normal_force_wheel_0_n' in rows[0]
    assert 'quat_w' in rows[0]


def test_inversion_requires_consecutive_duration():
    lab = module()
    assert lab.longest_inversion_s([1, -1, -1, 1, -1], .2) == pytest.approx(.4)
    assert lab.longest_inversion_s([-1, -1, -1], .2) >= .5


def test_recorded_preview_is_self_contained(payload, tmp_path):
    lab = module()
    result, rows = lab.simulate_case(dict(name='synthetic_rest', payload_kg=.3, drive=False), duration=.02)
    lab.write_preview(tmp_path, [result], {'synthetic_rest': rows})
    html = (tmp_path / 'preview.html').read_text()
    assert 'synthetic_rest' in html and '<canvas' in html
    assert 'Recorded simulation' in html
    assert 'https://' not in html and 'src=' not in html
    assert (tmp_path / 'poster.png').is_file()


def test_distinct_bbox_center_preserves_cg_and_transforms_geometry(payload):
    lab = module()
    cases = lab.generate_cases(payload)
    nominal = next(c for c in cases if c['name'] == 'grade_b0.6_cad_nominal_s20_mu0.6')
    assert nominal['payload_box_center_chassis_m'] == payload['payload_box_center_chassis_m']
    model = mujoco.MjModel.from_xml_string(lab.model_xml(nominal))
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    chassis = model.body('chassis').id
    rotation = data.xmat[chassis].reshape(3,3)
    com = np.asarray(payload['payload_com_chassis_m'])
    center = np.asarray(payload['payload_box_center_chassis_m'])
    assert np.allclose(model.geom('payload_collision').pos, center-com, atol=1e-12)
    assert np.allclose(data.geom_xpos[model.geom('payload_collision').id], data.xpos[chassis]+rotation@center, atol=1e-12)
    assert np.allclose(data.xipos[model.body('payload').id], data.xpos[chassis]+rotation@com, atol=1e-12)
    assert lab.static_check(model, data, nominal)['cg_error_m'] < 1e-12
    centered = dict(nominal, payload_box_center_chassis_m=list(com))
    centered_model = mujoco.MjModel.from_xml_string(lab.model_xml(centered))
    assert np.allclose(model.body_inertia, centered_model.body_inertia, atol=1e-12)
    assert np.allclose(model.body_mass, centered_model.body_mass, atol=1e-12)
    for case_name, expected_com, expected_center in [
        ('cross_slope_b0.6_cad_conservative_zplus0.1_side35', com+[0,0,.1], center+[0,0,.1]),
        ('cross_slope_b0.6_cad_conservative_zplus0.1_side-35', com*[1,-1,1]+[0,0,.1], center*[1,-1,1]+[0,0,.1]),
        ('offset_b0.6_cad_conservative_x0.025_y0_s20', com+[.025,0,0], center+[.025,0,0])]:
        case = next(c for c in cases if c['name'] == case_name)
        assert np.allclose(case['payload_com_chassis_m'], expected_com, atol=1e-12)
        assert np.allclose(case['payload_box_center_chassis_m'], expected_center, atol=1e-12)
