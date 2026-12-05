"""Canonical interconnect model loading, variant selection and coverage checks.

Collections with IDs are arrays. Variants, voltage domains and component pins
are keyed objects. Net endpoints use component references and native pin
numbers, so the same records can drive both CAD exports and coverage checks.
Requirements are maintained independently of installed model records.
"""

import json
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path


SOURCE_KINDS = {
    "calculation",
    "design_assumption",
    "distributor_observation",
    "fabricator_observation",
    "manufacturer_specification",
    "measured",
}
ESTIMATED_SOURCE_KINDS = {"calculation", "design_assumption"}
RANGE_KEYS = ("low", "nominal", "high")
MEDIA = {
    "inside_module",
    "native_cable",
    "off_board",
    "pcb",
    "solderless_breadboard",
    "wire_harness",
}


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _invalid_constant(value):
    raise ValueError(f"nonfinite JSON number: {value}")


def load_json(path):
    """Load a UTF-8 JSON document and reject duplicate keys and nonfinite numbers."""
    with Path(path).open(encoding="utf-8") as file:
        return json.load(file, object_pairs_hook=_unique_object, parse_constant=_invalid_constant)


def _mapping(value, label):
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be an object")
    return value


def _text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a nonempty string")
    return value


def _positive_integer(value, label):
    if type(value) is not int or value < 1:
        raise ValueError(f"{label} must be a positive integer")
    return value


def _number(value, label, *, strictly_positive=False):
    try:
        if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
            raise ValueError
        result = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError(f"{label} must be a finite number") from None
    if not result.is_finite() or result < 0 or (strictly_positive and result == 0):
        qualification = "positive" if strictly_positive else "nonnegative"
        raise ValueError(f"{label} must be a finite {qualification} number")
    return result


def _range(value, label):
    record = _mapping(value, label)
    low, nominal, high = (
        _number(record.get(key), f"{label} {key}", strictly_positive=key != "low")
        for key in RANGE_KEYS
    )
    if not low <= nominal <= high:
        raise ValueError(f"{label} must satisfy low <= nominal <= high")
    return low, nominal, high


def _provenance(record, label):
    record = _mapping(record, label)
    kind = _text(record.get("source_kind"), f"{label} source_kind")
    if kind not in SOURCE_KINDS:
        raise ValueError(f"{label} unknown source_kind {kind!r}")
    if kind in ESTIMATED_SOURCE_KINDS:
        _text(record.get("rationale"), f"{label} rationale")
    else:
        _text(record.get("source"), f"{label} source")
    return kind


def _index(records, field, label):
    if not isinstance(records, list):
        raise ValueError(f"{label} records must be an array")
    result = {}
    for record in records:
        key = _text(_mapping(record, label).get(field), f"{label} {field}")
        if key in result:
            raise ValueError(f"duplicate {label} {field}: {key}")
        result[key] = record
    return result


def _names(values, label, *, allow_empty=False):
    if not isinstance(values, list) or (not values and not allow_empty):
        raise ValueError(f"{label} must be an array of unique names")
    names = {_text(value, label) for value in values}
    if len(names) != len(values):
        raise ValueError(f"duplicate {label}")
    return names


def _coverage(available, required, label):
    missing = required - available
    if missing:
        raise ValueError(f"{label}: {', '.join(sorted(missing))}")


def _record_variants(records, variants, label):
    active = {}
    for identifier, record in records.items():
        selected = _names(record.get("variants"), f"{label} {identifier} variants")
        _coverage(set(variants), selected, f"{label} {identifier} unknown variants")
        active[identifier] = selected
    return active


def variant_components(model: dict, variant: str) -> list[dict]:
    """Return all component records declared for the selected variant in model order."""
    if variant not in model["variants"]:
        raise ValueError(f"unknown variant: {variant}")
    return [component for component in model["components"] if variant in component["variants"]]


def _bought_evidence(record, label):
    if _provenance(record, label) not in {
        "manufacturer_specification", "distributor_observation", "measured",
    }:
        raise ValueError(f"{label} needs evidence of the bought assembly or supplied contents")


