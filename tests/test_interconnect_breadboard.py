"""Read the editable archive as an independent instrument, including native buses."""
import csv
from collections import defaultdict
from pathlib import Path
import xml.etree.ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "breadboard/interconnect"
RUN = ROOT / "results/interconnect-schematic/run-09/harness"


def audited_archive():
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
