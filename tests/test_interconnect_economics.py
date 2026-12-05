import json

import pytest


def offer(prices, *, minimum=1, order_multiple=1, displayed=1, source_kind="distributor_observation"):
    provenance = (
        {"observed_date": "2026-12-04", "source": "https://example.invalid/fixture",
         "lifecycle_observed": "active", "stock_observed": 999}
        if source_kind == "distributor_observation"
        else {"rationale": "Fixture budget sensitivity."}
    )
    return {
        "source_kind": source_kind,
        **provenance,
        "package": "cut tape",
        "minimum_order": minimum,
        "minimum_order_verified": minimum is not None,
        "minimum_displayed_price_quantity": displayed,
        "order_multiple": order_multiple,
        "prices": prices,
    }


def model_for_order():
    contact = {
        "reference": "X1", "assembly": "interface", "mpn": "CONTACT", "quantity": 4,
        "variants": ["harness"], "kind": "connector_contact", "pins": {},
        "cost": {"source_kind": "distributor_observation", "source": "fixture market"},
        "mass_g": {"source_kind": "design_assumption", "rationale": "Fixture sensitivity.",
                   "low": 0.04, "nominal": 0.05, "high": 0.06},
    }
    return {"variants": {"harness": {}}, "components": [contact]}


def test_combining_five_rovers_crosses_contact_price_break():
    from experiments.interconnect_economics import variant_report

    model = model_for_order()
    market = {"currency": "USD", "items": {"CONTACT": offer({"1": 0.2, "10": 0.17})}}
    one = variant_report(model, market, "harness", 1)
    five = variant_report(model, market, "harness", 5)
    assert one["procurement"]["items"]["CONTACT"]["required_quantity"] == 4
    assert one["procurement"]["material_cost_usd"] == 0.8
    assert five["procurement"]["items"]["CONTACT"]["purchased_quantity"] == 20
    assert five["procurement"]["items"]["CONTACT"]["selected_price_break"] == 10
    assert five["procurement"]["material_cost_usd"] == 3.4
    assert one["installed_mass"] == five["installed_mass"]


def test_contact_first_displayed_price_is_not_reported_as_verified_moq():
    from experiments.interconnect_economics import procurement_order

    market = {"currency": "USD", "items": {
        "CONTACT": offer({"100": 0.0579}, minimum=None, displayed=100),
    }}
    item = procurement_order({"CONTACT": 4}, market)["items"]["CONTACT"]
    assert item["purchased_quantity"] == 100
    assert item["spares"] == 96
    assert item["selected_price_break"] == 100
    assert item["extended_material_cost_usd"] == 5.79
    assert item["minimum_order"] is None
    assert item["minimum_order_verified"] is False
    assert item["minimum_displayed_price_quantity"] == 100


def test_extra_price_break_lot_may_cost_less_with_package_rounding():
    from experiments.interconnect_economics import procurement_order

    market = {"currency": "USD", "items": {
        "CONTACT": offer({"1": 1.0, "7": 0.45, "14": 0.41}, order_multiple=3),
    }}
    item = procurement_order({"CONTACT": 5}, market)["items"]["CONTACT"]
    assert item["purchased_quantity"] == 9
    assert item["spares"] == 4
    assert item["selected_price_break"] == 7
    assert item["extended_material_cost_usd"] == 4.05
    assert item["package"] == "cut tape"


def test_reel_offer_has_its_own_package_price_breaks():
    from experiments.interconnect_economics import procurement_order

    cut_tape = offer({"100": 0.0579}, minimum=None, displayed=100)
    reel = offer({"5000": 0.03164}, minimum=None, displayed=5000, order_multiple=5000)
    reel["package"] = "tape and reel"
    cut_tape["alternate_offers"] = [reel]
    market = {"currency": "USD", "items": {"CONTACT": cut_tape}}
    choice = procurement_order({"CONTACT": 4600}, market)["items"]["CONTACT"]
    assert choice["purchased_quantity"] == 5000
    assert choice["extended_material_cost_usd"] == 158.2
    assert choice["package"] == "tape and reel"


def test_purchased_spares_do_not_increase_installed_mass():
    from experiments.interconnect_economics import variant_report

    market = {"currency": "USD", "items": {"CONTACT": offer({"100": 0.1}, minimum=100, displayed=100)}}
    report = variant_report(model_for_order(), market, "harness", 1)
    assert report["procurement"]["items"]["CONTACT"]["spares"] == 96
    assert report["installed_mass"]["total_g"] == {"low": 0.16, "nominal": 0.2, "high": 0.24}
    assert report["installed_mass"]["by_source_kind_g"]["design_assumption"]["nominal"] == 0.2


def test_unquoted_delivery_costs_remain_explicit():
    from experiments.interconnect_economics import procurement_order

    order = procurement_order({"CONTACT": 1}, {"currency": "USD", "items": {"CONTACT": offer({"1": 0.1})}})
    assert order["items"]["CONTACT"]["unquoted_charges"] == order["unquoted_charges"]
    assert order["unquoted_charges"] == {
        "shipping": None, "tax": None, "tariff": None, "assembly": None, "labor": None,
    }
    assert order["delivered_cost_usd"] is None