def _accounted_components(components):
    """Resolve included rows within one installed population before totaling it."""
    by_reference = {component["reference"]: component for component in components}
    if len(by_reference) != len(components):
        raise ValueError("duplicate component reference in installed population")
    for component in components:
        reference = component["reference"]
        if "included_in" not in component:
            yield component
            continue
        parent_ref = _text(component["included_in"], f"{reference} included_in")
        parent = by_reference.get(parent_ref)
        if not parent or "included_in" in parent:
            raise ValueError(f"{reference} included_in must name an installed bought assembly: {parent_ref}")
        _bought_evidence(parent.get("bought_assembly"), f"{reference} {parent_ref} bought_assembly")
        if "mass_g" in component or "cost" in component:
            raise ValueError(f"{reference} included part cannot declare separate mass or cost")
        inclusion = component.get("inclusion")
        _bought_evidence(inclusion, f"{reference} inclusion")
        _text(inclusion.get("detail"), f"{reference} inclusion detail")
        if component.get("kind") == "battery":
            raise ValueError(f"{reference} battery must be accounted explicitly")
        if component.get("assembly") != parent.get("assembly"):
            scopes = _mapping(parent["bought_assembly"].get("included_assemblies", {}),
                              f"{parent_ref} bought assembly scope")
            assembly = component["assembly"]
            if assembly not in scopes:
                raise ValueError(f"{reference} assembly {assembly} is outside its parent assembly scope")
            _bought_evidence(scopes[assembly], f"{reference} cross-assembly inclusion evidence")


def _validate_components(components, assemblies, domains):
    for reference, component in components.items():
        assembly = _text(component.get("assembly"), f"{reference} assembly")
        if assembly not in assemblies:
            raise ValueError(f"{reference} unknown assembly: {assembly}")
        _text(component.get("mpn"), f"{reference} MPN")
        _text(component.get("kind"), f"{reference} component kind")
        _positive_integer(component.get("quantity"), f"{reference} quantity")
        if "bought_assembly" in component:
            _bought_evidence(component["bought_assembly"], f"{reference} bought_assembly")
        if "included_in" not in component:
            _range(component.get("mass_g"), f"{reference} mass_g")
            _provenance(component["mass_g"], f"{reference} mass_g")
            _provenance(component.get("cost"), f"{reference} cost")
        for pin, fields in _mapping(component.get("pins"), f"{reference} pins").items():
            _text(pin, f"{reference} pin")
            domain = _text(_mapping(fields, f"{reference}.{pin}").get("domain"), f"{reference}.{pin} domain")
            if domain not in domains:
                raise ValueError(f"{reference}.{pin} unknown domain: {domain}")
            for function, evidence in _mapping(fields.get("functional_assemblies", {}),
                                                f"{reference}.{pin} functional assemblies").items():
                if function not in assemblies:
                    raise ValueError(f"{reference}.{pin} unknown functional assembly: {function}")
                _bought_evidence(evidence, f"{reference}.{pin} multifunction package pin evidence")
            if "ports" in fields:
                _names(fields["ports"], f"{reference}.{pin} ports")


