"""Read the editable archive as an independent instrument, including native buses."""
import csv
from collections import defaultdict
from pathlib import Path
import xml.etree.ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "breadboard/interconnect"
RUN = ROOT / "results/interconnect-schematic/run-09/harness"


def audited_archive(omitted_wires=()):
    path = PROJECT / "rover.fzz"
    assert path.is_file(), "editable layout missing"
    with ZipFile(path) as archive:
        sketch = ET.fromstring(archive.read("rover.fz"))
        defs = [ET.fromstring(archive.read(f)) for f in archive.namelist() if f.endswith(".fzp")]
    defs.append(ET.parse(PROJECT / "library/Half_breadboard.fzp").getroot())
    definitions = {part.get("moduleId"): part for part in defs}
    names, points, graph, wires = {}, {}, defaultdict(set), {}
    instances = sketch.findall("instances/instance")
    def join(a,b):
        graph[a].add(b)
        graph[b].add(a)
    for inst in instances:
        index, mid, title = inst.get("modelIndex"), inst.get("moduleIdRef"), inst.findtext("title")
        if mid == "WireModuleID":
            ends = []
            for pin in inst.findall("views/breadboardView/connectors/connector"):
                c, = pin.findall("connects/connect")
                ends.append((c.get("modelIndex"), c.get("connectorId")))
            assert len(ends) == 2
            if title not in omitted_wires:
                join(*ends)
            wires[title] = ends
            continue
        part = definitions[mid]
        for c in part.findall("connectors/connector"):
            key = index, c.get("id")
            name = f'{title}.{c.get("id")}' if title in ("BB1","BB2") else c.get("name")
            assert name not in points, name
            names[key] = name
            points[name] = key
        for bus in part.findall("buses/bus"):
            pins = [(index, m.get("connectorId")) for m in bus.findall("nodeMember")]
            for p in pins[1:]:
                join(pins[0],p)
    return names, points, graph, wires


def component(graph, start):
    found, todo = {start}, [start]
    while todo:
        for new in graph[todo.pop()] - found:
            found.add(new)
            todo.append(new)
    return found


def test_native_cut_and_mating_endpoints():
    names, points, graph, wires = audited_archive()
    assert len(wires) == len(set(wires))
    for prefix, file, a, b in [('cut','wire-cut-list','from_pin','to_pin'),('mate','mating-schedule','end_a','end_b')]:
        rows = list(csv.DictReader((RUN / (file+'.csv')).open()))
        for i,row in enumerate(rows,1):
            assert {names[k] for k in wires[f'{prefix}-{i:03d}']} == {row[a],row[b]}
            assert points[row[b]] in component(graph,points[row[a]])
    for a,b in [('R109.4','J1111.-'),('C305.2','U601.12'),('U802.8','J1303.5'),('J1104.-','R109.1')]:
        assert any({names[k] for k in ends}=={a,b} for ends in wires.values())


def test_native_equivalence_to_kicad_and_fixture_isolation():
    names, points, graph, wires = audited_archive()
    expected = defaultdict(set)
    for net in ET.parse(RUN/'netlist.xml').findall('nets/net'):
        for n in net.findall('node'):
            name = n.get('ref')+'.'+n.get('pin')
            if name in points:
                expected[net.get('name')].add(points[name])
    native = set().union(*expected.values())
    assert len(native) >= 552
    # The continuous RG174 center is one physical conductor across two local KiCad cable labels.
    expected["RF_BOARD"] |= expected.pop("RF_ANT")
    for net, members in expected.items():
        assert component(graph,next(iter(members))) & native == members, net
    for label in ('BB1','BB2'):
        assert points[label+'.pin3W'] not in component(graph,points[label+'.pin3X'])
        assert points[label+'.pin1F'] not in component(graph,points[label+'.pin1A'])
    assert points['BB2.pin3W'] not in component(graph,points['BB1.pin3W'])
    for title, pair in wires.items():
        if any(names[k].startswith(('BB1.','BB2.')) for k in pair):
            assert title.startswith('fixture-')
            nodes = component(graph,pair[0]) & native
            assert nodes and all(not nodes.intersection(v) for key,v in expected.items()
                                 if key in {'BANK_TOP','CELL_P','CELL_N','PACK_P','ESC_BAT_PLUS','MOTOR_A','MOTOR_B','5V_PI','SYS'})


