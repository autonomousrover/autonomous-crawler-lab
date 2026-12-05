"""Material procurement and installed mass for complete interconnect variants.

Prices are in USD per piece, even for fixed-size packages. The order chooses
the least nominal outlay permitted by a listed break and the package multiple.
Mass totals describe one installed rover. Tooling is a separate order.
"""

from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from experiments.interconnect_data import (
    ESTIMATED_SOURCE_KINDS,
    RANGE_KEYS,
    _accounted_components,
    _mapping,
    _number,
    _positive_integer,
    _provenance,
    _range,
    _text,
    variant_components,
)


DISTRIBUTOR_KINDS = {"distributor_observation", "fabricator_observation"}
UNQUOTED_CHARGES = ("shipping", "tax", "tariff", "assembly", "labor")
CENTS = Decimal("0.01")


def _money(value):
    return value.quantize(CENTS, rounding=ROUND_HALF_UP)


def _range_dict(values):
    return {key: float(value) for key, value in zip(RANGE_KEYS, values)}


def _sum_ranges(ranges):
    totals = [Decimal(0)] * len(RANGE_KEYS)
    for values in ranges:
        for index, amount in enumerate(values):
            totals[index] += amount
    return totals


def _priced_breaks(offer, mpn, estimated):
    prices = offer.get("prices")
    if not isinstance(prices, dict) or not prices:
        raise ValueError(f"{mpn} has no required price")
    breaks = {}
    for threshold, value in prices.items():
        try:
            count = int(threshold)
        except (ValueError, TypeError, OverflowError):
            raise ValueError(f"{mpn} invalid price break {threshold!r}") from None
        if count < 1 or str(count) != str(threshold) or count in breaks:
            raise ValueError(f"{mpn} invalid price break {threshold!r}")
        if estimated:
            breaks[count] = _range(value, f"{mpn} estimated price at {count}")
        else:
            amount = _number(value, f"{mpn} unit price at {count}", strictly_positive=True)
            breaks[count] = (amount, amount, amount)
    return breaks


def _price_provenance(offer, mpn):
    kind = _provenance(offer, f"{mpn} price")
    provenance = {"source_kind": kind}
    if kind in ESTIMATED_SOURCE_KINDS:
        provenance["rationale"] = offer["rationale"]
        if "basis_sources" in offer:
            provenance["basis_sources"] = offer["basis_sources"]
        return provenance
    if kind not in DISTRIBUTOR_KINDS:
        raise ValueError(f"{mpn} price source_kind must describe an offer or an estimate")
    observed = offer.get("observed_date")
    try:
        date.fromisoformat(observed)
    except (TypeError, ValueError):
        raise ValueError(f"{mpn} observed price needs an ISO observed_date") from None
    for field in ("source", "observed_date", "stock_observed", "lifecycle_observed",
                  "seller_sku", "cache_evidence", "source_note"):
        provenance[field] = offer.get(field)
    return provenance


