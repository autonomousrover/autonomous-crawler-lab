import json
from copy import deepcopy

import pytest


@pytest.fixture
def connection():
    requirements = {
        "schema_version": 1,
        "variants": ["harness", "carrier"],
        "assemblies": [
            {"id": "pack", "interfaces": ["pack-output"]},
            {"id": "load", "interfaces": ["load-input"]},
        ],
        "exact_component_counts": {"battery": 1},
    }
    variants = {name: {} for name in requirements["variants"]}
    mass = {"low": 4, "nominal": 5, "high": 7, "source_kind": "design_assumption",
            "rationale": "Sensitivity range for this fixture."}
    cost = {"source_kind": "distributor_observation", "source": "fixture market"}
    components = [
        {"reference": reference, "assembly": assembly, "mpn": mpn, "kind": kind,
         "quantity": 1, "variants": list(variants), "pins": {"1": {"domain": "protected"}},
         "mass_g": mass.copy(), "cost": cost.copy()}
        for reference, assembly, mpn, kind in [
            ("B1", "pack", "PACK", "battery"), ("J1", "pack", "PLUG", "connector"),
            ("U1", "load", "LOAD", "purchased_module"),
        ]
    ]
    model = {
        "schema_version": 1,
        "evidence_boundary": "Fixture, with no physical qualification.",
        "assemblies": [{"id": row["id"]} for row in requirements["assemblies"]],
        "components": components,
        "nets": [{
            "id": "PACK_OUT", "domain": "protected", "variants": list(variants),
            "media": ["wire_harness"],
            "endpoints": [{"reference": row["reference"], "pin": "1"} for row in components],
        }],
        "interfaces": [
            {"id": name, "variants": list(variants), "nets": ["PACK_OUT"],
             "components": ["B1", "J1", "U1"]}
            for name in ("pack-output", "load-input")
        ],
        "variants": variants,
        "design_limits": {"domains": {
            "protected": {"high_current": True}, "bec": {"high_current": True},
            "reserved": {"high_current": False, "reserved": True},
        }},
        "sources": [{"id": "fixture", "source_kind": "design_assumption",
                     "rationale": "Fixture electrical domains."}],
    }
    return model, requirements


def test_load_json(tmp_path):
    from experiments.interconnect_data import load_json

    path = tmp_path / "model.json"
    path.write_text('{"schema_version": 1}', encoding="utf-8")
    assert load_json(path) == {"schema_version": 1}


def test_validation_reports_variant_coverage(connection):
    from experiments.interconnect_data import validate_model, variant_components

    model, requirements = connection
    model["variants"]["carrier"]["description"] = "Carrier geometry choice."
    model["components"].append({
        **model["components"][1], "reference": "J2", "variants": ["carrier"], "pins": {},
    })
    summary = validate_model(model, requirements)
    assert summary["variants"]["harness"]["interfaces"] == ["load-input", "pack-output"]
    assert summary["variants"]["carrier"]["component_count"] == 4
    assert [row["reference"] for row in variant_components(model, "harness")] == ["B1", "J1", "U1"]


def test_deleting_an_assembly_connector_and_nets_cannot_erase_coverage(connection):
    from experiments.interconnect_data import validate_model

    model, requirements = connection
    model["assemblies"] = [row for row in model["assemblies"] if row["id"] != "pack"]
    model["components"] = [row for row in model["components"] if row["assembly"] != "pack"]
    model["nets"] = []
    model["interfaces"] = []
    with pytest.raises(ValueError, match="required assemblies.*pack"):
        validate_model(model, requirements)


def test_deleting_all_connector_declarations_leaves_required_interface_missing(connection):
    from experiments.interconnect_data import validate_model

    model, requirements = connection
    model["components"].pop(1)
    model["nets"][0]["endpoints"].pop(1)
    model["interfaces"][1]["components"].remove("J1")
    model["interfaces"].pop(0)
    with pytest.raises(ValueError, match="required interfaces.*pack-output"):
        validate_model(model, requirements)


