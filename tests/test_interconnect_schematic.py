"""Independent circuit obligations derived from TI Fig. 9-1, ADI Rev D and rover decisions."""
import json
from pathlib import Path

from experiments.interconnect_data import validate_model

ROOT = Path(__file__).resolve().parents[1]


def model():
    path = ROOT / "configs/interconnect/model.json"
    # An empty design is a valid negative control for each circuit obligation.
    return json.loads(path.read_text()) if path.exists() else {"components": [], "nets": []}


def terminal_map(design):
    return {(p["reference"], p["pin"]): n["id"] for n in design["nets"] for p in n["endpoints"]}


def part(design, mpn):
    selected = [c for c in design["components"] if c["mpn"].startswith(mpn)]
    assert len(selected) == 1, f"expected one installed {mpn}, found {len(selected)}"
    return selected[0]


def test_pack_switches_and_raw_kelvin_do_not_share_a_return_bypass():
    d = model()
    u = part(d, "BQ28Z610DRZ")
    pins = terminal_map(d)
    at = lambda n: pins[u["reference"], str(n)]
    assert at(1) == at(13) == "CELL_N"
    assert at(7) != at(9) and at(2) != at(3)
    assert at(11) != at(12)
    assert at(8) not in {at(11), at(12)}
    assert not any(pins.get((p["reference"], k)) == "CELL_N"
                   for p in d["components"] if p["assembly"] not in
                   {"shared-pack", "pack-protection", "temperature-sensing"}
                   for k in p["pins"])


def test_charger_only_uses_two_group_straps_disables_boost_and_separates_shunts():
    d = model()
    u = part(d, "LTC3350")
    pins = terminal_map(d)
    at = lambda n: pins.get((u["reference"], str(n)))
    assert at(7) == at(28) == at(29) and at(7)
    assert at(20) is None
    assert at(35) == at(23) and at(36) == at(8) == at(39)
    assert at(14) == at(15) == at(16)
    assert len({at(12), at(13), at(14), at(21), at(22), at(30), at(31)}) == 7
    cells = [c for c in d["components"] if c["mpn"] == "HV1030-2R7106-R"]
    assert len(cells) == 8
    poles = [(pins[c["reference"], "1"], pins[c["reference"], "2"]) for c in cells]
    assert poles.count(("BANK_TOP", "BANK_MID")) == poles.count(("BANK_MID", "GND")) == 4


def test_pack_charger_bootstraps_and_dcore_arrays_are_populated():
    d = model()
    u = part(d, "BQ25798")
    pins = terminal_map(d)
    at = lambda n: pins[u["reference"], str(n)]
    pairs = [(c.get("value"), frozenset(pins.get((c["reference"], k)) for k in ("1","2")))
             for c in d["components"] if c["kind"] == "capacitor"]
    for switch, boot in ((28, 4), (26, 19)):
        assert ("47nF", frozenset((at(switch), at(boot)))) in pairs
    for pin, minimum in ((2, 2), (29, 3), (25, 5), (22, 2)):
        assert pairs.count(("10uF", frozenset((at(pin), "GND")))) >= minimum
    assert at(10) == "GND" and at(8) == at(2) == at(3)
    assert at(22) == at(23) and at(22) != at(18)


def test_lifecycle_supply_and_actuator_supply_are_independent():
    d = model()
    pins = terminal_map(d)
    for role, pin in {"lifecycle-latches": "14", "lifecycle-por": "6",
                      "shutdown-deadline": "5", "source-supervisor": "6",
                      "held-completion-receiver": "8", "actuator-latch": "14"}.items():
        found = [c for c in d["components"] if c.get("role") == role]
        assert len(found) == 1, f"missing or duplicated {role}"
        assert pins[found[0]["reference"], pin] == ("3V3_AON" if role == "actuator-latch" else "3V3_HELD")


def test_installed_native_design_covers_both_populations():
    d = model()
    assert d["components"], "candidate design is empty"
    r = validate_model(d, json.loads((ROOT / "configs/interconnect/requirements.json").read_text()))
    assert (r["required_assembly_count"], r["required_interface_count"]) == (25, 89)