def _order_item(mpn, required, offer):
    if offer.get("mpn", mpn) != mpn:
        raise ValueError(f"{mpn} market entry contains a different MPN")
    # Fail on a missing price even for catalog records with other usable facts.
    if not offer.get("prices"):
        raise ValueError(f"{mpn} has no required price")
    provenance = _price_provenance(offer, mpn)
    estimated = provenance["source_kind"] in ESTIMATED_SOURCE_KINDS
    breaks = _priced_breaks(offer, mpn, estimated)
    package = _text(offer.get("package"), f"{mpn} package")
    multiple = _positive_integer(offer.get("order_multiple"), f"{mpn} order_multiple")
    increment_basis = offer.get("order_multiple_basis", {
        "source_kind": "design_assumption",
        "rationale": "Order uses the modeled package increment. No verification evidence was supplied.",
    })
    _provenance(increment_basis, f"{mpn} order_multiple_basis")
    minimum = offer.get("minimum_order")
    verified = offer.get("minimum_order_verified")
    if type(verified) is not bool or (verified and minimum is None):
        raise ValueError(f"{mpn} minimum_order_verified needs a verified minimum or explicit false")
    if minimum is not None:
        _positive_integer(minimum, f"{mpn} minimum_order")
    displayed = _positive_integer(
        offer.get("minimum_displayed_price_quantity"), f"{mpn} minimum_displayed_price_quantity"
    )
    if displayed != min(breaks):
        raise ValueError(f"{mpn} minimum displayed price quantity must match the first price break")
    floor = max(required, minimum or 1, displayed)
    quantities = {((max(floor, quantity) + multiple - 1) // multiple) * multiple for quantity in breaks}
    candidates = []
    for quantity in quantities:
        threshold = max(value for value in breaks if value <= quantity)
        candidates.append((_money(breaks[threshold][1] * quantity), quantity, threshold))
    _, purchased, selected = min(candidates)
    unit_costs = breaks[selected]
    extended = tuple(_money(amount * purchased) for amount in unit_costs)
    return {
        "mpn": mpn,
        "required_quantity": required,
        "purchased_quantity": purchased,
        "spares": purchased - required,
        "package": package,
        "order_multiple": multiple,
        "order_multiple_basis": increment_basis,
        "minimum_order": minimum,
        "minimum_order_verified": verified,
        "minimum_displayed_price_quantity": displayed,
        "selected_price_break": selected,
        "unit_material_cost_usd": float(unit_costs[1]),
        "unit_material_cost_range_usd": _range_dict(unit_costs),
        "extended_material_cost_usd": float(extended[1]),
        "material_cost_range_usd": _range_dict(extended),
        "estimated": estimated,
        "provenance": provenance,
        "unquoted_charges": dict.fromkeys(UNQUOTED_CHARGES),
    }, extended


def procurement_order(required: dict[str, int], market: dict) -> dict:
    """Price a combined order, including minimums and material-only ranges."""
    if market.get("currency") != "USD":
        raise ValueError("market currency must be USD")
    offers = _mapping(market.get("items"), "market items")
    items = {}
    extended_ranges = []
    for mpn in required:
        _text(mpn, "required MPN")
    for mpn in sorted(required):
        quantity = _positive_integer(required[mpn], f"{mpn} required quantity")
        offer = offers.get(mpn)
        if not isinstance(offer, dict):
            raise ValueError(f"{mpn} has no required price")
        alternates = offer.get("alternate_offers", [])
        if not isinstance(alternates, list) or any(not isinstance(row, dict) for row in alternates):
            raise ValueError(f"{mpn} alternate_offers must contain offer records")
        priced = [row for row in (offer, *alternates) if row.get("prices")]
        if not priced:
            raise ValueError(f"{mpn} has no required price")
        candidates = [_order_item(mpn, quantity, row) for row in priced]
        items[mpn], extended = min(
            candidates, key=lambda row: (row[1][1], row[0]["purchased_quantity"])
        )
        extended_ranges.append(extended)
    totals = _sum_ranges(extended_ranges)
    return {
        "currency": "USD",
        "items": items,
        "material_cost_usd": float(totals[1]),
        "material_cost_range_usd": _range_dict(totals),
        "has_estimates": any(item["estimated"] for item in items.values()),
        "unquoted_charges": dict.fromkeys(UNQUOTED_CHARGES),
        "delivered_cost_usd": None,
    }


def installed_mass(model: dict, variant: str) -> dict:
    """Total per-rover mass from installed quantities and per-piece gram ranges."""
    ranges_by_class = defaultdict(list)
    rows = {}
    for component in _accounted_components(variant_components(model, variant)):
        reference = component["reference"]
        quantity = _positive_integer(component.get("quantity"), f"{reference} quantity")
        mass = component.get("mass_g")
        unit = _range(mass, f"{reference} mass_g")
        source_kind = _provenance(mass, f"{reference} mass_g")
        total = tuple(value * quantity for value in unit)
        rows[reference] = {
            "mpn": component["mpn"],
            "installed_quantity": quantity,
            "unit_mass_g": _range_dict(unit),
            "installed_mass_g": _range_dict(total),
            "provenance": {key: value for key, value in mass.items() if key not in RANGE_KEYS},
        }
        ranges_by_class[source_kind].append(total)
    return {
        "items": rows,
        "total_g": _range_dict(_sum_ranges(total for rows in ranges_by_class.values() for total in rows)),
        "by_source_kind_g": {
            kind: _range_dict(_sum_ranges(ranges)) for kind, ranges in sorted(ranges_by_class.items())
        },
    }


def variant_report(model: dict, market: dict, variant: str, units: int) -> dict:
    """Compare the price outlay for a fleet with the mass of one installed rover."""
    _positive_integer(units, "rover count")
    components = variant_components(model, variant)
    required = Counter()
    installed = []
    for component in _accounted_components(components):
        reference = component["reference"]
        quantity = _positive_integer(component.get("quantity"), f"{reference} quantity")
        _provenance(component.get("cost"), f"{reference} cost")
        required[component["mpn"]] += units * quantity
        installed.append(component)

    order = procurement_order(required, market)
    for component in installed:
        mpn = component["mpn"]
        if component["cost"]["source_kind"] != order["items"][mpn]["provenance"]["source_kind"]:
            raise ValueError(f"{component['reference']} cost source_kind disagrees with market price for {mpn}")
    variant_data = model["variants"][variant]
    tools = procurement_order(variant_data.get("tools", {}), market)
    return {
        "variant": variant,
        "units": units,
        "procurement": order,
        "tooling": tools,
        "installed_mass": installed_mass(model, variant),
        "included_components": [
            {"reference": component["reference"], "included_in": component["included_in"]}
            for component in components if "included_in" in component
        ],
    }