def test_connector_deletion_is_detected_even_if_interface_is_rewired(connection):
    from experiments.interconnect_data import validate_model

    model, requirements = connection
    requirements["required_component_kinds"] = {"pack-output": {"connector": 1}}
    model["components"].pop(1)
    model["nets"][0]["endpoints"].pop(1)
    for interface in model["interfaces"]:
        interface["components"].remove("J1")
    with pytest.raises(ValueError, match="pack-output.*connector.*expected at least 1.*found 0"):
        validate_model(model, requirements)


def test_mechanical_interface_uses_real_parts_without_inventing_electrical_pins(connection):
    from experiments.interconnect_data import validate_model

    model, requirements = connection
    requirements["assemblies"][0]["interfaces"].append("pack-retention")
    requirements["mechanical_interfaces"] = ["pack-retention"]
    model["components"].append({
        **model["components"][1], "reference": "F1", "kind": "mount", "pins": {},
    })
    model["interfaces"].append({
        "id": "pack-retention", "kind": "mechanical", "variants": ["carrier", "harness"],
        "components": ["F1"], "nets": [], "mechanical_detail": "Strap spans pack and tray.",
    })
    result = validate_model(model, requirements)
    assert "pack-retention" in result["variants"]["harness"]["interfaces"]
    del model["interfaces"][-1]["mechanical_detail"]
    with pytest.raises(ValueError, match="pack-retention.*mechanical_detail"):
        validate_model(model, requirements)


def test_required_interface_is_checked_in_each_variant(connection):
    from experiments.interconnect_data import validate_model

    model, requirements = connection
    model["interfaces"][0]["variants"].remove("carrier")
    with pytest.raises(ValueError, match="carrier.*required interfaces.*pack-output"):
        validate_model(model, requirements)


def test_dangling_net_pin_is_rejected(connection):
    from experiments.interconnect_data import validate_model

    model, requirements = connection
    model["nets"][0]["endpoints"][0]["pin"] = "NO_SUCH_PIN"
    with pytest.raises(ValueError, match="dangling.*B1.*NO_SUCH_PIN"):
        validate_model(model, requirements)


def test_reserved_voltage_domain_cannot_be_connected(connection):
    from experiments.interconnect_data import validate_model

    model, requirements = connection
    model["nets"][0]["domain"] = "reserved"
    for item in model["components"]:
        item["pins"]["1"]["domain"] = "reserved"
    with pytest.raises(ValueError, match="reserved.*domain"):
        validate_model(model, requirements)


def test_pin_cannot_cross_voltage_domains(connection):
    from experiments.interconnect_data import validate_model

    model, requirements = connection
    model["components"][0]["pins"]["1"]["domain"] = "bec"
    with pytest.raises(ValueError, match="incompatible.*bec.*protected"):
        validate_model(model, requirements)


def test_duplicate_reference_is_rejected(connection):
    from experiments.interconnect_data import validate_model

    model, requirements = connection
    model["components"].append(deepcopy(model["components"][0]))
    with pytest.raises(ValueError, match="duplicate component reference.*B1"):
        validate_model(model, requirements)


@pytest.mark.parametrize("media", [None, [], ["wire_harness", "solderless_breadboard"]])
def test_high_current_path_must_be_explicit_and_off_solderless_contacts(connection, media):
    from experiments.interconnect_data import validate_model

    model, requirements = connection
    model["nets"][0]["media"] = media
    with pytest.raises(ValueError, match="PACK_OUT.*high-current"):
        validate_model(model, requirements)


def test_independent_off_board_requirement_rejects_solderless_if_domain_is_mislabeled(connection):
    from experiments.interconnect_data import validate_model

    model, requirements = connection
    requirements["off_solderless_interfaces"] = ["pack-output"]
    model["design_limits"]["domains"]["protected"]["high_current"] = False
    model["nets"][0]["media"] = ["solderless_breadboard"]
    with pytest.raises(ValueError, match="pack-output.*solderless.*PACK_OUT"):
        validate_model(model, requirements)


