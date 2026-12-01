"""Check recorded replays against source traces, not just their JSON shape."""
import csv
import hashlib
import importlib
import importlib.util
import json
from pathlib import Path

import mujoco
import numpy as np
import pytest

LAB = Path(__file__).resolve().parents[1]


def exporter():
    assert importlib.util.find_spec('experiments.export_visuals') is not None, (
        'A faithful recorded-scene exporter has not been implemented yet'
    )
    return importlib.import_module('experiments.export_visuals')


@pytest.fixture(scope='module')
def exports(tmp_path_factory):
    output = tmp_path_factory.mktemp('visual-replays')
    exporter().export_all(output)
    return output, json.loads((output / 'manifest.json').read_text())


def test_exports_all_original_mechanics_and_navigation_cases(exports):
    output, manifest = exports
    source = json.loads((LAB / 'results/mechanics/summary.json').read_text())
    assert manifest['schema_version'] == 1
    assert {case['id'] for case in manifest['mechanics']} == {case['name'] for case in source}
    assert len(manifest['mechanics']) == 21
    assert len(manifest['navigation']) == 8
    assert {case['group'] for case in manifest['mechanics']} == {'Climb', 'Root', 'Cross-slope'}
    assert all((output / entry['file']).is_file() for kind in ('mechanics', 'navigation') for entry in manifest[kind])


def test_every_original_mechanics_csv_sample_is_preserved(exports):
    output, manifest = exports
    for entry in manifest['mechanics']:
        replay = json.loads((output / entry['file']).read_text())
        frames = replay['frames']
        original = list(csv.DictReader((LAB / f'results/mechanics/{entry["id"]}.csv').open()))
        assert len(frames) == len(original) + 2 == 202
        assert frames[0]['t'] == 0
        assert frames[-1]['t'] == pytest.approx(4)
        assert frames[-1]['pose_time_s'] == pytest.approx(3.998)
        for frame, row in zip(frames[1:-1], original):
            assert frame['t'] == pytest.approx(float(row['t_s']), abs=1e-12)
            np.testing.assert_allclose(frame['chassis'], [float(row[x]) for x in ('x_m', 'y_m', 'z_m')], atol=1e-10, rtol=0)
            for field in ('tilt_deg', 'wheel_rad_s', 'shaft_power_w'):
                assert frame['telemetry'][field] == pytest.approx(float(row[field]), abs=1e-9)
        assert replay['verification']['csv_samples_compared'] == 200
        assert replay['verification']['summary_max_abs_error'] < 1e-9


def test_geometry_poses_and_xyzw_quaternions_are_native_mujoco_values(exports):
    output, manifest = exports
    from experiments.mechanics import model_xml
    replay = json.loads((output / manifest['mechanics'][0]['file']).read_text())
    model = mujoco.MjModel.from_xml_string(model_xml(replay['config']))
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    assert len(replay['geometries']) == model.ngeom == 7
    assert [g['type'] for g in replay['geometries']].count('cylinder') == 4
    for index, geometry in enumerate(replay['geometries']):
        np.testing.assert_allclose(geometry['size'], model.geom_size[index])
        np.testing.assert_allclose(replay['frames'][0]['p'][index], data.geom_xpos[index], atol=1e-12)
        expected_wxyz = np.empty(4)
        mujoco.mju_mat2Quat(expected_wxyz, data.geom_xmat[index])
        np.testing.assert_allclose(replay['frames'][0]['q'][index], expected_wxyz[[1, 2, 3, 0]], atol=1e-12)
        assert geometry['dynamic'] == (model.geom_bodyid[index] != 0)
    wheels = [i for i, g in enumerate(replay['geometries']) if g['type'] == 'cylinder']
    assert any(not np.allclose(replay['frames'][0]['q'][i], replay['frames'][10]['q'][i]) for i in wheels)
    assert any(abs((replay['frames'][0]['p'][i][2] - replay['frames'][0]['chassis'][2]) -
                   (replay['frames'][10]['p'][i][2] - replay['frames'][10]['chassis'][2])) > 1e-4 for i in wheels)
    for entry in manifest['mechanics']:
        replay = json.loads((output / entry['file']).read_text())
        assert len(replay['geometries']) == (8 if entry['group'] == 'Root' else 7)
        for frame in replay['frames']:
            assert np.isfinite(frame['p']).all()
            np.testing.assert_allclose(np.linalg.norm(frame['q'], axis=1), 1, atol=1e-12)


def test_navigation_replays_copy_every_recorded_field_without_invented_wheel_roll(exports):
    output, manifest = exports
    fields = ('t', 'x', 'y', 'yaw', 'cross_track_m', 'steer', 'fix_age_s', 'speed_m_s')
    for entry in manifest['navigation']:
        replay = json.loads((output / entry['file']).read_text())
        source = np.loadtxt(LAB / replay['source']['csv']['path'], delimiter=',', skiprows=1)
        assert len(replay['frames']) == 2000
        np.testing.assert_array_equal([[f[k] for k in fields] for f in replay['frames']], source)
        assert replay['frames'][0]['t'] == 0
        assert replay['frames'][-1]['t'] == pytest.approx(39.98)
        assert replay['wheelbase_m'] == .155
        assert replay['tire_radius_m'] == .03
        assert replay['track_m'] == .11
        assert 'kinematic' in replay['source']['limitations'].lower()
        assert all('wheel_roll' not in f for f in replay['frames'])
        path = np.array(replay['path'])
        np.testing.assert_allclose(path[:, 1], .15*np.sin(path[:, 0]/.8), atol=1e-12)


def test_replays_retain_real_source_hashes(exports):
    output, manifest = exports
    for kind in ('mechanics', 'navigation'):
        for entry in manifest[kind]:
            replay = json.loads((output / entry['file']).read_text())
            for key in ('csv', 'summary', 'experiment'):
                reference = replay['source'][key]
                assert reference['sha256'] == hashlib.sha256((LAB / reference['path']).read_bytes()).hexdigest()


def test_modified_original_trace_is_rejected_instead_of_published(tmp_path):
    module = exporter()
    summary = json.loads((LAB / 'results/mechanics/summary.json').read_text())[0]
    original = (LAB / f'results/mechanics/{summary["name"]}.csv').read_text()
    lines = original.splitlines()
    fields = lines[2].split(',')
    fields[1] = str(float(fields[1]) + .01)
    lines[2] = ','.join(fields)
    altered = tmp_path / 'altered.csv'
    altered.write_text('\n'.join(lines) + '\n')
    with pytest.raises(ValueError, match='fidelity'):
        module.export_mechanics_case(summary, csv_path=altered)
