"""Headless 3-D renditions of actual exported poses, not MuJoCo UI screenshots."""
import hashlib
import json
import math
import os
from pathlib import Path

os.environ.setdefault('MPLCONFIGDIR', '/tmp/crawler-mpl')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import numpy as np
from scipy.spatial.transform import Rotation

LAB = Path(__file__).resolve().parents[1]
VISUALS = LAB / 'results/visuals'
INK = '#18362e'
BACK = '#f1f4ee'


def reference(path):
    return {'path': str(path.relative_to(LAB)),
            'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}


def surface(ax, kind, size, position, quat, color, plane_center=None):
    rotation = Rotation.from_quat(quat)
    position = np.asarray(position)
    if kind == 'plane':
        center = rotation.inv().apply(np.asarray(plane_center)-position)
        local = np.array([[center[0]+x, center[1]+y, 0]
                          for x, y in [(-1.4, -1.4), (1.4, -1.4), (1.4, 1.4), (-1.4, 1.4)]])
        faces = [rotation.apply(local)+position]
    elif kind == 'box':
        vertices = np.array([[x*size[0], y*size[1], z*size[2]]
                             for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)])
        world = rotation.apply(vertices)+position
        faces = [world[i] for i in [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1],
                                   [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]]]
    elif kind == 'cylinder':
        angles = np.linspace(0, 2*np.pi, 49)[:-1]
        circle = np.column_stack((size[0]*np.cos(angles), size[0]*np.sin(angles)))
        vertices = np.vstack((np.column_stack((circle, np.full(48, -size[1]))),
                              np.column_stack((circle, np.full(48, size[1])))))
        world = rotation.apply(vertices)+position
        faces = [world[:48][::-1], world[48:]]
        faces.extend(world[[i, (i+1) % 48, (i+1) % 48+48, i+48]] for i in range(48))
    else:
        raise ValueError(f'Unsupported recorded geometry {kind}')
    collection = Poly3DCollection(faces, facecolors=color, edgecolors='#162c2640',
                                 linewidths=.45 if kind != 'cylinder' else .15,
                                 shade=True, zsort='average')
    # Agg's single-polygon depth key misorders an oversized ground plane. Keep
    # the supporting plane behind solids; sort the small solids toward camera.
    view = np.array([math.cos(math.radians(25))*math.cos(math.radians(135)),
                     math.cos(math.radians(25))*math.sin(math.radians(135)),
                     math.sin(math.radians(25))])
    collection.set_zorder(-10 if kind == 'plane' else 10+float(np.dot(position, view)))
    ax.add_collection3d(collection)


def canvas(title, subtitle):
    fig = plt.figure(figsize=(9.6, 6), dpi=150, facecolor=BACK)
    ax = fig.add_axes([.03, .10, .94, .76], projection='3d', facecolor=BACK)
    fig.text(.055, .935, title, fontsize=20, color=INK, weight='bold')
    fig.text(.055, .890, subtitle, fontsize=10, color='#42584f')
    ax.set_proj_type('persp', focal_length=1)
    ax.computed_zorder = False
    ax.view_init(elev=25, azim=135)
    ax.set_axis_off()
    return fig, ax


def camera(ax, center, extent=.30):
    x, y, z = center
    ax.set_xlim(x-extent, x+extent)
    ax.set_ylim(y-extent, y+extent)
    ax.set_zlim(z-.13, z+.20)
    ax.set_box_aspect((2*extent, 2*extent, .33))


def render_mechanics(name, case, requested_time, output):
    path = VISUALS / 'mechanics' / (case+'.json')
    replay = json.loads(path.read_text())
    index = min(range(len(replay['frames'])), key=lambda i: abs(replay['frames'][i]['t']-requested_time))
    frame = replay['frames'][index]
    if name == 'crawler':
        title = 'A 20 mm obstacle, in the contact model'
        details = 'Rigid cylinders · assumed 1.04 kg · independent suspension surrogate'
    else:
        title = 'Raised payload on a 25° cross-slope'
        details = 'Payload center 140 mm above body origin · tipping case retained'
    fig, ax = canvas(title, details)
    for i, geometry in enumerate(replay['geometries']):
        surface(ax, geometry['type'], geometry['size'], frame['p'][i], frame['q'][i],
                geometry['rgba'], plane_center=frame['chassis'])
    camera(ax, frame['chassis'], .24)
    fig.text(.055, .075,
             f'POSE {frame["pose_time_s"]:.3f} s   /   CSV LABEL {frame["t"]:.3f} s'
             f'     ·     WORLD TILT {frame["telemetry"]["tilt_deg"]:.1f}°',
             fontsize=10, color=INK, weight='bold')
    fig.text(.055, .035, '3-D rendition from exported native MuJoCo poses · uncalibrated model',
             fontsize=9, color='#53675d')
    filename = name+'.png'
    fig.savefig(output/filename, dpi=150, facecolor=BACK)
    plt.close(fig)
    return {
        'file': filename, 'case': case, 'requested_time_s': requested_time,
        'frame_index': index, 't_label_s': frame['t'], 'pose_time_s': frame['pose_time_s'],
        'camera': {'lookat': frame['chassis'], 'matplotlib_elevation_deg': 25,
                   'azimuth_deg': 135, 'extent_m': .24, 'projection': 'perspective'},
        'sources': [reference(path), replay['source']['csv'], replay['source']['experiment']],
        'limitations': replay['source']['limitations'],
        'image_sha256': hashlib.sha256((output/filename).read_bytes()).hexdigest(),
    }