def test_marked_solderless_contact_cannot_hide_on_high_current_net(connection):
    from experiments.interconnect_data import validate_model

    model, requirements = connection
    model["components"][1]["mount"] = "solderless_breadboard"
    with pytest.raises(ValueError, match="PACK_OUT.*high-current.*J1"):
        validate_model(model, requirements)


@pytest.mark.parametrize("field", ["mass_g", "cost"])
def test_installed_item_requires_provenance(connection, field):
    from experiments.interconnect_data import validate_model

    model, requirements = connection
    del model["components"][0][field]["source_kind"]
    with pytest.raises(ValueError, match="B1.*source_kind"):
        validate_model(model, requirements)


def test_battery_count_uses_quantity_in_each_variant(connection):
    from experiments.interconnect_data import validate_model

    model, requirements = connection
    model["components"][0]["quantity"] = 2
    with pytest.raises(ValueError, match="battery.*expected 1.*found 2"):
        validate_model(model, requirements)


def test_required_interface_requires_a_connected_component_from_its_assembly(connection):
    from experiments.interconnect_data import validate_model

    model, requirements = connection
    model["interfaces"][0]["components"] = ["U1"]
    with pytest.raises(ValueError, match="pack-output.*pack"):
        validate_model(model, requirements)


def test_included_internals_cannot_declare_separate_mass_and_cost(connection):
    from experiments.interconnect_data import validate_model

    model, requirements = connection
    part = {**model["components"][1], "reference": "R1", "included_in": "U1", "pins": {}}
    part["assembly"] = "load"
    model["components"][2]["bought_assembly"] = {
        "source_kind": "manufacturer_specification", "source": "Fixture module datasheet",
    }
    part["inclusion"] = {
        "source_kind": "manufacturer_specification", "source": "Fixture module assembly drawing",
        "detail": "Module includes the resistor.",
    }
    model["components"].append(part)
    with pytest.raises(ValueError, match="R1.*included.*mass or cost"):
        validate_model(model, requirements)
    del part["mass_g"], part["cost"]
    assert validate_model(model, requirements)["variants"]["harness"]["included_component_count"] == 1


def test_requirements_cover_each_independent_checklist_row():
    from experiments.interconnect_data import load_json

    requirements = load_json("configs/interconnect/requirements.json")
    rows = requirements["assemblies"]
    assert len(rows) == 25
    assert [row["checklist_row"] for row in rows] == list(range(1, 26))
    assert all(row["interfaces"] for row in rows)
    assert requirements["exact_component_counts"]["battery"] == 1
    json.dumps(requirements, allow_nan=False)


def _split_link_fixture(connection):
    model, requirements = connection
    requirements["assemblies"][1]["interfaces"].append("pack-output")
    bridge = model["components"][1]
    bridge["pins"]["2"] = {"domain": "bec"}
    model["components"][2]["pins"]["1"]["domain"] = "bec"
    net = model["nets"][0]
    net["endpoints"] = net["endpoints"][:2]
    model["nets"].append({
        **net, "id": "LOAD_IN", "domain": "bec", "endpoints": [
            {"reference": "J1", "pin": "2"}, {"reference": "U1", "pin": "1"},
        ],
    })
    for interface in model["interfaces"]:
        interface["nets"].append("LOAD_IN")
    return model, requirements


def test_disconnected_interface_fails_with_every_component_and_net_retained(connection):
    from experiments.interconnect_data import validate_model

    model, requirements = _split_link_fixture(connection)
    local = {**model["components"][2], "reference": "R_LOCAL"}
    model["components"].append(local)
    model["nets"][1]["endpoints"][0] = {"reference": "R_LOCAL", "pin": "1"}
    for interface in model["interfaces"]:
        interface["components"].append("R_LOCAL")
    with pytest.raises(ValueError, match="pack-output.*disconnected"):
        validate_model(model, requirements)


