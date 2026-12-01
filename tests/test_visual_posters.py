import hashlib
import importlib
import importlib.util
import json
from pathlib import Path

from PIL import Image
import numpy as np
import pytest

LAB = Path(__file__).resolve().parents[1]


def test_posters_use_recorded_frames_and_retain_honest_renderer_provenance(tmp_path):
    assert importlib.util.find_spec('experiments.render_visual_posters') is not None, (
        'Recorded-pose poster renderer is not implemented'
    )
    module = importlib.import_module('experiments.render_visual_posters')
    manifest = module.render_posters(tmp_path)
    assert set(manifest['posters']) == {'crawler', 'rollover', 'navigation'}
    assert 'CoreGraphics' in manifest['native_gl_attempt']['error']
    assert manifest['renderer'] == 'Matplotlib Agg: 3-D renditions of recorded geometry and poses'
    for name, entry in manifest['posters'].items():
        image = tmp_path / entry['file']
        with Image.open(image) as poster:
            assert poster.size == (1440, 900)
            assert poster.getextrema()[0][0] < poster.getextrema()[0][1]
            # The pale terrain polygon must not hide all actual vehicle solids.
            scene = np.asarray(poster.convert('RGB'))[200:780, 250:1150]
            assert np.sum(np.max(scene, axis=2) < 85) > 200
        assert entry['image_sha256'] == hashlib.sha256(image.read_bytes()).hexdigest()
        for source in entry['sources']:
            assert source['sha256'] == hashlib.sha256((LAB/source['path']).read_bytes()).hexdigest()
        if name != 'navigation':
            replay = json.loads((LAB/entry['sources'][0]['path']).read_text())
            frame = replay['frames'][entry['frame_index']]
            assert entry['t_label_s'] == frame['t']
            assert entry['pose_time_s'] == frame['pose_time_s']
            assert entry['requested_time_s'] == (1.6 if name == 'crawler' else 2.4)
            assert entry['t_label_s'] == pytest.approx(entry['requested_time_s'] + .002)
        else:
            assert 'kinematic' in entry['limitations'].lower()
            assert entry['wheel_roll'] == 'not recorded; not estimated or animated'