def _validate_nets(nets, domains, components, net_variants, component_variants):
    active_connections = {}
    pin_nets = {}
    for net_id, net in nets.items():
        domain = _text(net.get("domain"), f"{net_id} net domain")
        fields = domains.get(domain)
        if fields is None:
            raise ValueError(f"{net_id} unknown domain: {domain}")
        if fields.get("reserved", False):
            raise ValueError(f"{net_id} reserved voltage domain cannot be connected: {domain}")

        net_high_current = net.get("high_current", False)
        if type(net_high_current) is not bool:
            raise ValueError(f"{net_id} high_current must be boolean")
        high_current = fields["high_current"] or net_high_current
        label = f"{net_id} high-current path media" if high_current else f"{net_id} path media"
        media = _names(net.get("media"), label)
        _coverage(MEDIA, media, f"{label} unknown")
        if high_current and "solderless_breadboard" in media:
            raise ValueError(f"{net_id} high-current path cannot use solderless breadboard media")

        endpoints = net.get("endpoints")
        if not isinstance(endpoints, list):
            raise ValueError(f"{net_id} endpoints must be an array")
        connections = {variant: set() for variant in net_variants[net_id]}
        seen = set()
        for endpoint in endpoints:
            endpoint = _mapping(endpoint, f"{net_id} endpoint")
            reference = _text(endpoint.get("reference"), f"{net_id} endpoint reference")
            pin = _text(endpoint.get("pin"), f"{net_id} endpoint pin")
            key = (reference, pin)
            component = components.get(reference)
            if component is None or pin not in component["pins"]:
                raise ValueError(f"{net_id} dangling endpoint: {reference}.{pin}")
            if key in seen:
                raise ValueError(f"{net_id} duplicate endpoint: {reference}.{pin}")
            seen.add(key)
            pin_domain = component["pins"][pin]["domain"]
            if pin_domain != domain:
                raise ValueError(
                    f"{net_id} incompatible domain at {reference}.{pin}: {pin_domain} vs {domain}"
                )
            if high_current and component.get("mount") == "solderless_breadboard":
                raise ValueError(f"{net_id} high-current endpoint uses solderless contacts: {reference}.{pin}")
            common_variants = net_variants[net_id] & component_variants[reference]
            if not common_variants:
                raise ValueError(f"{net_id} endpoint {reference}.{pin} is absent from its variants")
            for variant in common_variants:
                pin_key = (variant, reference, pin)
                if pin_key in pin_nets:
                    raise ValueError(
                        f"{variant} {reference}.{pin} appears on multiple nets: {pin_nets[pin_key]}, {net_id}"
                    )
                pin_nets[pin_key] = net_id
                connections[variant].add(key)
        for variant, connected in connections.items():
            if len(connected) < 2:
                raise ValueError(f"{variant} {net_id} needs at least two active endpoints")
        active_connections[net_id] = connections
    return active_connections


def _pin_pair(record, label):
    record = _mapping(record, label)
    return (
        _text(record.get("reference"), f"{label} reference"),
        _text(record.get("pin"), f"{label} pin"),
    )


def _member_variants(record, variants, label):
    if "variants" not in record:
        return variants
    members = _names(record["variants"], f"{label} variants")
    _coverage(variants, members, f"{label} unknown variants")
    return members


def _path_records(interface, variants, label):
    rows = interface.get("paths", [])
    if not isinstance(rows, list):
        raise ValueError(f"{label} paths must be an array")
    occupied = defaultdict(set)
    result = []
    for row in rows:
        row = _mapping(row, f"{label} path")
        name = _text(row.get("id"), f"{label} path id")
        members = _member_variants(row, variants, f"{label} {name}")
        if occupied[name] & members:
            raise ValueError(f"{label} duplicate path in an active variant: {name}")
        occupied[name].update(members)
        pins = row.get("pins")
        if not isinstance(pins, list) or len(pins) < 2:
            raise ValueError(f"{label} {name} path needs at least two pins")
        endpoints = [_pin_pair(pin, f"{label} {name} path pin") for pin in pins]
        if len(set(endpoints)) != len(endpoints):
            raise ValueError(f"{label} {name} path repeats a pin")
        result.append((name, endpoints, members))
    return result


def _transfer_records(interface, variants, label, references):
    rows = interface.get("transfers", [])
    if not isinstance(rows, list):
        raise ValueError(f"{label} transfers must be an array")
    result = []
    for row in rows:
        row = _mapping(row, f"{label} transfer")
        reference = _text(row.get("reference"), f"{label} transfer reference")
        if reference not in references:
            raise ValueError(f"{label} transfer reference is outside the interface: {reference}")
        pins = _names(row.get("pins"), f"{label} {reference} transfer pins")
        if len(pins) != 2:
            raise ValueError(f"{label} {reference} transfer needs exactly two distinct pins")
        _provenance(row, f"{label} {reference} transfer")
        members = _member_variants(row, variants, f"{label} {reference} transfer")
        result.append((frozenset((reference, pin) for pin in pins), members))
    return result


