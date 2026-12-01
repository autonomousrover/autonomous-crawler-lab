import csv
import numpy as np
from experiments.mission import replay_power, run

def test_replay_preserves_cumulative_motor_energy(tmp_path):
    file=tmp_path/'drive.csv'
    with file.open('w') as f:
        w=csv.writer(f);w.writerow(['t_s','input_energy_j']);w.writerows([[0,0],[1,2],[2,8]])
    power=replay_power(file)
    assert np.allclose(power,[2,6])
    assert sum(power)==8

def test_mission_uses_current_trace_hashes_and_explicit_cases(tmp_path):
    result=run(tmp_path)
    assert len(result['scenarios'])==12
    assert all(len(v)==64 for v in result['trace_sha256'].values())
    assert all(abs(x['balance_error_wh'])<1e-8 for x in result['scenarios'])