def test_hardware_hot_and_cold_inhibits_have_separate_receivers():
    d = model()
    sensor = part(d, "TMP390A2DRLR")
    nets = terminal_map(d)
    expected = {"6": "BANK_HOT_OK", "4": "BANK_COLD_OK"}
    assert {p: nets.get((sensor["reference"], p)) for p in expected} == expected
    gate = next((p for p in d["components"] if p.get("role") == "bank-temperature-and"), None)
    assert gate, "temperature faults must reach populated hardware logic"
    assert {nets.get((gate["reference"], p)) for p in ("1", "2")} == set(expected.values())
    assert nets.get((sensor["reference"], "5")) != "GND"
    assert nets.get((sensor["reference"], "3")) == "GND"


def test_missing_sensor_or_sensor_bias_removes_both_thermal_permits():
    d=model()
    net=terminal_map(d)
    parts={p["reference"]:p for p in d["components"]}
    for high,low,signal in (("R517","R519","BANK_HOT_OK"),("R518","R520","BANK_COLD_OK")):
        assert parts[high]["assembly"] == "temperature-sensing"
        assert parts[low]["assembly"] == "reserve-charger"
        assert (net[high,"1"],net[high,"2"]) == ("3V3_GUARD",signal)
        assert (net[low,"1"],net[low,"2"]) == (signal,"GND")
        assert parts[high]["value"]=="4.7k" and parts[low]["value"]=="47k"
        assert 3.3*47/(47+4.7)>2.0
    assert net["U508","3"]==net["U505","10"]=="TEMPERATURE_OK"
    assert net["U505","8"]==net["U506","1"]=="GUARD_CLEAR_N"


def test_independent_watchdog_and_deadline_pin_types_match_package_tables():
    d=model()
    watchdog=part(d,"TPS3431")["pins"]
    assert [(watchdog[str(i)]["name"],watchdog[str(i)]["type"]) for i in (1,3,5)] == [
        ("VDD","power_in"),("EN","input"),("SET1","input")]
    timer=part(d,"LTC6994")["pins"]
    assert timer["5"]["name"]=="V+" and timer["6"]["name"]=="OUT"


def test_missing_physical_pack_charge_link_and_distinct_source_detection():
    d=model()
    net=terminal_map(d)
    assert net["U201","13"]==net["JP201","1"]==net["R208","2"]
    assert net["R208","1"]==net["U201","5"]=="REGN"
    assert net["JP201","2"]!=net["JP201","1"]
    assert net["U1002","5"]==net["R1001","2"] and net["R1001","1"]=="SYS"
    assert net["U1008","3"]=="PI_PWR_ON_REQ"
    assert net["U1008","9"]==net["Q904","1"]==net["U1011","1"]=="PENDING"
    assert net["Q904","3"]=="PI_SHUTDOWN_N"
    assert net["U903","1"]=="GND" and net["U903","2"]=="PI_DONE_3V3"
    assert net["U1010","11"]==net["U903","6"]=="DONE_HELD"
    assert net["U1005","12"]==net["U1011","6"]=="TIMEOUT"


def test_all_central_wire_channels_have_a_rear_conductor_and_carrier_landing():
    d = model()
    parts = {p["reference"]: p for p in d["components"]}
    rails = terminal_map(d)
    for group in range(14):
        front = parts[f"J{1500 + 3 * group}"]
        for n, pin in front["pins"].items():
            if not pin["net"]:
                continue
            endpoint = front["wire_ends"][n]
            for end in ("front", "rear"):
                ref, pad = endpoint[end].split(".", 1)
                assert rails[ref, pad] == pin["net"]
            if group != 13:
                assert rails["MECH15", str(4*group+int(n))] == pin["net"]
        for variant in ("harness", "carrier"):
            rear = [p for p in parts.values() if p.get("rear_for") == front["reference"] and variant in p["variants"]]
            assert len(rear) == 1
            assert rear[0]["quantity"] == len(front["wire_ends"])*rear[0]["per_wire_mm"]


def test_each_missing_thermal_output_fails_with_gpi_telemetry_intact():
    import pytest
    req = json.loads((ROOT / "configs/interconnect/requirements.json").read_text())
    for pin, net in (("6", "BANK_HOT_OK"), ("4", "BANK_COLD_OK")):
        d = model()
        record = next(n for n in d["nets"] if n["id"] == net)
        record["endpoints"].remove({"reference":"U507", "pin":pin})
        assert terminal_map(d)["U401", "10"] == "BANK_NTC"
        with pytest.raises(ValueError):
            validate_model(d, req)