def _native_path_nets(label, pin_nets, references, components, net_rows, spec):
    candidates = {
        reference for reference in references
        if components[reference].get("kind") == "cable"
        and isinstance(components[reference].get("native_link"), dict)
        and all(components[reference]["native_link"].get(key) == value for key, value in spec.items())
    }
    native_nets = {
        net for (reference, _), net in pin_nets.items()
        if reference in candidates and "native_cable" in net_rows[net]["media"]
    }
    if not native_nets:
        raise ValueError(f"{label} needs a connected native cable and native_cable media matching {spec}")
    return native_nets


def _check_path_connections(label, pin_nets, active_paths, transfers, references, components, net_rows, spec):
    required = spec.get("paths", {})
    native_nets = (
        _native_path_nets(label, pin_nets, references, components, net_rows, spec["native"])
        if spec.get("native") else set()
    )
    _coverage(set(active_paths), set(required), f"{label} missing required electrical paths")
    nets_by_path = {}
    for name, pins in active_paths.items():
        for pin in pins:
            if pin not in pin_nets or pin[0] not in references:
                raise ValueError(f"{label} {name} disconnected or unlisted path pin: {pin[0]}.{pin[1]}")
        nets_by_path[name] = {pin_nets[pin] for pin in pins}
        if name in required:
            for (reference, pin), endpoint in zip((pins[0], pins[-1]), required[name]):
                component = components[reference]
                if (endpoint["assembly"] not in _pin_assemblies(component, pin)
                        or endpoint["port"] not in component["pins"][pin].get("ports", [])):
                    raise ValueError(
                        f"{label} {name} requires {endpoint['assembly']}.{endpoint['port']} "
                        f"at endpoint {reference}.{pin}"
                    )
        traversed = set()
        transferred_assemblies = set()
        for left, right in zip(pins, pins[1:]):
            if pin_nets[left] == pin_nets[right]:
                traversed.add(pin_nets[left])
            elif frozenset((left, right)) in transfers:
                transferred_assemblies.add(components[left[0]]["assembly"])
            else:
                raise ValueError(f"{label} {name} disconnected between pins {left} and {right}")
        required_transfer = spec.get("transfer_assemblies", {}).get(name)
        if required_transfer and required_transfer not in transferred_assemblies:
            raise ValueError(f"{label} {name} requires a {required_transfer} transfer between nets")
        if name in required and native_nets and not traversed & native_nets:
            raise ValueError(f"{label} {name} does not traverse the required native cable media")


    for group in spec.get("separate", []):
        path_on_net = {}
        for name in group:
            for net in sorted(nets_by_path[name]):
                other = path_on_net.setdefault(net, name)
                if other != name:
                    raise ValueError(f"{label} separate conductors {other} and {name} share net {net}")


def _connected_from(graph, first):
    seen = {first}
    pending = [first]
    while pending:
        linked = graph[pending.pop()] - seen
        seen.update(linked)
        pending.extend(linked)
    return seen


def _pin_assemblies(component, pin):
    return {component["assembly"], *component["pins"][pin].get("functional_assemblies", {})}


def _check_assembly_connections(label, pin_nets, transfers, references, components, required):
    if len(required) < 2:
        return
    graph = defaultdict(set)
    for (reference, pin), net in pin_nets.items():
        if reference not in references:
            continue
        for function in required & _pin_assemblies(components[reference], pin):
            assembly = ("assembly", function)
            node = ("net", net)
            graph[assembly].add(node)
            graph[node].add(assembly)
    for left, right in transfers:
        a, b = ("net", pin_nets[left]), ("net", pin_nets[right])
        graph[a].add(b)
        graph[b].add(a)
    first = ("assembly", min(required))
    connected = _connected_from(graph, first)
    covered = {identifier for kind, identifier in connected if kind == "assembly" and graph[kind, identifier]}
    _coverage(covered, required, f"{label} disconnected required assemblies")