def test_converted_multiconductor_interface_keeps_independent_valid_routes(connection):
    from experiments.interconnect_data import validate_model

    model, requirements = _split_link_fixture(connection)
    requirements["electrical_paths"] = {
        "pack-output": {
            "supply": [{"assembly": "pack", "port": "source"}, {"assembly": "load", "port": "sink"}],
            "return": [{"assembly": "pack", "port": "return"}, {"assembly": "load", "port": "return"}],
        },
    }
    pack, bridge, load = model["components"]
    bridge["kind"] = "converter"
    pack["pins"]["1"]["ports"] = ["source"]
    load["pins"]["1"]["ports"] = ["sink"]
    for part in (pack, load):
        part["pins"]["G"] = {"domain": "protected", "ports": ["return"]}
    model["nets"].append({
        **model["nets"][0], "id": "RETURN", "endpoints": [
            {"reference": "B1", "pin": "G"}, {"reference": "U1", "pin": "G"},
        ],
    })
    interface = model["interfaces"][0]
    interface["nets"].append("RETURN")
    interface["transfers"] = [{
        "reference": bridge["reference"], "pins": ["1", "2"],
        "source_kind": "manufacturer_specification", "source": "Fixture converter application drawing",
    }]
    interface["paths"] = [
        {"id": "supply", "pins": [
            {"reference": "B1", "pin": "1"}, {"reference": "J1", "pin": "1"},
            {"reference": "J1", "pin": "2"}, {"reference": "U1", "pin": "1"},
        ]},
        {"id": "return", "pins": [
            {"reference": "B1", "pin": "G"}, {"reference": "U1", "pin": "G"},
        ]},
    ]
    assert validate_model(model, requirements)["variants"]["harness"]["net_count"] == 3
    del interface["transfers"]
    with pytest.raises(ValueError, match="pack-output.*supply.*disconnected"):
        validate_model(model, requirements)


def _real_requirement_fixture(connection, interface_id, first_assembly, second_assembly):
    from experiments.interconnect_data import load_json

    model, _ = connection
    full = load_json("configs/interconnect/requirements.json")
    requirements = {"schema_version": 1, "variants": full["variants"], "assemblies": []}
    for row in full["assemblies"]:
        if interface_id in row["interfaces"]:
            requirements["assemblies"].append({**row, "interfaces": [interface_id]})
    for field in ("electrical_paths", "native_links", "required_path_transfers", "separate_conductors"):
        if interface_id in full.get(field, {}):
            requirements[field] = {interface_id: full[field][interface_id]}
    model["assemblies"] = [{"id": assembly} for assembly in (first_assembly, second_assembly)]
    part, cable, far = model["components"]
    part["assembly"] = cable["assembly"] = first_assembly
    far["assembly"] = second_assembly
    cable["kind"] = "cable"
    model["interfaces"] = [{**model["interfaces"][0], "id": interface_id}]
    return model, requirements


def test_real_csi_requirement_rejects_absent_pi_assembly(connection):
    from experiments.interconnect_data import validate_model

    model, requirements = _real_requirement_fixture(connection, "csi-camera-link", "camera", "pi-compute")
    model["assemblies"].pop()
    model["components"].pop()
    model["interfaces"][0]["components"].remove("U1")
    model["nets"][0]["endpoints"].pop()
    with pytest.raises(ValueError, match="required assemblies.*pi-compute"):
        validate_model(model, requirements)


@pytest.mark.parametrize("native, media", [
    ({"standard": "csi-fpc", "connector_positions": [22, 15], "length_mm": 500}, ["wire_harness"]),
    ({"standard": "csi-fpc", "connector_positions": [15, 15], "length_mm": 500}, ["native_cable"]),
    ({"standard": "csi-fpc", "connector_positions": [22, 15], "length_mm": 200}, ["native_cable"]),
])
def test_real_csi_requirement_rejects_wrong_media_pin_count_or_length(connection, native, media):
    from experiments.interconnect_data import validate_model

    model, requirements = _real_requirement_fixture(connection, "csi-camera-link", "camera", "pi-compute")
    model["components"][1]["native_link"] = native
    model["nets"][0]["media"] = media
    with pytest.raises(ValueError, match="csi-camera-link.*native"):
        validate_model(model, requirements)