def test_converter_input_undervoltage_and_held_deadline_derive_from_physical_parts():
    d = model()
    pins = terminal_map(d)
    parts = {p["reference"]:p for p in d["components"]}
    assert pins["U602","14"] != pins["U602","12"]
    assert pins["U602","12"] == pins["R610","1"] == "MUX_OUT"
    assert pins["U602","14"] == pins["R610","2"] == pins["R611","1"]
    assert pins["R611","2"] == "GND"
    assert parts["R610"]["value"] == "47.5k" and parts["R611"]["value"] == "10k"
    rset = next(p for p in d["components"] if p["kind"]=="resistor" and
                {v["net"] for v in p["pins"].values()} == {pins["U1011","3"],"GND"})
    assert rset["value"] == "237k"
    seconds = 2**21 * (237/50) * 1e-6
    available = .5*12.6*(4.86**2-4.025**2)*.75
    assert 9.93 < seconds < 9.95
    assert available < seconds * 6


def test_erc_disposition_rejects_wrong_pin_net_and_additional_conflict():
    from copy import deepcopy
    from experiments.interconnect_schematic import uid
    from experiments.interconnect_schematic_run import review_erc
    d=model()
    v="harness"
    proj="rover-harness"
    path="/"+uid(proj,"root")+"/"+uid(proj,"solar-charger.kicad_sch")
    flags={"10":("GND","#FLG0002","error"),"22":("PACK_P","#FLG0016","warning"),"23":("PACK_P","#FLG0016","warning")}
    wrong_net=deepcopy(d)
    next(c for c in wrong_net["components"] if c["reference"]=="U201")["pins"]["22"]["net"]="SYS"
    cases=[]
    for pin,(net,flag,severity) in flags.items():
        anchor=next((ref,p) for n,ref,p,why in d["source_annotations"] if n==net)
        target=next(c for c in d["components"] if c["reference"]==anchor[0])
        fn=target["sheet"].lower().replace(" ","-")+".kicad_sch"
        other="/"+uid(proj,"root")+"/"+uid(proj,fn)
        cases.append({"severity":severity,"type":"pin_to_pin","items":[
            {"uuid":uid(proj,path,"U201",pin)},{"uuid":uid(uid(proj,other,flag),"1")} ]})
    rows={"sheets":[{"path":"/Solar charger/","uuid_path":path,"violations":cases}]}
    assert len(review_erc(rows,d,v)["reviewed"])==3
    assert review_erc(rows,wrong_net,v)["unexplained"]
    altered=deepcopy(rows)
    altered["sheets"][0]["violations"][0]["items"][0]["uuid"]=uid(proj,path,"U201","11")
    assert review_erc(altered,d,v)["unexplained"]
    duplicated=deepcopy(rows)
    duplicated["sheets"][0]["violations"].append(cases[0])
    assert review_erc(duplicated,d,v)["unexplained"]


def test_main_mate_open_with_balance_mated_has_no_pack_load_loop():
    d = model()
    p = {c["reference"]:c for c in d["components"]}
    # G-Tech B0 and B2 really exist at the pack. Only midpoint gets a vehicle contact.
    assert [p["BT1"]["pins"][n]["net"] for n in ("B0","B1","B2")] == ["CELL_N","CELL_MID","CELL_P"]
    after_main_removed = {v["net"] for v in p["J1105"]["pins"].values() if v["net"]}
    assert after_main_removed == {"CELL_MID"}
    assert p["R107"]["pins"]["1"]["net"]=="CELL_MID"
    assert p["R107"]["value"]=="100"


