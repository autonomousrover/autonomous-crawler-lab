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
