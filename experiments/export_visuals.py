"""Export source-verified recorded scenes; the browser does not solve physics."""
import csv
import hashlib
import json
import math
from pathlib import Path
import subprocess

import mujoco
import numpy as np

from experiments.mechanics import BASE, model_xml, traction_margin

LAB = Path(__file__).resolve().parents[1]
RESULTS = LAB / 'results'
TOLERANCE = 1e-9
GEOM_TYPES = {
    int(mujoco.mjtGeom.mjGEOM_PLANE): 'plane',
    int(mujoco.mjtGeom.mjGEOM_BOX): 'box',
    int(mujoco.mjtGeom.mjGEOM_CYLINDER): 'cylinder',
}


def source_reference(path):
    path = Path(path).resolve()
    return {'path': str(path.relative_to(LAB)),
            'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}


def export_mechanics_case(summary, csv_path=None):
    """Rerun the exact controller/steps and reject any mismatch with old evidence."""
    config = {key: summary[key] for key in BASE}
    config['name'] = summary['name']
    csv_path = Path(csv_path or RESULTS / 'mechanics' / (summary['name'] + '.csv'))
    with csv_path.open() as source:
        original = list(csv.DictReader(source))
    model = mujoco.MjModel.from_xml_string(model_xml(config))
    data = mujoco.MjData(model)
    chassis = model.body('chassis').id
    wheel_dofs = [model.jnt_dofadr[model.joint(f'axle{n}').id] for n in range(4)]
    mujoco.mj_forward(model, data)
    start = data.xpos[chassis].copy()
    geometries = []
    for index in range(model.ngeom):
        body = model.body(int(model.geom_bodyid[index])).name or 'world'
        geometries.append({
            'name': model.geom(index).name or f'{body}_geom_{index}',
            'body': body,
            'type': GEOM_TYPES[int(model.geom_type[index])],
            'size': model.geom_size[index].tolist(),
            'rgba': model.geom_rgba[index].tolist(),
            'dynamic': bool(model.geom_bodyid[index] != 0),
        })

    def capture(initial=False):
        orientations = []
        for index in range(model.ngeom):
            wxyz = np.empty(4)
            mujoco.mju_mat2Quat(wxyz, data.geom_xmat[index])
            orientations.append(wxyz[[1, 2, 3, 0]].tolist())
        up = data.xmat[chassis].reshape(3, 3)[:, 2]
        tilt = math.degrees(math.acos(float(np.clip(up[2], -1, 1))))
        return {
            't': float(data.time),
            'pose_time_s': 0. if initial else float(data.time - config['step_s']),
            'p': data.geom_xpos.tolist(), 'q': orientations,
            'chassis': data.xpos[chassis].tolist(),
            'telemetry': {
                'tilt_deg': tilt,
                'wheel_rad_s': float(np.mean(data.qvel[wheel_dofs])),
                'shaft_power_w': float(np.sum(data.ctrl * data.qvel[wheel_dofs])),
            },
        }

    frames = [capture(initial=True)]
    csv_max_error = 0.
    compared = 0
    peak_tilt = 0.
    steps = int(4. / config['step_s'])
    for step in range(steps):
        data.ctrl[:] = (np.clip(.015 * (9 - data.qvel[wheel_dofs]),
                               -config['wheel_torque_limit_nm'],
                               config['wheel_torque_limit_nm'])
                        if config['drive'] else 0)
        mujoco.mj_step(model, data)
        up = data.xmat[chassis].reshape(3, 3)[:, 2]
        peak_tilt = max(peak_tilt, math.degrees(math.acos(float(np.clip(up[2], -1, 1)))))
        if step % 10 == 0:
            frame = capture()
            if compared >= len(original):
                raise ValueError('mechanics fidelity: source CSV has too few rows')
            row = original[compared]
            actual = [frame['t'], *frame['chassis'],
                      *[frame['telemetry'][key] for key in ('tilt_deg', 'wheel_rad_s', 'shaft_power_w')]]
            expected = [float(row[key]) for key in
                        ('t_s', 'x_m', 'y_m', 'z_m', 'tilt_deg', 'wheel_rad_s', 'shaft_power_w')]
            error = float(np.max(np.abs(np.array(actual) - expected)))
            csv_max_error = max(csv_max_error, error)
            if not math.isfinite(error) or error > TOLERANCE:
                raise ValueError(f'mechanics fidelity: {summary["name"]} CSV row {compared}, error {error}')
            compared += 1
            frames.append(frame)
    if compared != len(original):
        raise ValueError('mechanics fidelity: source CSV has extra rows')
    frames.append(capture())
    delta = data.xpos[chassis] - start
    mass = float(np.sum(model.body_mass))
    reproduced = {
        'distance_m': float(delta[0] / max(math.cos(math.radians(config['slope_deg'])), .1)),
        'lateral_m': float(delta[1]), 'peak_tilt_deg': peak_tilt, 'mass_kg': mass,
        'ideal_traction_margin_n': traction_margin(mass, config['slope_deg'], config['friction']),
    }
    summary_max_error = max(abs(reproduced[key] - summary[key]) for key in reproduced)
    if (not math.isfinite(summary_max_error) or summary_max_error > TOLERANCE or
            bool(peak_tilt > 65) != summary['overturned'] or
            bool(np.isfinite(data.qpos).all()) != summary['finite']):
        raise ValueError(f'mechanics fidelity: {summary["name"]} final summary mismatch')
    return {
        'kind': 'mechanics', 'units': 'm', 'up_axis': 'z',
        'geometries': geometries, 'frames': frames, 'config': config,
        'source': {
            'csv': source_reference(csv_path),
            'summary': source_reference(RESULTS / 'mechanics/summary.json'),
            'experiment': source_reference(LAB / 'experiments/mechanics.py'),
            'model_xml_sha256': hashlib.sha256(model_xml(config).encode()).hexdigest(),
            'mujoco_version': mujoco.__version__,
            'timestamp_semantics': (
                'Original CSV labels retained: mj_step advances data.time while geometry/body '
                'poses remain from the beginning of that 0.002 s integration step. pose_time_s '
                'records this native pose time. Initial t=0 is mj_forward at rest; final label '
                't=4 retains the original final summary pose at 3.998 s. No extra post-step '
                'mj_forward is called. Wheel velocity and shaft power are original post-step values.'
            ),
            'limitations': (
                'Uncalibrated generic rigid-body model; independent slide springs and wheel '
                'motors, rigid-cylinder tires, no stock live-axle/steering replica. Suspension '
                'carriers have no native visual geometry; wheel transforms include their motion. '
                'Ground collision plane is infinite; its native size is rendering extent only.'
            ),
        },
        'verification': {'csv_samples_compared': compared, 'csv_max_abs_error': csv_max_error,
                         'summary_max_abs_error': summary_max_error,
                         'absolute_tolerance': TOLERANCE,
                         'summary_fields_compared': list(reproduced)},
    }


def export_navigation_case(csv_path, summary):
    """Copy recorded kinematic states; do not rerun navigation or invent wheel data."""
    csv_path = Path(csv_path)
    with csv_path.open() as source:
        rows = list(csv.DictReader(source))
    mapping = {'t': 't_s', 'x': 'x_m', 'y': 'y_m', 'yaw': 'yaw_rad',
               'steer': 'steer_rad', 'cross_track_m': 'cross_track_m',
               'fix_age_s': 'fix_age_s', 'speed_m_s': 'speed_m_s'}
    frames = [{target: float(row[original]) for target, original in mapping.items()} for row in rows]
    tx = np.linspace(0, 9, 1801)
    path = np.column_stack((tx, .15 * np.sin(tx / .8), np.zeros_like(tx))).tolist()
    return {
        'kind': 'navigation', 'units': 'm', 'up_axis': 'z',
        'frames': frames, 'path': path,
        'wheelbase_m': .155, 'tire_radius_m': .03, 'track_m': .11,
        'source': {
            'csv': source_reference(csv_path),
            'summary': source_reference(RESULTS / 'drive_navigation/summary.json'),
            'experiment': source_reference(LAB / 'experiments/drive_navigation.py'),
            'timestamp_semantics': (
                'Exact CSV labels and states copied. The original loop logs post-update pose '
                'under the step-start label, so label 0 already includes its first 0.02 s update. '
                'The replay does not relabel, extrapolate or add a fictitious initial rest frame.'
            ),
            'limitations': (
                'Kinematic recorded-state replay, not browser contact physics or hardware data. '
                'Ideal yaw/odometry, illustrative per-axis Gaussian GNSS sigma, instantaneous '
                'commanded stops. Vertical curve residual is not perpendicular route distance. '
                'Wheel spin, chassis pitch/roll, suspension and tire contact were not recorded; '
                'any displayed vehicle solids are explanatory rendering geometry only.'
            ),
        },
        'summary': summary,
    }


def export_all(output_dir=RESULTS / 'visuals'):
    output_dir = Path(output_dir)
    mechanics = json.loads((RESULTS / 'mechanics/summary.json').read_text())
    navigation = json.loads((RESULTS / 'drive_navigation/summary.json').read_text())['navigation']
    commit = subprocess.check_output(['git', '-C', str(LAB), 'rev-parse', 'HEAD'], text=True).strip()
    manifest = {
        'schema_version': 1,
        'provenance': {
            'lab_commit_at_export': commit,
            'source_identity': 'Per-file SHA-256 hashes identify actual inputs; commit alone does not identify uncommitted files.',
            'exporter': source_reference(Path(__file__)),
            'mechanics_experiment': source_reference(LAB / 'experiments/mechanics.py'),
            'navigation_experiment': source_reference(LAB / 'experiments/drive_navigation.py'),
            'mujoco_version': mujoco.__version__,
            'playback': 'Recorded replay; interpolation is visual, not a new physics simulation.',
            'mechanics_sample_timing': 'Original 50 Hz CSV labels plus initial 0 and final 4 s; see per-frame pose_time_s for native 2 ms pose offset.',
            'quaternion_order': 'xyzw',
        },
        'mechanics': [], 'navigation': [],
    }

    def save(relative, content):
        destination = output_dir / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(json.dumps(content, separators=(',', ':'), allow_nan=False) + '\n')

    for summary in mechanics:
        case_id = summary['name']
        if case_id.startswith('grade'):
            group = 'Climb'
            label = f'{summary["slope_deg"]}° uphill · friction {summary["friction"]}'
        elif case_id.startswith('root'):
            group = 'Root'
            label = f'{summary["obstacle_m"] * 1000:g} mm root'
        else:
            group = 'Cross-slope'
            label = f'{summary["side_slope_deg"]}° cross-slope · payload height {summary["payload_height_m"] * 1000:g} mm'
        relative = f'mechanics/{case_id}.json'
        save(relative, export_mechanics_case(summary))
        manifest['mechanics'].append({'id': case_id, 'label': label, 'file': relative,
                                      'duration_s': 4., 'group': group, 'summary': summary})
    for summary in navigation:
        case_id = f'nav_sigma_{summary["noise_sigma_m"]}_drop_{summary["dropout"]}'
        relative = f'navigation/{case_id}.json'
        replay = export_navigation_case(RESULTS / 'drive_navigation' / (case_id + '.csv'), summary)
        save(relative, replay)
        manifest['navigation'].append({
            'id': case_id,
            'label': f'GNSS σ {summary["noise_sigma_m"]:g} m · ' + ('3 s fix dropout' if summary['dropout'] else 'no dropout'),
            'file': relative, 'duration_s': replay['frames'][-1]['t'],
            'group': 'Fix dropout' if summary['dropout'] else 'GNSS noise', 'summary': summary,
        })
    save('manifest.json', manifest)
    return manifest


if __name__ == '__main__':
    exported = export_all()
    print(f'Exported {len(exported["mechanics"])} verified MuJoCo and {len(exported["navigation"])} recorded navigation replays.')