def test_enhancement_gate_and_both_off_state_body_diode_directions():
    d = model()
    t = terminal_map(d)
    assert (t["Q103","1"],t["Q103","2"],t["Q103","3"]) == ("BMS_AUX_G","PACK_P","GATE_DSG")
    for ref,source,gate in (("Q101","PACK_FUSED","GATE_CHG"),("Q102","PACK_P","GATE_DSG")):
        assert (t[ref,"1"],t[ref,"4"],t[ref,"5"]) == (source,gate,"FET_PAIR_D")
    # N-channel body diodes conduct from source to drain, idealized DC.
    diodes=[(t[q,"1"],t[q,"5"]) for q in ("Q101","Q102")]+[(t["Q103","2"],t["Q103","3"])]
    def reachable(a,b):
        live={a}
        for _ in diodes:
            live.update(y for x,y in diodes if x in live)
        return b in live
    assert not reachable("PACK_FUSED","PACK_P") and not reachable("PACK_P","PACK_FUSED")
    assert not reachable("GATE_DSG","PACK_P")
    # With a 7.4V pack and a +5V gate drive Q103 is off and its intrinsic
    # diode is reverse biased. Switching on Q101 alone blocks discharge,
    # while switching on Q102 alone blocks charging into the pack.
    assert 7.4-(7.4+5)<0 and 0-7.4<0 and 5>=4.5
    diodes.append(("FET_PAIR_D","PACK_FUSED"))
    assert not reachable("PACK_FUSED","PACK_P") and reachable("PACK_P","PACK_FUSED")
    diodes.pop()
    diodes.append(("FET_PAIR_D","PACK_P"))
    assert reachable("PACK_FUSED","PACK_P") and not reachable("PACK_P","PACK_FUSED")
    assert t["R104","1"]=="GATE_DSG" and t["R104","2"]=="BMS_DSG"


def test_power_returns_survive_removal_of_every_awg24_signal_cable():
    from experiments.interconnect_wiring import physical_rows
    from experiments.interconnect_data import variant_components
    d=model()
    construction=json.loads((ROOT/"configs/interconnect/construction.json").read_text())
    for variant in d["variants"]:
        pieces=variant_components(d,variant)
        rows,_=physical_rows(pieces,construction,variant)
        returns={(r["from_pin"],r["to_pin"]) for r in rows if r["net"]=="GND" and r["awg"]==20}
        assert ("U602.10","R109.4") in returns
        assert ("C305.2","R109.4") in returns
        assert ("U706.GND","R109.4") in returns


def test_live_usb_supply_pins_and_service_diodes_remain_visible():
    d=model();t=terminal_map(d)
    assert t.get(("MOD3","USB.1"))==t["MOD3","PWR.1"]==t.get(("MOD3","J8.2"))==t.get(("MOD3","J8.4"))
    assert t.get(("J1403","1"))=="5V_PI"
    for src,jack,dio in (("USB.1","J1401","D1407"),("UARTUSB.1","J1402","D1401")):
        assert t.get(("MOD1",src))==t.get((jack,"1"))==t.get((dio,"2")) and t.get((dio,"2"))
        assert t[dio,"1"]==t["MOD1","J1.21"]=="5V_AON"


def test_stop_sense_meets_omron_minimum_and_status_types_match_ti():
    d=model();p={c["reference"]:c for c in d["components"]};t=terminal_map(d)
    assert t["SW704","21"]=="DRIVE_FUSED"
    assert t["SW704","22"]==t["R719","1"] and t["R719","2"]=="GND"
    assert p["SW704"]["mpn"]=="A22-01S" and p["R719"]["value"]=="4.7k" and 5/(4700*1.01)>.001
    assert t["Q702","3"]==t["U702","3"] and t["U702","4"]=="STOP_OK"
    assert p["U701"]["pins"]["8"]["type"]==p["U802"]["pins"]["3"]["type"]=="open_collector"


def test_stock_wire_mass_and_pi_stackthrough_use_real_part_boundaries():
    d=model();w={}
    for p in d["components"]:
        if p["mpn"] in ("3050 BK005","3053 BK005"):
            mass=tuple(p["mass_g"][k] for k in ("low","nominal","high"))
            assert mass==w.setdefault(p["mpn"],mass)
            assert mass[0] >= (.0045696 if p["mpn"]=="3053 BK005" else .001792)
    assert next(p for p in d["components"] if p["reference"]=="J1301")["mass_g"]["nominal"]==6.186