def test_assumed_cost_range_is_not_reported_as_an_observed_quote():
    from experiments.interconnect_economics import procurement_order

    market = {"currency": "USD", "items": {
        "CONTACT": offer({"1": {"low": 0.1, "nominal": 0.2, "high": 0.4}}, source_kind="design_assumption"),
    }}
    order = procurement_order({"CONTACT": 4}, market)
    item = order["items"]["CONTACT"]
    assert item["provenance"]["source_kind"] == "design_assumption"
    assert "observed_date" not in item["provenance"]
    assert item["estimated"] is True
    assert item["material_cost_range_usd"] == {"low": 0.4, "nominal": 0.8, "high": 1.6}
    assert order["material_cost_range_usd"] == item["material_cost_range_usd"]
    json.dumps(order, allow_nan=False)


@pytest.mark.parametrize("items", [{}, {"CONTACT": offer(None)}, {"CONTACT": offer({"1": 0})}])
def test_missing_or_zero_price_is_rejected(items):
    from experiments.interconnect_economics import procurement_order

    with pytest.raises(ValueError, match="CONTACT.*price"):
        procurement_order({"CONTACT": 1}, {"currency": "USD", "items": items})


@pytest.mark.parametrize("mass", [None, {}, {"low": 0, "nominal": 0, "high": 0, "source_kind": "manufacturer_specification"}])
def test_missing_or_zero_installed_mass_is_rejected(mass):
    from experiments.interconnect_economics import installed_mass

    model = model_for_order()
    model["components"][0]["mass_g"] = mass
    with pytest.raises(ValueError, match="X1.*mass"):
        installed_mass(model, "harness")


def test_included_module_internals_do_not_require_a_second_purchase():
    from experiments.interconnect_economics import variant_report

    model = model_for_order()
    model["components"][0]["kind"] = "purchased_module"
    model["components"][0]["bought_assembly"] = {
        "source_kind": "manufacturer_specification", "source": "Fixture module manual",
    }
    model["components"].append({
        "reference": "R_INSIDE", "assembly": "interface", "mpn": "RESISTOR", "quantity": 99,
        "variants": ["harness"], "kind": "resistor", "pins": {}, "included_in": "X1",
        "inclusion": {
            "source_kind": "manufacturer_specification", "source": "Fixture module manual",
            "detail": "The resistor is installed on X1 by the manufacturer.",
        },
    })
    market = {"currency": "USD", "items": {"CONTACT": offer({"1": 0.2})}}
    report = variant_report(model, market, "harness", 1)
    assert list(report["procurement"]["items"]) == ["CONTACT"]
    assert report["installed_mass"]["total_g"]["nominal"] == 0.2
    assert report["included_components"] == [{"reference": "R_INSIDE", "included_in": "X1"}]


def test_tools_are_one_order_for_five_rovers_and_excluded_from_installed_mass():
    from experiments.interconnect_economics import variant_report

    model = model_for_order()
    model["variants"]["harness"]["tools"] = {"CRIMPER": 1}
    market = {"currency": "USD", "items": {
        "CONTACT": offer({"1": 0.2}), "CRIMPER": offer({"1": 100}),
    }}
    report = variant_report(model, market, "harness", 5)
    assert report["procurement"]["material_cost_usd"] == 4.0
    assert report["tooling"]["material_cost_usd"] == 100.0
    assert report["tooling"]["items"]["CRIMPER"]["required_quantity"] == 1
    assert report["installed_mass"]["total_g"]["nominal"] == 0.2


def test_source_snapshot_retains_price_history_and_matches_sourcing_examples():
    from experiments.interconnect_data import load_json
    from experiments.interconnect_economics import procurement_order

    market = load_json("configs/interconnect/market.json")
    parts = {"0430250400": 1, "0430200400": 1, "0430300007": 4, "0430310007": 4}
    one = procurement_order(parts, market)
    five = procurement_order({mpn: count * 5 for mpn, count in parts.items()}, market)
    assert one["material_cost_usd"] == 2.82
    assert five["material_cost_usd"] == 12.80
    assert market["items"]["0430250400"]["earlier_observations"][0]["prices"]["10"] == 0.356
    assert market["items"]["0430300007"]["mass_g"]["nominal"] == 0.061
    assert market["items"]["0797580002"]["stock_observed"] == 0
    assert market["items"]["SXH-001T-P0.6N"]["minimum_order"] is None


def test_payable_cent_tie_uses_fewer_pieces_within_one_offer():
    from experiments.interconnect_economics import procurement_order

    market = {"currency": "USD", "items": {"CONTACT": offer({"1": 0.051, "2": 0.025})}}
    item = procurement_order({"CONTACT": 1}, market)["items"]["CONTACT"]
    assert item["extended_material_cost_usd"] == 0.05
    assert item["purchased_quantity"] == 1


def test_observed_price_and_modeled_package_increment_preserve_distinct_provenance():
    from experiments.interconnect_data import load_json
    from experiments.interconnect_economics import procurement_order

    market = load_json("configs/interconnect/market.json")
    for quantity, selected_increment in ((4, 1), (4600, 5000)):
        item = procurement_order({"SXH-001T-P0.6N": quantity}, market)["items"]["SXH-001T-P0.6N"]
        assert item["provenance"]["source_kind"] == "distributor_observation"
        assert item["order_multiple"] == selected_increment
        assert item["order_multiple_basis"]["source_kind"] == "design_assumption"
        assert item["order_multiple_basis"]["rationale"]
