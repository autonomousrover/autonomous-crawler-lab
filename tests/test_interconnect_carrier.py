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


def test_raw_pack_thermistor_stays_an_external_complete_pair_in_both_boms():
    from experiments.interconnect_study import source_model
    model=source_model()
    for variant in ['harness','carrier']:
        components={p['reference']:p for p in model['components'] if variant in p['variants']}
        for ref,mpn,quantity in [('J1539','0430250400',1),('J1540','0430200400',1),
                                 ('CR1526','0430300007',2),('CR1527','0430310007',2)]:
            assert (components[ref]['mpn'],components[ref]['quantity'])==(mpn,quantity)
        assert components['J1540']['pins']['2']['net']=='CELL_N'
        assert 'J1541' not in components


def test_board_mass_responds_to_copper_and_holes():
    from experiments.interconnect_study import board_mass
    base=dict(dimensions_mm=[94,66],drill_area_mm2=200,plated_perimeter_mm=310,copper_area_mm2=[380,490])
    before=board_mass(base)['nominal']
    assert board_mass(dict(base,copper_area_mm2=[580,490]))['nominal']>before
    assert board_mass(dict(base,drill_area_mm2=250))['nominal']<before


def test_full_fleet_buys_two_three_board_lots_but_installs_one_junction_per_rover():
    from experiments.interconnect_study import final_inputs,battery_swap,FAB
    from experiments.interconnect_economics import variant_report
    board=dict(dimensions_mm=[94,66],thickness_mm=1.6,drill_area_mm2=193,plated_perimeter_mm=319,copper_area_mm2=[381,489])
    m,market,coverage=final_inputs(board)
    report=variant_report(m,market,'carrier',5)
    assert coverage['required_assembly_count']==25 and coverage['required_interface_count']==89
    assert report['procurement']['items'][FAB]['purchased_quantity']==6
    assert report['installed_mass']['items']['MECH15']['installed_quantity']==1
    assert report['tooling']['items']['0640160201']['purchased_quantity']==1
    assert report['installed_mass']['items']['MECH2']['installed_mass_g']['nominal']==373.7307
    swap=battery_swap(report,5)
    assert swap['avoided_purchase_usd']==111.95
    assert swap['mass_replacement_g']['nominal']==round(report['installed_mass']['total_g']['nominal']-107+60,3)


def test_fabrication_check_rejects_missing_mask_and_extra_drill(tmp_path):
    from experiments.interconnect_carrier_run import validate_fabrication
    for ext,fun in [('gtl','Copper,L1,Top'),('gbl','Copper,L2,Bot'),('gts','Soldermask,Top'),
                    ('gbs','Soldermask,Bot'),('gto','Legend,Top'),('gbo','Legend,Bot'),('gm1','Profile,NP')]:
        (tmp_path/f'b.{ext}').write_text('G04 #@! TF.FileFunction,'+fun+'*\nM02*\n')
    for kind,n in [('PTH',107),('NPTH',17)]:
        (tmp_path/f'b-{kind}.drl').write_text('M48\n'+n*'X1Y1\n'+'M30\n')
    validate_fabrication(tmp_path,107)
    (tmp_path/'b-NPTH.drl').write_text('M48\n'+18*'X1Y1\n'+'M30\n')
    with pytest.raises(ValueError,match='drill'):
        validate_fabrication(tmp_path,107)
    (tmp_path/'b.gbs').unlink()
    with pytest.raises(ValueError,match='layer'):
        validate_fabrication(tmp_path,107)


def test_paired_order_delta_reconciles_displayed_row_rounding():
    from experiments.interconnect_study import cash_delta
    def order(q,extended):
        return {'procurement':{'items':{'x':dict(purchased_quantity=q,unit_material_cost_range_usd=dict.fromkeys(('low','nominal','high'),.335),provenance='same',material_cost_range_usd=dict.fromkeys(('low','nominal','high'),extended))},'material_cost_usd':extended}}
    assert cash_delta(order(1,.34),order(2,.67))=={'low':.33,'nominal':.33,'high':.33}


def test_resistance_screen_exposes_combined_return_and_foil_cross_section():
    from experiments.interconnect_study import trace_screen
    board=dict(widths_mm=[.35],length_mm_by_net={'GND':100},via_drills_mm=[])
    rows=[dict(net='GND',current_limit_a=.15),dict(net='GND',current_limit_a=.015)]
    r=trace_screen(board,rows)['GND']
    assert r['summed_contact_allocations_a']==pytest.approx(.165)
    assert r['all_trace_length_resistance_ohm']==pytest.approx(.01724*.1/(.35*.035))


@pytest.mark.parametrize('screw,body,depth,reason',[(8,6,6,'thread'),(8,10,8,'opposing'),(3,12,6,'engagement')])
def test_mount_stack_rejects_bottoming_or_inadequate_engagement(screw,body,depth,reason):
    from experiments.interconnect_study import mount_stack
    with pytest.raises(ValueError,match=reason):
        mount_stack(1.6,2.0,screw,body,depth)
    assert mount_stack(1.6,2.0,6,12,6)=={
        'board_engagement_mm':4.4,'tray_engagement_mm':4.0,
        'board_end_clearance_mm':1.6,'tray_end_clearance_mm':2.0,'opposing_tip_gap_mm':3.6}


@pytest.mark.parametrize('corrupt',['bom','placement','board_mpn','schematic_mpn','ordered_mpn','duplicate'])
def test_assembly_feeds_and_procurement_identity_are_exact(corrupt):
    from experiments.interconnect_carrier import HEADERS,check_assembly
    expected='JUNCTION-046-94X66'
    bom=[{'Reference':ref,'MPN':'0430450400','Quantity':'1'} for ref in HEADERS]
    placement=[{'Ref':ref} for ref in HEADERS]
    mpns=[expected]*3
    check_assembly(bom,placement,*mpns)
    if corrupt=='bom': bom.append({'Reference':'MECH15','MPN':expected,'Quantity':'1'})
    elif corrupt=='placement': placement.append({'Ref':'MECH15'})
    elif corrupt=='duplicate': placement.append(placement[0])
    else: mpns[['board_mpn','schematic_mpn','ordered_mpn'].index(corrupt)]='CARRIER-044-DRAFT'
    with pytest.raises(ValueError):
        check_assembly(bom,placement,*mpns)


def test_corrected_mount_parts_have_current_identity_source_and_order():
    from experiments.interconnect_study import final_inputs
    from experiments.interconnect_economics import variant_report
    b={'dimensions_mm':[94,66],'thickness_mm':1.6,'drill_area_mm2':193,'plated_perimeter_mm':319,'copper_area_mm2':[381,489]}
    m,market,_=final_inputs(b)
    selected={p['reference']:p for p in m['components'] if p['reference'] in ('MECH15','FIX046A','FIX046B')}
    assert [selected[r]['mpn'] for r in ('MECH15','FIX046A','FIX046B')]==['JUNCTION-046-94X66','1422103','970120144']
    assert all('Molex' not in p['source'] for p in selected.values())
    one=variant_report(m,market,'carrier',1)
    assert (one['procurement']['items']['1422103']['purchased_quantity'],one['installed_mass']['items']['FIX046A']['installed_quantity'])==(200,8)