def test_native_audit_rejects_field_drift_missing_open_and_wrong_nc_identity(tmp_path):
    import xml.etree.ElementTree as ET
    from experiments.interconnect_schematic_run import compare_xml
    from experiments.interconnect_data import variant_components
    source=ROOT/"results/interconnect-schematic/run-03/harness/netlist.xml"
    # Use frozen 03 records because the fixture is the original real native export.
    import subprocess
    old=json.loads(subprocess.check_output(["git","show","261baed:configs/interconnect/model.json"],cwd=ROOT))
    parts=variant_components(old,"harness")
    assert not compare_xml(source,parts)["differences"]
    for mutation in ("mpn","footprint","value","absent-nc","wrong-nc","wrong-nc-name"):
        doc=ET.parse(source)
        c=doc.find('./components/comp[@ref="U101"]')
        if mutation=="mpn":c.find('./fields/field[@name="MPN"]').text="unrelated IC"
        elif mutation in {"footprint","value"}:c.find(mutation).text="wrong package or identity"
        else:
            net=next(n for n in doc.findall('./nets/net') if n.get("name").startswith("unconnected-"))
            n=net.find("node")
            if mutation=="absent-nc":net.remove(n)
            elif mutation=="wrong-nc":n.set("pintype","passive")
            else:net.set("name","unconnected-(U99-WRONG-Pad17)")
        temp=tmp_path/(mutation+".xml");doc.write(temp)
        assert compare_xml(temp,parts)["differences"],mutation


def test_drive_and_controller_terminations_and_per_path_schedule():
    from experiments.interconnect_data import variant_components
    from experiments.interconnect_wiring import native_mates, physical_rows
    from experiments.interconnect_schematic_run import schedule
    d=model()
    params=json.loads((ROOT/"configs/interconnect/construction.json").read_text())
    for variant in d["variants"]:
        parts=variant_components(d,variant)
        cuts,mates=physical_rows(parts,params,variant)
        mates+=native_mates(parts)
        names={(r["end_a"],r["end_b"]) for r in mates}
        assert ("J1110.+","J1111.+") in names and ("J1112.A","J1113.A") in names
        assert ("J1115.S","W1115.S") in names and ("W1115.J1","J1116.1") in names
        assert ("J1117.2","J1118.2") in names and ("J1114.A","M1.A") in names
        assert ("MOD1.J1.22","J1410.22") in names
        assert len({c["from_pin"] for c in cuts if c["from_pin"].startswith("PCB11.")})>3
        paths=schedule(d,parts,cuts,mates)
        ret=next(r for r in paths if r["interface"]=="pi-pwr-in" and r["to_pin"]=="MOD3.PWR.5")
        assert "J1303.5" in ret["mating_cavities"] and "J120" not in ret["mating_cavities"] and "CSI" not in ret["mating_cavities"]
        assert ret["physical_segment_ids"] and float(ret["current_limit_a"])>0
        for line in cuts+mates+paths:
            assert float(line["current_limit_a"])>0 and float(line["voltage_limit_v"])>0


def test_real_service_injection_reaches_vehicle_only_in_forbidden_cable_state():
    from experiments.interconnect_data import variant_components
    from experiments.interconnect_wiring import native_mates,physical_rows
    from experiments.interconnect_routes import PhysicalRoutes
    d=model();config=json.loads((ROOT/"configs/interconnect/construction.json").read_text())
    for v in d["variants"]:
        parts=variant_components(d,v)
        w,m=physical_rows(parts,config,v)
        report=PhysicalRoutes(parts,w,m+native_mates(parts)).service_injection()
        expected={"J1401.1","J1402.1","J1403.1","MOD3.J8.2","MOD3.J8.4","MOD3.J8.1","MOD3.J8.17",
                  "MOD1.J1.1","MOD1.J1.2","MOD1.J1.21","MOD3.PWR.1"}
        assert {r["source"] for r in report}==expected
        pins=terminal_map(d)
        for n in (6,9,14,20,25,30,34,39):
            assert pins["MOD3",f"J8.{n}"]==pins["J1301",str(n)]==pins["J1302",str(n)]=="GND"
        for pin,socket,pad in (("J1.22","J1410","22"),("J3.1","J1411","1"),
                               ("J3.21","J1411","21"),("J3.22","J1411","22")):
            assert pins["MOD1",pin]==pins[socket,pad]=="GND"
        for r in report:
            assert r["assembled_backfeeds"] and not r["isolated_backfeeds"]


def test_frozen_source_inventory_excludes_local_editor_state_and_tracks_closure_tests():
    from experiments.interconnect_schematic_run import source_inventory
    paths={p.relative_to(ROOT).as_posix() for p in source_inventory()}
    assert {"tests/test_interconnect_data.py","tests/test_interconnect_economics.py",
            "pcb/interconnect/harness/rover-harness.kicad_pro"} <= paths
    assert not any(path.endswith(".kicad_prl") for path in paths)