def _validate_interfaces(interfaces, connections, components, interface_variants,
                         component_variants, mechanical_ids, required_kinds, requirements, net_rows):
    linked_by_variant = {}
    for interface, row in interfaces.items():
        references = _names(row.get("components"), f"{interface} interface components")
        kind = row.get("kind", "electrical")
        if kind not in ("electrical", "mechanical"):
            raise ValueError(f"{interface} interface kind must be electrical or mechanical")
        mechanical = kind == "mechanical"
        if interface in mechanical_ids and not mechanical:
            raise ValueError(f"{interface} is required to be a mechanical interface")
        nets = _names(row.get("nets"), f"{interface} interface nets", allow_empty=mechanical)
        if mechanical:
            if nets:
                raise ValueError(f"{interface} mechanical interface cannot declare electrical nets")
            _text(row.get("mechanical_detail"), f"{interface} mechanical_detail")
        _coverage(set(components), references, f"{interface} unknown interface components")
        _coverage(set(connections), nets, f"{interface} unknown interface nets")
        variants = interface_variants[interface]
        schema = requirements.get(interface, {"assemblies": set()})
        paths = _path_records(row, variants, interface)
        transfers = _transfer_records(row, variants, interface, references)
        if mechanical and (paths or transfers):
            raise ValueError(f"{interface} mechanical interface cannot declare electrical paths or transfers")
        for variant in sorted(variants):
            active_references = {
                reference for reference in references if variant in component_variants[reference]
            }
            if not active_references:
                raise ValueError(f"{variant} {interface} lacks populated components")
            if not mechanical:
                active_nets = {
                    net: connections[net][variant] for net in nets if variant in connections[net]
                }
                for net, pins in active_nets.items():
                    if not {reference for reference, _ in pins} & active_references:
                        raise ValueError(f"{variant} {interface} has no listed components on net {net}")
                pin_nets = {pin: net for net, pins in active_nets.items() for pin in pins}
                _coverage(
                    {reference for reference, _ in pin_nets}, active_references,
                    f"{variant} {interface} components lack linked endpoints",
                )
                active_transfers = [pins for pins, members in transfers if variant in members]
                label = f"{variant} {interface}"
                for pins in active_transfers:
                    if any(pin not in pin_nets for pin in pins):
                        raise ValueError(f"{label} transfer needs two active interface pins: {pins}")
                active_paths = {name: pins for name, pins, members in paths if variant in members}
                _check_path_connections(
                    label, pin_nets, active_paths, active_transfers, active_references,
                    components, net_rows, schema,
                )
                _check_assembly_connections(
                    label, pin_nets, active_transfers, active_references, components, schema["assemblies"]
                )
            kinds = Counter(components[reference]["kind"] for reference in active_references)
            for name, minimum in required_kinds.get(interface, {}).items():
                if kinds[name] < minimum:
                    raise ValueError(
                        f"{variant} {interface} {name}: expected at least {minimum} references, found {kinds[name]}"
                    )
            linked = {components[ref]["assembly"] for ref in active_references}
            if not mechanical:
                for ref, pin in pin_nets:
                    if ref in active_references:
                        linked.update(_pin_assemblies(components[ref], pin))
            linked_by_variant[variant, interface] = linked
        for net in nets:
            if not interface_variants[interface].intersection(connections[net]):
                raise ValueError(f"{interface} net {net} is absent from its variants")
        for reference in references:
            if not interface_variants[interface].intersection(component_variants[reference]):
                raise ValueError(f"{interface} component {reference} is absent from its variants")
    return linked_by_variant


def _validate_required_support(requirements, components, nets, variants):
    pin_nets={(p["reference"],p["pin"]):net for net,row in nets.items() for p in row["endpoints"]}
    for source in requirements.get("required_circuit_support",[]):
        for ref,required in source["parts"].items():
            actual=components.get(ref)
            if not actual or set(actual["variants"])!=set(variants):
                raise ValueError(f"Required circuit support {ref} missing from installed population")
            for field,value in required.items():
                if field!="pins" and actual.get(field)!=value:
                    raise ValueError(f"Required circuit support {ref} {field} must equal {value}")
            for pin,net in required["pins"].items():
                if pin not in actual["pins"] or actual["pins"][pin]["net"]!=net or pin_nets.get((ref,pin))!=net:
                    raise ValueError(f"Required circuit support {ref}.{pin} requires {net}")


