"""Native 046 junction input, selected from the reviewed 044 carrier population."""
import argparse
import csv
import json
from pathlib import Path

from . import interconnect_schematic as sch

ROOT = Path(__file__).resolve().parents[1]
CAD = ROOT / 'pcb/interconnect/carrier'
NAME = 'rover-junction'
HEADERS = [f'J{i}' for i in range(1502, 1539, 3)]
HOLES = [[3, 20], [91, 20], [3, 46], [91, 46]]
FACES = {ref: 'north' if i < 7 else 'south' for i, ref in enumerate(HEADERS)}
SCHEDULE = ROOT / 'results/interconnect-schematic/run-09/carrier'


def junction_parts():
    parts = json.loads((ROOT / 'configs/interconnect/model.json').read_text())['components']
    selected = {p['reference']:p for p in parts if 'carrier' in p['variants'] and
                (p['mpn']=='0430450400' or p['footprint']=='Rover:Carrier_Wire_Lands_044')}
    if set(selected) != {*HEADERS,'MECH15'}:
        raise ValueError('Reviewed junction population changed')
    selected['MECH15']['value']='046 junction PCB / 94 x 66 mm / rear wire lands'
    return [selected[r] for r in [*HEADERS,'MECH15']]


def expected_contacts(parts):
    pins = {f"{p['reference']}.{k}":v['net'] for p in parts for k,v in p['pins'].items()}
    with (SCHEDULE/'mating-schedule.csv').open() as f:
        mates = [r for r in csv.DictReader(f) if r['board_land'].startswith('MECH15.')]
    ends = {}
    for row in mates:
        if (row['mpn_a'],row['contact_a'],row['mpn_b']) != ('0430250400','0430300007','0430450400'):
            raise ValueError('Unexpected mating system')
        if float(row['current_limit_a']) > .15 or row['end_a'].split('.')[1] != row['end_b'].split('.')[1]:
            raise ValueError('Unexpected current or cavity assignment')
        for end in ('end_b','board_land'):
            if row[end] in ends:
                raise ValueError('Duplicate contact')
            ends[row[end]] = row['net']
    if ends != {k:v for k,v in pins.items() if v is not None}:
        raise ValueError('Mating schedule differs from selected junction')
    return pins


def verify(board,pins):
    checks = {
        'pad/net parity': board['pads']==pins,
        'complete copper': board['unconnected']==0,
        'mount pattern': sorted(board['holes'])==sorted(HOLES),
        'outline and stack': board['dimensions_mm']==[94,66] and board['thickness_mm']==1.6 and board['layers']==2,
        'mating direction': board['faces']==FACES,
        'routing rules': board['clearance_mm']>=.25 and bool(board['widths_mm']) and min(board['widths_mm'])>=.35,
        'conductive polygon area': len(board['copper_area_mm2'])==2 and all(0<a<94*66 for a in board['copper_area_mm2']),
        'drilled laminate': 0<board['drill_area_mm2']<94*66,
    }
    for check, result in checks.items():
        if not result:
            raise ValueError(check)


def write_schematic():
    parts=junction_parts()
    expected_contacts(parts)
    root_id=sch.uid(NAME,'root')
    libs={sch.symbol_id(p):sch.symbol(p) for p in parts}
    lines=sch.header('046 / Passive low-current junction',root_id,libs.values())
    for i,p in enumerate(parts):
        col,row=divmod(i,5)
        lines.extend(sch.draw_part(p,86+col*181,30+row*60,NAME,'/'+root_id,{}))
    lines.extend(['(sheet_instances (path "/" (page "1"))) ',')'])
    (CAD/(NAME+'.kicad_sch')).write_text('\n'.join(lines).replace('(rev "044")','(rev "046")')+'\n')
    project={'meta':{'filename':NAME+'.kicad_pro','version':1},
             'board':{'design_settings':{'rules':{'min_clearance':.25,'min_track_width':.35,
                       'min_copper_edge_clearance':.5,'min_through_hole_diameter':.3}}},
             'net_settings':{'meta':{'version':3},'classes':[{'name':'Default','clearance':.25,
                  'track_width':.35,'via_diameter':.8,'via_drill':.4}]}}
    (CAD/(NAME+'.kicad_pro')).write_text(json.dumps(project,indent=2)+'\n')


if __name__=='__main__':
    write_schematic()