def test_open_individual_stop_feeds_isolates_only_its_own_screw():
    import pytest
    from experiments.interconnect_data import variant_components
    from experiments.interconnect_wiring import physical_rows,native_mates
    from experiments.interconnect_routes import PhysicalRoutes
    d=model(); build=json.loads((ROOT/"configs/interconnect/construction.json").read_text())
    for variant in d["variants"]:
        parts=variant_components(d,variant);cuts,mates=physical_rows(parts,build,variant)
        for opened,closed in (("SW701.11","SW704.21"),("SW704.21","SW701.11")):
            keep=[w for w in cuts if {w["from_pin"],w["to_pin"]}!={"F1102.2",opened}]
            assert len(keep)==len(cuts)-1
            graph=PhysicalRoutes(parts,keep,mates+native_mates(parts))
            with pytest.raises(ValueError,match="No physical route"):
                graph.walk("F1102.2",opened)
            assert graph.walk("F1102.2",closed)


def test_supply_return_kelvin_and_live_header_limits_match_source_in_both_variants():
    from experiments.interconnect_data import variant_components
    from experiments.interconnect_wiring import physical_rows,native_mates
    from experiments.interconnect_schematic_run import schedule
    from experiments.interconnect_routes import PhysicalRoutes
    d=model();build=json.loads((ROOT/"configs/interconnect/construction.json").read_text())
    for v in d["variants"]:
        p=variant_components(d,v);c,m=physical_rows(p,build,v);m+=native_mates(p)
        paths=schedule(d,p,c,m)
        for r in paths:
            if r["interface"]=="compute-current-sense" and r["conductor"].startswith("kelvin"):
                assert r["voltage_limit_v"]>=5.25
            if r["interface"] in ("pv-input-protection","panel-m3511-mate"):
                assert r["current_limit_a"]==.5 and r["voltage_limit_v"]==12
            if r["interface"] in ("aon-5v-distribution","aon-input","held-compute-power"):
                assert r["current_limit_a"]==(3 if r["interface"]=="held-compute-power" else 2)
        for interface,volts,amps in (("aon-input",8.4,2),("protected-pack-path",8.4,3),
                ("reserve-charge-bank-output",5.4,.3),("reserve-charge-sys-input",8.4,3),
                ("reserve-mux-main",8.4,3),("reserve-startup-bias",8.4,.2),
                ("pi-rail-discharge",5.25,.006)):
            pair=[r for r in paths if r["interface"]==interface]
            assert len(pair)==2 and all(r["voltage_limit_v"]==volts and r["current_limit_a"]==amps for r in pair)
        for n in ("2","4"):
            mate=next(r for r in m if r["end_a"]=="J1301."+n)
            assert mate["voltage_limit_v"]==5.25 and "live 5V" in mate["limits"]
        graph=PhysicalRoutes(p,[w for w in c if w["awg"]!=24],m)
        assert graph.walk("U706.GND","MOD1.J1.22",heavy=True)


def test_each_oem_cable_splice_has_one_individual_billed_sleeve():
    d=model();c={p["reference"]:p for p in d["components"]}
    s=c["MECH19"]
    ends={"J1111.+","J1111.-","J1113.A","J1113.B","J1114.A","J1114.B"}
    assert s["quantity"]==6 and s["length_each_mm"]==20
    assert set(s["splice_endpoints"])==ends
    build=json.loads((ROOT/"configs/interconnect/construction.json").read_text())
    from experiments.interconnect_data import variant_components
    from experiments.interconnect_wiring import physical_rows
    for variant in d["variants"]:
        cuts,_=physical_rows(variant_components(d,variant),build,variant)
        sleeves=[end for cut in cuts for end in cut.get("sleeve_endpoints","").split() if end]
        assert sorted(sleeves)==sorted(ends)
    assert sorted(end for _,a,b,_ in build["high_current_cut_schedule_mm"]
                  for end in (a,b) if end in ends)==sorted(ends)


def test_released_stop_absolute_loss_includes_both_live_aon_loads():
    import pytest
    d=model();c={p["reference"]:p for p in d["components"]};t=terminal_map(d)
    p=json.loads((ROOT/"configs/interconnect/protocol.json").read_text())["candidate_limits"]
    for rail in (6,8.4):
        ohms=lambda ref:float(c[ref]["value"][:-1])*1000
        baseline=24*3.3**2/ohms("R703")
        total=24*(rail**2/ohms("R719")+rail**2/(ohms("R720")+ohms("R721"))+3.3**2/ohms("R722"))+baseline
        assert t["R703","1"]=="STOP_OK" and t["R722","1"]=="3V3_AON"
        idx=int(rail>6)
        assert p["stop_sense_absolute_wh_day"][idx]==pytest.approx(total,abs=.0005)
        assert p["stop_sense_increment_above_r703_wh_day"][idx]==pytest.approx(total-baseline,abs=.0005)