@pytest.fixture
def csi_link(connection):
    model, requirements = _real_requirement_fixture(connection, "csi-camera-link", "camera", "pi-compute")
    camera, cable, pi = model["components"]
    camera["kind"] = "camera"
    cable["native_link"] = {"standard": "csi-fpc", "connector_positions": [22, 15], "length_mm": 500}
    for part in model["components"]:
        part["pins"] = {}
    prototype = {**model["nets"][0], "media": ["native_cable"]}
    model["nets"] = []
    interface = model["interfaces"][0]
    interface["nets"] = []
    interface["paths"] = []

    for number, (lane, endpoints) in enumerate(requirements["electrical_paths"]["csi-camera-link"].items(), 1):
        pin = str(number)
        for part, end in zip((pi, camera), endpoints):
            part["pins"][pin] = {"domain": "protected", "ports": [end["port"]]}
        cable["pins"][pin] = {"domain": "protected"}
        relevant_pins = [{"reference": part["reference"], "pin": pin} for part in (pi, cable, camera)]
        model["nets"].append({**prototype, "id": lane, "endpoints": relevant_pins})
        interface["nets"].append(lane)
        interface["paths"].append({"id": lane, "pins": [relevant_pins[0], relevant_pins[-1]]})

    return model, requirements


def test_real_csi_data_lane_open_fails_even_with_ground_and_other_lanes_intact(csi_link):
    from experiments.interconnect_data import validate_model

    model, requirements = csi_link
    assert validate_model(model, requirements)["required_interface_count"] == 1
    data = next(net for net in model["nets"] if net["id"] == "data0_p")
    data["endpoints"].pop(0)
    with pytest.raises(ValueError, match="csi-camera-link.*data0_p.*disconnected"):
        validate_model(model, requirements)


@pytest.mark.parametrize(("keep", "remove"), [("data0_p", "data0_n"), ("clock_p", "data0_p")])
def test_real_csi_rejects_shorted_conductors_with_every_pin_retained(csi_link, keep, remove):
    from experiments.interconnect_data import validate_model

    model, requirements = csi_link
    assert validate_model(model, requirements)["required_interface_count"] == 1
    nets = {net["id"]: net for net in model["nets"]}
    nets[keep]["endpoints"].extend(nets[remove]["endpoints"])
    model["nets"].remove(nets[remove])
    model["interfaces"][0]["nets"].remove(remove)
    with pytest.raises(ValueError, match=f"csi-camera-link.*share.*{keep}"):
        validate_model(model, requirements)


def test_real_rf_requirement_rejects_noncoaxial_media(connection):
    from experiments.interconnect_data import validate_model

    model, requirements = _real_requirement_fixture(
        connection, "gnss-sma-mate", "gnss-antenna", "gnss-receiver"
    )
    model["components"][1]["native_link"] = {"standard": "sma-coax", "length_mm": 200}
    with pytest.raises(ValueError, match="gnss-sma-mate.*native"):
        validate_model(model, requirements)


