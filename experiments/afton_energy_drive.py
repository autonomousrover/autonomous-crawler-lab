"""Uncalibrated, quasi-static Afton drive/energy sensitivities.

Distances are horizontal DNR chainage, speeds are horizontal chainage per second.
This module does not validate the crawler, terrain contact, steering or parking.
The four effective geared wheel actuators and their DC current/torque relation
are assumptions, not specifications of the provisional Redcat motor/gearing.
"""
from __future__ import annotations

from bisect import bisect_left
import json
import math
from pathlib import Path

G = 9.81
DEFAULTS = dict(wheel_radius_m=.03, rolling_resistance=.08, friction=.6,
                wheel_stall_torque_nm=.08, wheel_no_load_speed_rad_s=9.,
                motor_no_load_w=.6, motor_stall_w=12., wheel_count=4)


def load_route(root: Path) -> list[dict]:
    """Read official profile and attach nearest replay body-normal orientation.

    ``normal_enu`` is [east, north, up] in the DEM's projected metre frame;
    replay rotation_columns[6:9] is its body +Z axis in that same ENU frame.
    ``slope_rad`` defaults to the recorded central 5 m grade window. Raw
    forward-segment slopes are exposed separately, with the last repeated.
    Neither normal nor grade establishes wheel-scale contact or clearance.
    """
    root = Path(root)
    base = root / 'results/afton'
    profile = json.loads((base/'terrain/terrain_pipeline.json').read_text())['route']
    poses = json.loads((base/'mission.json').read_text())['rows']
    if len(profile) < 2 or not poses:
        raise ValueError('route needs two stations and a nonempty replay')
    distances = [float(row['station_m']) for row in profile]
    heights = [float(row['elevation_m']) for row in profile]
    if (not all(math.isfinite(x) for x in distances + heights) or
            any(b <= a for a, b in zip(distances, distances[1:]))):
        raise ValueError('profile must have finite elevations and increasing chainage')
    pose_s = [float(row['distance_m']) for row in poses]
    if any(b < a for a, b in zip(pose_s, pose_s[1:])):
        raise ValueError('replay chainage must be monotonic')
    raw = [math.atan2(z1-z0, s1-s0) for s0, s1, z0, z1 in
           zip(distances, distances[1:], heights, heights[1:])]
    raw.append(raw[-1])
    result = []
    for row, s, z, slope in zip(profile, distances, heights, raw):
        index = bisect_left(pose_s, s)
        candidates = [i for i in (index-1, index) if 0 <= i < len(poses)]
        nearest = min(candidates, key=lambda i: abs(pose_s[i]-s))
        normal = list(map(float, poses[nearest]['rotation_columns'][6:9]))
        length = math.sqrt(sum(x*x for x in normal))
        if len(normal) != 3 or not math.isfinite(length) or length <= 0:
            raise ValueError('replay normal must have three finite nonzero components')
        normal = [x/length for x in normal]
        smooth = math.atan(float(row['grade_5m_pct']) / 100)
        if not math.isfinite(smooth):
            raise ValueError('smoothed grade must be finite')
        result.append(dict(s_m=s, z_m=z, slope_rad=smooth,
                           slope_smoothed_rad=smooth, slope_raw_rad=slope,
                           normal_enu=normal))
    return result