def test_exported_bom_attributes_switch_wire_and_splitter_to_the_specific_evidence():
    from experiments.interconnect_schematic_run import bom_rows
    d=model();rows={r["reference"]:r for r in bom_rows(d["components"])}
    assert "omron" in rows["SW704"]["source"].lower()
    assert all("alphawire" in rows[n]["source"].lower() for n in ("MECH11","W1820","W1824"))
    assert "13" in rows["PCB10"]["source"] and "18" in rows["PCB10"]["source"] and "fabricat" in rows["PCB10"]["source"].lower()


def test_operating_envelope_follows_actual_bank_ntc_regn_and_force_or_kelvin_pins():
    from experiments.interconnect_data import variant_components
    from experiments.interconnect_schematic_run import schedule
    from experiments.interconnect_wiring import native_mates,physical_rows
    d=model(); pins=terminal_map(d);cfg=json.loads((ROOT/"configs/interconnect/construction.json").read_text())
    assert pins["R313","1"]=="INTVCC" and pins["R313","2"]==pins["TH301","1"]=="BANK_NTC"
    assert pins["R208","1"]=="REGN" and pins["R208","2"]==pins["U201","13"]=="SOLAR_CE_N"
    cold=5*27280/(10000+27280)
    assert 3.65<cold<3.67
    for v in d["variants"]:
        parts=variant_components(d,v); cuts,mates=physical_rows(parts,cfg,v);mates+=native_mates(parts)
        paths=schedule(d,parts,cuts,mates)
        rows={(r["interface"],r["conductor"]):r for r in paths}
        for r in [r for r in cuts+mates if r["net"]=="BANK_NTC"]+[rows["reserve-manager-temperature","sense"]]:
            assert r["voltage_limit_v"]>=5>cold
            assert "INTVCC" in r["limit_basis"]
        assert next(n["domain"] for n in d["nets"] if n["id"]=="BANK_NTC")=="analog"
        ce=next(r for r in paths if r["native_segments"]=="SOLAR_CE_N")
        assert ce["voltage_limit_v"]>=5.2 and "REGN" in ce["limit_basis"]
        assert rows["pack-fet-shunt","shunt"]["current_limit_a"]==rows["pack-main-protection","return"]["current_limit_a"]==10
        for name in ("kelvin-cell","kelvin-protected"):
            assert rows["pack-fet-shunt",name]["current_limit_a"]<.01
        for i,volts in (("aon-3v3-distribution",3.465),("gnss-supply",3.465),("held-control-power",3.465),
                        ("reserve-charge-temperature",3.465),("reserve-manager-temperature",5.5),
                        ("solar-charger-temperature",5.2)):
            assert rows[i,"return"]["voltage_limit_v"]==volts
        for r in cuts+mates+paths:
            assert r["limit_basis"]


def test_unreviewed_nets_and_return_roles_fail_closed():
    import pytest
    from experiments.interconnect_wiring import numeric_limits
    from experiments.interconnect_limits import path_limits
    for conductor,nets in (("renamed",["CELL_N","GND"]),("shunt",["PACK_K_CELL","SHUNT_PF"])):
        with pytest.raises(ValueError,match="Unreviewed operating path"):
            path_limits("pack-fet-shunt",conductor,nets)
    for net,role in (("UNREVIEWED_NEW_SIGNAL",""),("PV_UNREVIEWED","panel-m3511-mate"),("GND","new-harness-return")):
        with pytest.raises(ValueError,match="(?i)(unreviewed|unassigned|unknown)"):
            numeric_limits(net,role)