def test_real_lifecycle_requirement_rejects_a_connected_but_wrong_pi_pin(connection):
    from experiments.interconnect_data import validate_model

    model, requirements = _real_requirement_fixture(connection, "pi-poweroff-complete", "pi-isolation", "pi-compute")
    isolation, common, pi = model["components"]
    esp = {**isolation, "reference": "ESP1", "assembly": "esp32-controller",
           "pins": {"1": {"domain": "protected", "ports": ["pi_poweroff_complete_in"]}}}
    model["components"].append(esp)
    model["assemblies"].append({"id": "esp32-controller"})
    model["nets"][0]["endpoints"].append({"reference": "ESP1", "pin": "1"})
    model["interfaces"][0]["components"].append("ESP1")
    pi["pins"]["1"]["ports"] = ["pi_heartbeat_out"]
    model["interfaces"][0]["paths"] = [{"id": "completion", "pins": [
        {"reference": "U1", "pin": "1"}, {"reference": "ESP1", "pin": "1"},
    ]}]
    with pytest.raises(ValueError, match="pi-poweroff-complete.*completion.*pi_poweroff_complete_out"):
        validate_model(model, requirements)
    pi["pins"]["1"]["ports"] = ["pi_poweroff_complete_out"]
    with pytest.raises(ValueError, match="pi-poweroff-complete.*completion.*pi-isolation.*transfer"):
        validate_model(model, requirements)

    isolation["pins"]["2"] = {"domain": "protected"}
    model["nets"][0]["endpoints"] = [
        {"reference": reference, "pin": "1"} for reference in ("B1", "J1", "U1")
    ]
    model["nets"].append({
        **model["nets"][0], "id": "COMPLETION_ISOLATED", "endpoints": [
            {"reference": "B1", "pin": "2"}, {"reference": "ESP1", "pin": "1"},
        ],
    })
    interface = model["interfaces"][0]
    interface["nets"].append("COMPLETION_ISOLATED")
    interface["paths"][0]["pins"][1:1] = [
        {"reference": "B1", "pin": "1"}, {"reference": "B1", "pin": "2"},
    ]
    interface["transfers"] = [{
        "reference": "B1", "pins": ["1", "2"],
        "source_kind": "manufacturer_specification", "source": "Fixture Ioff buffer drawing",
    }]
    assert validate_model(model, requirements)["required_interface_count"] == 1


def test_factory_battery_inclusion_requires_content_evidence_without_changing_battery_kind(connection):
    from experiments.interconnect_data import validate_model

    model, requirements = connection
    battery = model["components"][0]
    connector = model["components"][1]
    battery["bought_assembly"] = {
        "source_kind": "manufacturer_specification", "source": "Fixture 2S pack datasheet",
    }
    connector["included_in"] = "B1"
    del connector["mass_g"], connector["cost"]
    with pytest.raises(ValueError, match="J1.*inclusion"):
        validate_model(model, requirements)
    connector["inclusion"] = {
        "source_kind": "manufacturer_specification", "source": "Fixture 2S pack wiring drawing, Figure 1",
        "detail": "PACK is supplied with the illustrated PLUG and leads already present.",
    }
    coverage = validate_model(model, requirements)["variants"]["harness"]
    assert coverage["included_component_count"] == 1
    assert battery["kind"] == "battery"


@pytest.mark.parametrize(("interface_id", "first", "second", "positive"), [
    ("aon-3v3-distribution", "always-on-supply", "esp32-controller", "power"),
    ("pack-main-protection", "shared-pack", "pack-protection", "positive"),
])
def test_real_supply_requirement_fails_with_only_ground(connection, interface_id, first, second, positive):
    from experiments.interconnect_data import validate_model

    model, requirements = _real_requirement_fixture(connection, interface_id, first, second)
    interface = model["interfaces"][0]
    required = requirements.get("electrical_paths", {}).get(interface_id, {})
    if "return" in required:
        left, _, right = model["components"]
        for part, end in zip((left, right), required["return"]):
            part["pins"]["1"]["ports"] = [end["port"]]
        interface["paths"] = [{
            "id": "return",
            "pins": [{"reference": left["reference"], "pin": "1"}, {"reference": right["reference"], "pin": "1"}],
        }]
    with pytest.raises(ValueError, match=f"{interface_id}.*missing required electrical paths.*{positive}"):
        validate_model(model, requirements)