def drive_point(slope_rad: float, speed_m_s: float, mass_kg: float,
                params: dict) -> dict:
    """Solve bounded four-wheel effective DC drive at one route point.

    The torque-speed line determines maximum surface speed under load. Current
    fraction q=required wheel torque / effective stall torque gives electrical
    draw P0+(Pstall-P0)*q. Reported efficiency is the resulting shaft/input ratio,
    not an additional loss multiplier. Slip has zero route progress and current
    for the traction-limited wheel load; wheel spin/soil losses are unresolved.
    Stall draws Pstall with zero shaft work. A zero command leaves P0 background
    draw and does not imply a brake; mission parking must be accounted separately.
    Downhill propulsion clamps at zero; no regenerative braking is modeled.
    """
    p = DEFAULTS | params
    values = [slope_rad, speed_m_s, mass_kg, *p.values()]
    if not all(isinstance(x, (int, float)) and math.isfinite(x) for x in values):
        raise ValueError('drive inputs must be finite numeric values')
    if mass_kg <= 0 or speed_m_s < 0 or abs(slope_rad) >= math.pi/2:
        raise ValueError('mass positive, speed nonnegative, slope within +/-90 degrees required')
    if any(p[k] <= 0 for k in ('wheel_radius_m', 'wheel_stall_torque_nm',
                               'wheel_no_load_speed_rad_s', 'wheel_count')):
        raise ValueError('wheel geometry and effective motor limits must be positive')
    if (p['rolling_resistance'] < 0 or p['friction'] < 0 or
            p['motor_no_load_w'] < 0 or p['motor_stall_w'] < p['motor_no_load_w']):
        raise ValueError('nonnegative losses/friction and Pstall >= P0 required')
    cosine = math.cos(slope_rad)
    required = max(0., mass_kg*G*(math.sin(slope_rad)+p['rolling_resistance']*cosine))
    traction = p['friction']*mass_kg*G*cosine
    stall_force = p['wheel_count']*p['wheel_stall_torque_nm']/p['wheel_radius_m']
    load = required/stall_force
    available = min(traction, stall_force)
    status = 'driving'
    speed = speed_m_s
    current_fraction = min(1., load)
    if speed_m_s == 0:
        status, speed, current_fraction = 'stopped', 0., 0.
    elif required >= stall_force:
        status, speed, current_fraction = 'stall', 0., 1.
    elif required > traction:
        status, speed = 'slip', 0.
        current_fraction = min(1., traction/stall_force)
    else:
        max_surface_speed = p['wheel_radius_m']*p['wheel_no_load_speed_rad_s']*(1-load)
        speed = min(speed_m_s, max_surface_speed*cosine)
    mechanical = required*speed/cosine
    electrical = p['motor_no_load_w']+(p['motor_stall_w']-p['motor_no_load_w'])*current_fraction
    if mechanical > electrical + 1e-12:
        raise ValueError('inconsistent effective motor parameters: shaft output exceeds electrical input')
    return dict(required_force_n=required, available_force_n=available,
                torque_margin=(available-required)*p['wheel_radius_m'],
                speed_m_s=speed, electrical_w=electrical, status=status,
                mechanical_w=mechanical, efficiency=mechanical/electrical if electrical else 0.,
                traction_margin_n=traction-required, load_fraction=load,
                torque_margin_units='N m summed at wheels')


def energy_bound(route: list[dict], mass_kg: float, rolling_resistance: float,
                 efficiency: float) -> dict:
    """Optimistic signed-work bound, excluding idle/steering/control power.

    Exact gravitational work is mg*(z_end-z_start). Rolling work on piecewise
    planar terrain is Crr*mg*horizontal_chainage, since cos(theta)*ds_surface=dx.
    A nonmonotonic route's signed gravity work permits ideal recovery before the
    final zero clamp; this is deliberately only an optimistic mechanical bound.
    The mission electrical model provides neither regeneration nor that recovery.
    """
    if len(route) < 2 or not (mass_kg > 0 and rolling_resistance >= 0 and 0 < efficiency <= 1):
        raise ValueError('need two route points, positive mass, nonnegative Crr, 0<efficiency<=1')
    s = [float(row['s_m']) for row in route]
    z = [float(row['z_m']) for row in route]
    if not all(math.isfinite(x) for x in s+z+[mass_kg, rolling_resistance, efficiency]):
        raise ValueError('energy inputs must be finite')
    if any(b <= a for a, b in zip(s, s[1:])):
        raise ValueError('route chainage must be strictly increasing')
    vertical = mass_kg*G*(z[-1]-z[0])
    rolling = rolling_resistance*mass_kg*G*(s[-1]-s[0])
    return dict(vertical_work_j=vertical, rolling_work_j=rolling,
                electrical_work_wh=max(0., vertical+rolling)/efficiency/3600)