def validate_model(model: dict, requirements: dict) -> dict:
    """Validate graph connectivity, independent requirements and installed accounting."""
    if model.get("schema_version") != 1 or requirements.get("schema_version") != 1:
        raise ValueError("interconnect model and requirements schema_version must be 1")
    _text(model.get("evidence_boundary"), "model evidence_boundary")
    variants = _mapping(model.get("variants"), "model variants")
    for variant, fields in variants.items():
        _text(variant, "model variant")
        _mapping(fields, f"{variant} variant metadata")
    required_variants = _names(requirements.get("variants"), "required variants")
    _coverage(set(variants), required_variants, "missing required variants")

    assemblies = _index(model.get("assemblies"), "id", "assembly")
    required_assemblies = _index(requirements.get("assemblies"), "id", "required assembly")
    _coverage(set(assemblies), set(required_assemblies), "missing required assemblies")
    required_interfaces = {
        assembly: _names(row.get("interfaces"), f"{assembly} required interfaces")
        for assembly, row in required_assemblies.items()
    }
    required_interface_ids = set().union(*required_interfaces.values())
    if not required_interface_ids:
        raise ValueError("requirements need independent assembly and interface IDs")
    link_requirements = {interface: {"assemblies": set()} for interface in required_interface_ids}
    for assembly, interface_ids in required_interfaces.items():
        for interface in interface_ids:
            link_requirements[interface]["assemblies"].add(assembly)
    for field, key in (
        ("electrical_paths", "paths"), ("native_links", "native"),
        ("required_path_transfers", "transfer_assemblies"),
    ):
        configured = _mapping(requirements.get(field, {}), field)
        _coverage(required_interface_ids, set(configured), f"unknown {field} interface IDs")
        for interface, fields in configured.items():
            spec = _mapping(fields, f"{interface} {field}")
            if key == "paths":
                for name, ends in spec.items():
                    _text(name, f"{interface} path name")
                    if not isinstance(ends, list) or len(ends) != 2:
                        raise ValueError(f"{interface} {name} requires two endpoint roles")
                    for end in ends:
                        _mapping(end, f"{interface} {name} endpoint")
                        _text(end.get("port"), f"{interface} {name} endpoint port")
                        if end.get("assembly") not in link_requirements[interface]["assemblies"]:
                            raise ValueError(f"{interface} {name} endpoint needs a required assembly")
            if key == "transfer_assemblies":
                for name, assembly in spec.items():
                    if name not in link_requirements[interface].get("paths", {}):
                        raise ValueError(f"{interface} transfer names an unknown required path: {name}")
                    if assembly not in link_requirements[interface]["assemblies"]:
                        raise ValueError(f"{interface} {name} transfer needs a required assembly")
            link_requirements[interface][key] = spec
    separation = _mapping(requirements.get("separate_conductors", {}), "separate_conductors")
    _coverage(required_interface_ids, set(separation), "unknown separate_conductors interface IDs")
    for interface, groups in separation.items():
        if not isinstance(groups, list) or not groups:
            raise ValueError(f"{interface} separate_conductors must name at least one group")
        required_paths = set(link_requirements[interface].get("paths", {}))
        for group in groups:
            paths = _names(group, f"{interface} separate conductors")
            if len(paths) < 2:
                raise ValueError(f"{interface} separation group needs at least two conductor paths")
            _coverage(required_paths, paths, f"{interface} separate conductors names unknown path")
        link_requirements[interface]["separate"] = groups
    mechanical_ids = _names(
        requirements.get("mechanical_interfaces", []), "required mechanical interfaces", allow_empty=True
    )
    required_kinds = _mapping(requirements.get("required_component_kinds", {}), "required component kinds")
    off_solderless = _names(
        requirements.get("off_solderless_interfaces", []),
        "interfaces requiring paths outside solderless breadboards",
        allow_empty=True,
    )
    _coverage(
        required_interface_ids, mechanical_ids | set(required_kinds) | off_solderless,
        "unknown required interface IDs",
    )
    if mechanical_ids & off_solderless:
        raise ValueError("off_solderless_interfaces can only name electrical requirements")
    for interface, kinds in required_kinds.items():
        for kind, minimum in _mapping(kinds, f"{interface} required component kinds").items():
            _text(kind, f"{interface} required component kind")
            _positive_integer(minimum, f"{interface} {kind} minimum references")
    interfaces = _index(model.get("interfaces"), "id", "interface")
    _coverage(set(interfaces), required_interface_ids, "missing required interfaces")

    design_limits = _mapping(model.get("design_limits"), "design_limits")
    domains = _mapping(design_limits.get("domains"), "design_limits domains")
    for domain, fields in domains.items():
        _text(domain, "voltage domain")
        fields = _mapping(fields, f"{domain} voltage domain")
        if type(fields.get("high_current")) is not bool or type(fields.get("reserved", False)) is not bool:
            raise ValueError(f"{domain} domain needs boolean high_current and optional boolean reserved")
    sources = _index(model.get("sources"), "id", "source")
    if not sources:
        raise ValueError("model sources must include provenance")
    for source, record in sources.items():
        _provenance(record, f"source {source}")

    components = _index(model.get("components"), "reference", "component")
    nets = _index(model.get("nets"), "id", "net")
    component_variants = _record_variants(components, variants, "component")
    net_variants = _record_variants(nets, variants, "net")
    interface_variants = _record_variants(interfaces, variants, "interface")

    _validate_required_support(requirements,components,nets,variants)
    _validate_components(components, assemblies, domains)
    connections = _validate_nets(nets, domains, components, net_variants, component_variants)
    disguised = {
        key for key in required_interface_ids if interfaces[key].get("kind") == "mechanical"
    } - mechanical_ids
    if disguised:
        raise ValueError(f"{', '.join(sorted(disguised))} required electrical interface is marked mechanical")
    interface_assemblies = _validate_interfaces(
        interfaces, connections, components, interface_variants, component_variants,
        mechanical_ids, required_kinds, link_requirements, nets,
    )
    for interface in sorted(off_solderless):
        for net_id in interfaces[interface]["nets"]:
            net = nets[net_id]
            if "solderless_breadboard" in net["media"] or any(
                components[endpoint["reference"]].get("mount") == "solderless_breadboard"
                for endpoint in net["endpoints"]
            ):
                raise ValueError(f"{interface} required off-solderless path uses solderless contacts: {net_id}")
    exact_counts = _mapping(requirements.get("exact_component_counts", {}), "exact component counts")
    summary = {}
    for variant in variants:
        active = variant_components(model, variant)
        installed = list(_accounted_components(active))
        active_assemblies = {component["assembly"] for component in active}
        active_interfaces = {key for key in interfaces if variant in interface_variants[key]}
        _coverage(active_assemblies, set(required_assemblies), f"{variant} missing populated required assemblies")
        _coverage(active_interfaces, required_interface_ids, f"{variant} missing required interfaces")
        for assembly, names in required_interfaces.items():
            for interface in sorted(names):
                if assembly not in interface_assemblies[variant, interface]:
                    raise ValueError(f"{variant} {interface} lacks a connected component from assembly {assembly}")
        counts = Counter()
        for component in installed:
            counts[component["kind"]] += component["quantity"]
        for kind, expected in exact_counts.items():
            _positive_integer(expected, f"{kind} required count")
            if counts[kind] != expected:
                raise ValueError(f"{variant} {kind}: expected {expected}, found {counts[kind]}")

        summary[variant] = {
            "assemblies": sorted(active_assemblies),
            "interfaces": sorted(active_interfaces),
            "component_count": len(active),
            "installed_component_count": len(installed),
            "included_component_count": len(active) - len(installed),
            "net_count": sum(variant in members for members in net_variants.values()),
        }
    return {
        "required_assembly_count": len(required_assemblies),
        "required_interface_count": len(required_interface_ids),
        "variants": summary,
    }