def test_removing_bench_leads_leaves_dedicated_power_loops_and_exact_fixture_rows():
    names, points, graph, wires=audited_archive()
    fixture=[(k,pair) for k,pair in wires.items() if k.startswith('fixture-')]
    assert len(fixture)==14
    expected={'BB1':[(3,2),(4,5),(5,8)],'BB2':[(15,2),(16,5),(17,8)]}
    for board,taps in expected.items():
        for land,row in taps:
            assert points[f'{board}.pin{row+12}E'] in component(graph,points[f'PCB11.{land}'])
    for _,(a,b) in fixture:
        graph[a].discard(b);graph[b].discard(a)
    for n in ['R109.4','J1111.-','U602.10','C305.2','U802.8','J1303.5']:
        assert points[n] in component(graph,points['R109.4'])
    for n in ['BB1.pin3W','BB2.pin3W']:
        assert not any(k in component(graph,points[n]) for name,k in points.items() if not name.startswith('BB'))


def test_all_external_connector_contacts_present_even_unpopulated():
    import json
    _,points,_,_=audited_archive()
    parts=json.loads((ROOT/'configs/interconnect/model.json').read_text())['components']
    for part in parts:
        if 'harness' in part['variants'] and part['kind'] in {
                'connector','module','panel','battery','cable','antenna','motor','servo','thermistor','supercapacitor'}:
            assert all(part['reference']+'.'+pin in points for pin in part['pins']),part['reference']


def test_antenna_bias_and_rf_center_through_cable_only_with_both_mates():
    names, pts, graph, wires=audited_archive()
    center=['MOD2.SMA.C','J1201.C','J1202.C','W1201.P.C','W1201.J.C','J1203.C','AE1.C']
    shield=['J1201.S','W1201.P.S','W1201.J.S','AE1.S']
    assert all(pts[p] in component(graph,pts[center[0]]) for p in center)
    assert all(pts[p] in component(graph,pts[shield[0]]) for p in shield)
    assert not component(graph,pts[center[0]]) & {pts[p] for p in shield}
    index={r['endpoint']:r['net'] for r in csv.DictReader((PROJECT/'pin-index.csv').open())}
    assert [index[x] for x in ('W1201.P.C','W1201.J.C')]==['RF_BOARD','RF_ANT']
    for mate in [('J1201.C','J1202.C'),('J1203.C','AE1.C')]:
        dropped,=[key for key,pair in wires.items() if {names[k] for k in pair}==set(mate)]
        _,_,disconnected,_=audited_archive({dropped})
        assert pts['AE1.C'] not in component(disconnected,pts['MOD2.SMA.C'])
        assert pts['AE1.S'] in component(disconnected,pts['MOD2.SMA.S'])
        shield_contacts={pin[:-1]+'S' for pin in mate}
        shield_mate,=[key for key,pair in wires.items() if {names[k] for k in pair}==shield_contacts]
        _,_,unmated,_=audited_archive({dropped,shield_mate})
        assert pts['AE1.C'] not in component(unmated,pts['MOD2.SMA.C'])
        assert pts['AE1.S'] not in component(unmated,pts['MOD2.SMA.S'])
    _,_,no_wires,_=audited_archive(wires)
    for a,b in [('SW701.11','SW701.12'),('JP201.1','JP201.2'),('U602.7','U602.10')]:
        assert pts[b] not in component(no_wires,pts[a])


def test_each_scheduled_intra_assembly_conductor_bridges_isolated_lands():
    names,pts,_,wires=audited_archive()
    _,_,bare,_=audited_archive(wires)
    internal={key:pair for key,pair in wires.items()
              if key.startswith(('cut-','mate-')) and pair[0][0]==pair[1][0]}
    assert set(internal)=={'cut-102','cut-106','cut-107'}
    for key,(a,b) in internal.items():
        assert b not in component(bare,a), (key,names[a],names[b])
        _,_,installed,_=audited_archive(set(wires)-{key})
        assert b in component(installed,a),key
    assert pts['U601.12'] in component(bare,pts['U602.10'])