def render_navigation(output):
    path = VISUALS/'navigation/nav_sigma_0.5_drop_True.json'
    replay = json.loads(path.read_text())
    index = min(range(len(replay['frames'])), key=lambda i: abs(replay['frames'][i]['t']-16.))
    frame = replay['frames'][index]
    position = np.array([frame['x'], frame['y'], .055])
    fig, ax = canvas('Planned route and recorded navigation',
                     'Illustrative GNSS σ = 0.5 m per axis · fix dropout · kinematic replay')
    surface(ax, 'plane', [10, 10, .1], [0, 0, 0], [0, 0, 0, 1], '#dce5d6', plane_center=position)
    planned = np.array(replay['path'])
    recorded = np.array([[f['x'], f['y'], .003] for f in replay['frames']])
    near_plan = np.abs(planned[:, 0]-frame['x']) < .9
    near_record = np.abs(recorded[:, 0]-frame['x']) < .9
    ax.plot(*planned[near_plan].T, color='#a97313', linewidth=3, linestyle='--', label='Planned route')
    ax.plot(*recorded[near_record].T, color='#167894', linewidth=2.5, label='Recorded path')
    yaw = Rotation.from_euler('z', frame['yaw'])
    surface(ax, 'box', [.085, .043, .018], position, yaw.as_quat(), '#2f6550')
    # A simple display footprint: yaw/steer are recorded; no wheel roll is inferred.
    for front, side in [(1, 1), (1, -1), (-1, 1), (-1, -1)]:
        center = position+yaw.apply([front*replay['wheelbase_m']/2, side*replay['track_m']/2, -.025])
        orientation = (Rotation.from_euler('z', frame['yaw']+(frame['steer'] if front == 1 else 0)) *
                       Rotation.from_euler('x', np.pi/2))
        surface(ax, 'cylinder', [.03, .01, 0], center, orientation.as_quat(), '#353c36')
    camera(ax, position, .55)
    ax.legend(loc='lower right', frameon=False, fontsize=9)
    inset = fig.add_axes([.695, .66, .25, .16], facecolor='#ffffffdd')
    inset.plot(planned[:, 0], planned[:, 1], '--', color='#a97313', linewidth=1.2)
    inset.plot(recorded[:, 0], recorded[:, 1], color='#167894', linewidth=1.1)
    inset.scatter([frame['x']], [frame['y']], c=INK, s=18, zorder=5)
    inset.set_title('Whole recorded route', fontsize=8, color=INK)
    inset.tick_params(labelsize=7, colors='#53675d')
    for spine in inset.spines.values():
        spine.set_color('#aebeb2')
    fig.text(.055, .075,
             f'CSV LABEL {frame["t"]:.2f} s     ·     FIX AGE {frame["fix_age_s"]:.2f} s'
             f'     ·     COMMANDED SPEED {frame["speed_m_s"]:.2f} m/s',
             fontsize=10, color=INK, weight='bold')
    fig.text(.055, .035, 'Recorded x/y, yaw and steering · explanatory vehicle geometry · no contact physics or wheel-roll data',
             fontsize=8.5, color='#53675d')
    fig.savefig(output/'navigation.png', dpi=150, facecolor=BACK)
    plt.close(fig)
    return {
        'file': 'navigation.png', 'case': path.stem, 'requested_time_s': 16.,
        'frame_index': index, 't_label_s': frame['t'],
        'camera': {'lookat': position.tolist(), 'matplotlib_elevation_deg': 25,
                   'azimuth_deg': 135, 'extent_m': .55, 'projection': 'perspective'},
        'sources': [reference(path), replay['source']['csv'], replay['source']['experiment']],
        'limitations': replay['source']['limitations'],
        'wheel_roll': 'not recorded; not estimated or animated',
        'image_sha256': hashlib.sha256((output/'navigation.png').read_bytes()).hexdigest(),
    }


def render_posters(output=VISUALS/'posters'):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    manifest = {
        'schema_version': 1,
        'renderer': 'Matplotlib Agg: 3-D renditions of recorded geometry and poses',
        'matplotlib_version': matplotlib.__version__,
        'size_px': [1440, 900], 'cylinder_segments': 48,
        'native_gl_attempt': {
            'backend': 'MuJoCo 4.0.1 CGL', 'successful': False,
            'requested_size_px': [1440, 900],
            'error': 'mujoco.cgl.cgl.CGLError: invalid CoreGraphics connection (CGLChoosePixelFormat)',
            'fallback': 'Headless Matplotlib Agg; exported native world transforms retained.',
        },
        'renderer_source': reference(Path(__file__)),
        'posters': {
            'crawler': render_mechanics('crawler', 'root_0.02', 1.6, output),
            'rollover': render_mechanics('rollover', 'cross_25_payload_0.14', 2.4, output),
            'navigation': render_navigation(output),
        },
    }
    (output/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    return manifest


if __name__ == '__main__':
    manifest = render_posters()
    print('Rendered '+', '.join(manifest['posters'])+' posters from recorded poses.')