def test_measured_ic_inputs_and_gauge_supply_budget_are_independent_of_force_paths():
    from experiments.interconnect_data import variant_components
    from experiments.interconnect_schematic_run import schedule
    from experiments.interconnect_wiring import native_mates,physical_rows
    d=model();cfg=json.loads((ROOT/"configs/interconnect/construction.json").read_text())
    for v in d["variants"]:
        parts=variant_components(d,v);w,m=physical_rows(parts,cfg,v)
        records=schedule(d,parts,w,m+native_mates(parts))
        rows={(r["interface"],r["conductor"]):r for r in records}
        for k,end in (("kelvin-source","U401.22"),("kelvin-bank","U401.21")):
            r=rows["reserve-charge-sense",k]
            assert (r["to_pin"],r["voltage_limit_v"],r["current_limit_a"])==(end,5.4,.001)
            assert "instrumentation" in r["limit_basis"]
        for k,end in (("upper","R108.1"),("return","U101.1")):
            r=rows["pack-cell-groups",k]
            assert (r["to_pin"],r["voltage_limit_v"],r["current_limit_a"])==(end,8.4,.1)
            assert set(json.loads(r["physical_current_allocations_a"]).values())=={10}
        for key,vlim,amps in ((("pack-fet-shunt","kelvin-cell"),.05,.001),
                 (("pack-fet-shunt","kelvin-protected"),.05,.001),
                 (("reserve-manager-sense","kelvin-bank"),5.4,.015),
                 (("reserve-manager-sense","kelvin-system"),5.4,.015),
                 (("compute-current-sense","kelvin-source"),5.25,.015),
                 (("compute-current-sense","kelvin-load"),5.25,.015),
                 (("pack-fet-shunt","shunt"),8.4,10),(("reserve-bank-output","positive"),5.4,5),
                 (("reserve-charge-bank-output","positive"),5.4,.30)):
            assert (rows[key]["voltage_limit_v"],rows[key]["current_limit_a"])==(vlim,amps)
        pfi=next(r for r in w if r["net"]=="PFI")
        assert "SYS_COMPUTE" in pfi["limit_basis"] and "Q501" in pfi["limit_basis"]


def test_physical_context_cannot_be_missing_unknown_or_another_reviewed_role_on_same_net():
    import pytest
    from experiments.interconnect_wiring import numeric_limits
    for net in ("CELL_N","BANK_BUS","ESP_DEBUG_TX"):
        for bad in ("","unregistered-sensor-return"):
            with pytest.raises(ValueError,match="Unreviewed physical"):
                numeric_limits(net,bad)
    from experiments.interconnect_limits import physical_limits
    from experiments.interconnect_data import variant_components
    from experiments.interconnect_wiring import native_mates,physical_rows
    d=model();cfg=json.loads((ROOT/"configs/interconnect/construction.json").read_text())
    for v in d["variants"]:
        parts=variant_components(d,v);w,m=physical_rows(parts,cfg,v);m+=native_mates(parts)
        for r in w+m:
            assert physical_limits(r)["current_limit_a"]==r["current_limit_a"]
        for net,context in (("CELL_N","J1539"),("BANK_BUS","bank output"),("ESP_DEBUG_TX","local lead PCB11.41 > J1404.1")):
            original=next(r for r in w if r["net"]==net and r["limit_context"]==context)
            for changed in ("","unregistered-sensor-return"):
                with pytest.raises(ValueError,match="Unreviewed physical"):
                    physical_limits(dict(original,limit_context=changed))
            absent=dict(original)
            del absent["limit_context"]
            with pytest.raises(ValueError,match="Unreviewed physical"):
                physical_limits(absent)
        raw=next(r for r in w if r["net"]=="CELL_N" and r["limit_context"]=="J1539")
        with pytest.raises(ValueError,match="Unreviewed physical"):
            physical_limits(dict(raw,limit_context="main return"))



def test_same_net_functional_endpoint_substitution_requires_a_new_review():
    import pytest
    from experiments.interconnect_data import variant_components
    from experiments.interconnect_wiring import native_mates,physical_rows
    from experiments.interconnect_schematic_run import schedule
    d=model();cfg=json.loads((ROOT/"configs/interconnect/construction.json").read_text())
    path=next(i for i in d["interfaces"] if i["id"]=="reserve-charge-sense")
    k=next(p for p in path["paths"] if p["id"]=="kelvin-bank")
    k["pins"][-1]={"reference":"R301","pin":"4"}
    for v in d["variants"]:
        parts=variant_components(d,v);w,m=physical_rows(parts,cfg,v)
        with pytest.raises(ValueError,match="Unreviewed operating path"):
            schedule(d,parts,w,m+native_mates(parts))