def test_gnss_rf_and_bias_can_share_the_documented_coax_center(connection):
    from experiments.interconnect_data import load_json, validate_model

    model, requirements = _real_requirement_fixture(
        connection, "gnss-sma-mate", "gnss-antenna", "gnss-receiver"
    )
    full = load_json("configs/interconnect/requirements.json")
    for row in requirements["assemblies"]:
        row["interfaces"].append("gnss-antenna-bias")
    for field in ("electrical_paths", "native_links"):
        requirements[field]["gnss-antenna-bias"] = full[field]["gnss-antenna-bias"]

    antenna, coax, receiver = model["components"]
    coax["native_link"] = {"standard": "sma-coax", "length_mm": 200}
    for part in (antenna, receiver):
        part["pins"]["1"]["ports"] = ["sma_center"]
        part["pins"]["2"] = {"domain": "protected", "ports": ["sma_shield"]}
    coax["pins"]["2"] = {"domain": "protected"}
    center = model["nets"][0]
    center["media"] = ["native_cable"]
    model["nets"].append({
        **center, "id": "SHIELD", "endpoints": [
            {"reference": part["reference"], "pin": "2"} for part in (antenna, coax, receiver)
        ],
    })

    def path(name, pin):
        return {"id": name, "pins": [
            {"reference": receiver["reference"], "pin": pin},
            {"reference": antenna["reference"], "pin": pin},
        ]}

    rf = model["interfaces"][0]
    rf["nets"].append("SHIELD")
    rf["paths"] = [path("center", "1"), path("shield", "2")]
    model["interfaces"].append({
        **rf, "id": "gnss-antenna-bias", "nets": [center["id"]], "paths": [path("bias", "1")],
    })
    assert validate_model(model, requirements)["required_interface_count"] == 2


def test_independent_checklist_electrical_links_have_conductors_or_specific_closure():
    from experiments.interconnect_data import load_json

    requirements = load_json("configs/interconnect/requirements.json")
    all_ids = {name for row in requirements["assemblies"] for name in row["interfaces"]}
    mechanical = set(requirements["mechanical_interfaces"])
    conductors = set(requirements["electrical_paths"])
    closure = set(requirements["conductor_closure"])
    assert mechanical.isdisjoint(conductors | closure)
    assert conductors.isdisjoint(closure)
    assert mechanical | conductors | closure == all_ids
    assert closure == {"service-source-exclusion", "vehicle-harness-interfaces"}


def test_reserve_charger_feedback_can_tap_the_post_shunt_kelvin_net(connection):
    from experiments.interconnect_data import validate_model

    model, requirements = _real_requirement_fixture(
        connection, "reserve-charge-sense", "reserve-charger", "reserve-charger"
    )
    model["assemblies"].pop()
    shunt, divider, charger = model["components"]
    shunt["pins"] = {
        "1": {"domain": "protected", "ports": ["reserve_charge_shunt_source_kelvin"]},
        "2": {"domain": "protected", "ports": [
            "reserve_charge_shunt_bank_kelvin", "reserve_charge_voltage_pickoff",
        ]},
    }
    divider["pins"] = {"1": {"domain": "protected"}, "2": {"domain": "protected"}}
    charger["pins"] = {
        "1": {"domain": "protected", "ports": ["reserve_charge_meter_source"]},
        "2": {"domain": "protected", "ports": ["reserve_charge_meter_bank"]},
        "3": {"domain": "protected", "ports": ["reserve_charge_vfb"]},
    }

    def pin(part, name):
        return {"reference": part["reference"], "pin": name}

    prototype = model["nets"][0]
    model["nets"] = [
        {**prototype, "id": "CHARGE_SOURCE", "endpoints": [pin(shunt, "1"), pin(charger, "1")]},
        {**prototype, "id": "CHARGE_BANK", "endpoints": [pin(shunt, "2"), pin(charger, "2"), pin(divider, "1")]},
        {**prototype, "id": "DIVIDED_VOLTAGE", "endpoints": [pin(divider, "2"), pin(charger, "3")]},
    ]
    interface = model["interfaces"][0]
    interface["nets"] = [net["id"] for net in model["nets"]]
    interface["paths"] = [
        {"id": "kelvin-source", "pins": [pin(shunt, "1"), pin(charger, "1")]},
        {"id": "kelvin-bank", "pins": [pin(shunt, "2"), pin(charger, "2")]},
        {"id": "voltage", "pins": [pin(shunt, "2"), pin(divider, "1"), pin(divider, "2"), pin(charger, "3")]},
    ]
    interface["transfers"] = [{
        "reference": divider["reference"], "pins": ["1", "2"],
        "source_kind": "manufacturer_specification", "source": "Fixture manufacturer's feedback network",
    }]
    assert validate_model(model, requirements)["required_interface_count"] == 1


