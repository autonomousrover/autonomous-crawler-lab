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
