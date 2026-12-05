"""Independent constraints on the selected passive junction and the paired comparison."""
import copy
import csv
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "results/interconnect-schematic/run-09/carrier"
BOARD = ROOT / "pcb/interconnect/carrier/rover-junction.kicad_pcb"


def test_native_board_contains_tracks_and_13_keyed_four_way_headers():
    assert BOARD.exists(), "separate routed junction board is absent"
    native = BOARD.read_text()
    assert native.count('(footprint "Connector_Molex:') == 13
    assert native.count("(segment") >= 44
    assert native.count('np_thru_hole') == 17


def test_exact_carrier_boundary_ignores_retained_raw_pack_thermistor():
    from experiments.interconnect_carrier import junction_parts, expected_contacts
    parts = junction_parts()
    assert {p['reference'] for p in parts} == {'MECH15'} | {f'J{i}' for i in range(1502,1539,3)}
    contacts = expected_contacts(parts)
    assert len(contacts) == 96
    assert list(contacts.values()).count(None) == 8
    for forbidden in ('CELL_N','CELL_P','SOLAR_IN','BANK_BUS','PI_5V','CSI','RF'):
        assert forbidden not in contacts.values()
    mates = list(csv.DictReader((BASE/'mating-schedule.csv').open()))
    rows = [r for r in mates if r['board_land'].startswith('MECH15.')]
    assert len(rows) == 44
    for r in rows:
        assert contacts[r['end_b']] == contacts[r['board_land']] == r['net']
        assert r['end_a'].split('.')[1] == r['end_b'].split('.')[1]
        assert r['mpn_a'] == '0430250400' and r['contact_a'] == '0430300007'


@pytest.mark.parametrize('mutation', ['pad','open','unrouted','face','hole','clearance','width','copper','drill'])
def test_native_verifier_rejects_corrupt_board(mutation):
    from experiments.interconnect_carrier import expected_contacts,junction_parts,verify
    expected = expected_contacts(junction_parts())
    evidence = dict(pads=copy.deepcopy(expected), unconnected=0, holes=[[3,20],[91,20],[3,46],[91,46]],
                    dimensions_mm=[94,66], thickness_mm=1.6, layers=2, clearance_mm=.25,
                    widths_mm=[.35], copper_area_mm2=[300,180], drill_area_mm2=200,
                    faces={f'J{i}':'north' if i<1523 else 'south' for i in range(1502,1539,3)})
    verify(evidence,expected)
    if mutation=='pad': evidence['pads']['MECH15.1']='CELL_N'
    elif mutation=='open': evidence['pads']['J1505.3']='GND'
    elif mutation=='unrouted': evidence['unconnected']=1
    elif mutation=='face': evidence['faces']['J1502']='south'
    elif mutation=='hole': evidence['holes'][0]=[.1,.1]
    elif mutation=='clearance': evidence['clearance_mm']=.10
    elif mutation=='width': evidence['widths_mm']=[.1]
    elif mutation=='drill': evidence['drill_area_mm2']=0
    else: evidence['copper_area_mm2']=[0,0]
    with pytest.raises(ValueError):
        verify(evidence,expected)


def test_paired_ranges_cancel_shared_items_and_shared_quantity():
    from experiments.interconnect_study import paired
    def item(q): return {'quantity':q,'unit':{'low':1,'nominal':2,'high':3},'basis':'same'}
    assert paired({'shared':item(1000),'wire':item(5)}, {'shared':item(1000),'wire':item(3)}) == {
        'low':-6,'nominal':-4,'high':-2}


def test_board_manufacturing_lots_use_actual_dimensions():
    from experiments.interconnect_study import fabricators
    m=json.loads((ROOT/'configs/interconnect/market.json').read_text())
    actual=fabricators(m,[94,66],5)
    assert actual['OSH Park']['purchased']==6
    assert actual['OSH Park']['outlay_usd']==round(2*5*94*66/25.4**2,2)
    assert actual['JLCPCB']['purchased']==5
    assert not fabricators(m,[101,66],1)['PCBWay']['dimensions_eligible']