def test_bought_assembly_needs_explicit_scope_to_supply_other_function(connection):
    from experiments.interconnect_data import validate_model

    model, requirements = connection
    parent = model["components"][0]
    child = model["components"][2]
    evidence = {"source_kind": "manufacturer_specification", "source": "Donor equipment list"}
    parent["bought_assembly"] = dict(evidence)
    child["included_in"] = parent["reference"]
    child["inclusion"] = {**evidence, "detail": "Supplied load is installed intact."}
    del child["mass_g"], child["cost"]
    with pytest.raises(ValueError, match="assembly"):
        validate_model(model, requirements)
    parent["bought_assembly"]["included_assemblies"] = {"load": evidence}
    assert validate_model(model, requirements)["variants"]["harness"]["included_component_count"] == 1
    parent["bought_assembly"]["included_assemblies"]["load"] = {"source_kind": "design_assumption","rationale": "Guess"}
    with pytest.raises(ValueError, match="evidence"):
        validate_model(model, requirements)


def test_multifunction_part_credits_only_the_specified_native_pin(connection):
    from experiments.interconnect_data import validate_model
    model, req = connection
    req["assemblies"][1]["interfaces"].append("pack-output")
    req["electrical_paths"]={"pack-output":{"sense":[
        {"assembly":"pack","port":"sense_out"},{"assembly":"pack","port":"sense_in"}]}}
    model["components"][0]["pins"]["1"]["ports"]=["sense_out"]
    pin=model["components"][2]["pins"]["1"]
    pin["ports"]=["sense_in"]
    model["interfaces"][0]["paths"]=[{"id":"sense","pins":[{"reference":"B1","pin":"1"},{"reference":"U1","pin":"1"}]}]
    with pytest.raises(ValueError,match="sense_in"):
        validate_model(model,req)
    pin["functional_assemblies"]={"pack":{"source_kind":"manufacturer_specification","source":"Fixture dual-function package pin table"}}
    assert validate_model(model,req)["variants"]["harness"]["installed_component_count"]==3
    model["components"][2]["pins"]["2"] = pin.copy()
    del pin["functional_assemblies"]
    with pytest.raises(ValueError,match="sense_in"):
        validate_model(model,req)


@pytest.mark.parametrize("omitted", ["R521","C401","C203","R610","R519","R104"])
def test_critical_local_component_cannot_be_removed_from_bom_and_net_graph(omitted):
    from experiments.interconnect_data import validate_model
    import json
    from pathlib import Path
    base=Path(__file__).resolve().parents[1]/"configs/interconnect"
    def load(name):return json.loads((base/(name+".json")).read_text())
    m=load("model");req=load("requirements")
    m["components"]=[c for c in m["components"] if c["reference"]!=omitted]
    for net in m["nets"]:net["endpoints"]=[e for e in net["endpoints"] if e["reference"]!=omitted]
    with pytest.raises(ValueError):
        validate_model(m,req)


def test_ordinary_three_wire_y_would_short_separate_throttle_and_steering_inputs():
    from pathlib import Path
    from experiments.interconnect_data import validate_model
    base=Path(__file__).resolve().parents[1]/"configs/interconnect"
    design=json.loads((base/"model.json").read_text())
    req=json.loads((base/"requirements.json").read_text())
    refs={c["reference"]:c for c in design["components"]}
    nets={n["id"]:n for n in design["nets"]}
    # Join every pin and wire of the steering net to throttle as a stock Y would.
    victim=nets["STEER_PWM_SAFE"]
    for point in victim["endpoints"]:
        refs[point["reference"]]["pins"][point["pin"]]["net"]="ESC_PWM_SAFE"
    nets["ESC_PWM_SAFE"]["endpoints"].extend(victim["endpoints"])
    design["nets"].remove(victim)
    with pytest.raises(ValueError,match="circuit support.*(PCB10|J1117)"):
        validate_model(design,req)
