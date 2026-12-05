"""Verify the frozen Mechanical R2 populations and apply reference-preserving replacements."""

from collections.abc import Mapping
from copy import deepcopy
import csv
import hashlib
import io
import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SELECTION_PATH = Path("configs/mechanical-r2/selection.json")
PRESERVED_FIELDS = ("reference", "quantity", "quantity_unit", "included_in", "assembly")
MASS_AND_COST_FIELDS = (
    "mass", "mass_g", "unit_mass_g", "installed_mass_g", "cost", "price", "price_usd"
)
ACCOUNTING_FIELDS = (*MASS_AND_COST_FIELDS, "price_basis")


def _unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"{key}: duplicate JSON key")
        result[key] = value
    return result


def load_selection(*, root=ROOT):
    """Read the local selection without accepting silently overwritten keys."""
    return json.loads((root / SELECTION_PATH).read_bytes(), object_pairs_hook=_unique_json_object)


def _verified_bytes(root, evidence):
    path = root / evidence["path"]
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != evidence["sha256"]:
        raise ValueError(f"{evidence['path']}: SHA-256 does not match the frozen input")
    return data


def load_baseline(selection, variant, *, root=ROOT):
    """Load one frozen population and attach the released units by reference."""
    frozen = selection["baseline"]
    population = frozen["populations"][variant]
    rows = json.loads(_verified_bytes(root, population), object_pairs_hook=_unique_json_object)
    if len(rows) != population["reference_count"]:
        raise ValueError(f"{variant}: reference count does not match the frozen input")

    register = _verified_bytes(root, frozen["quantity_units"]["placement_register"]).decode("utf-8")
    units = {
        row["reference"]: row["quantity_unit"]
        for row in csv.DictReader(io.StringIO(register))
    }
    for unit, references in population.get("additional_quantity_units", {}).items():
        for reference in references:
            if reference in units:
                raise ValueError(f"{reference}: duplicate quantity unit annotation")
            units[reference] = unit
    for row in rows:
        reference = row["reference"]
        if not units.get(reference):
            raise ValueError(f"{reference}: missing quantity unit in {variant} population")
        row["quantity_unit"] = units[reference]
    return rows


def _validate_quantity(reference, quantity):
    if (type(quantity) not in (int, float)
            or (isinstance(quantity, float) and not math.isfinite(quantity))
            or quantity < 0):
        raise ValueError(f"{reference}: quantity must be a finite nonnegative number")


def _validate_mpn(reference, mpn):
    if not isinstance(mpn, str) or not mpn.strip():
        raise ValueError(f"{reference}: mpn must be a nonempty string")


def _validate_parents(rows_by_reference):
    for reference, row in rows_by_reference.items():
        parent = row.get("included_in")
        if parent is None:
            continue
        if not isinstance(parent, str) or parent not in rows_by_reference:
            raise ValueError(f"{reference}: included parent {parent!r} is missing")
        for field in MASS_AND_COST_FIELDS:
            if row.get(field) is not None:
                raise ValueError(f"{reference}: included child must use its parent's {field} accounting")

    checked = set()
    for reference in rows_by_reference:
        chain = set()
        while reference is not None and reference not in checked:
            if reference in chain:
                raise ValueError(f"{reference}: cycle in included parent chain")
            chain.add(reference)
            reference = rows_by_reference[reference].get("included_in")
        checked.update(chain)


def _update_accounting(reference, row, edits, mpn):
    changed_mpn = mpn != row["mpn"]
    unresolved = deepcopy(row.get("unresolved_sources", {}))
    for field in ACCOUNTING_FIELDS:
        previous = row.get(field)
        if field not in edits:
            if changed_mpn and previous is not None:
                raise ValueError(f"{reference}: update or explicitly clear {field} when the mpn changes")
            continue
        value = edits[field]
        copied_source = field in ("mass", "price_basis") and isinstance(value, Mapping) and value == previous
        wrong_mass_mpn = field == "mass" and isinstance(value, Mapping) and value.get("mpn", mpn) != mpn
        if changed_mpn and (copied_source or wrong_mass_mpn):
            raise ValueError(f"{reference}: {field} still describes the previous mpn")
        if value is None and (previous is not None or field in unresolved):
            unresolved[field] = f"Replacement {mpn} requires a source for {field}."
        elif value is not None:
            unresolved.pop(field, None)
    if unresolved or "unresolved_sources" in row:
        edits["unresolved_sources"] = unresolved


def _apply_replacement(reference, row, patch):
    if not isinstance(patch, Mapping):
        raise ValueError(f"{reference}: replacement must be a mapping")
    if "quantity" in patch:
        _validate_quantity(reference, patch["quantity"])
    for field in PRESERVED_FIELDS:
        if field in patch and patch[field] != row.get(field):
            raise ValueError(f"{reference}: replacement changes {field}")

    edits = {field: value for field, value in patch.items() if field not in PRESERVED_FIELDS}
    mpn = edits.get("mpn", row["mpn"])
    _validate_mpn(reference, mpn)
    _update_accounting(reference, row, edits, mpn)
    row.update(deepcopy(edits))


def reconcile(baseline, replacements):
    """Return an independent BOM with identical reference, quantity and parent identities.

    For a changed MPN, supply each populated mass or price field for the new
    part. An explicit null clears a field and records its unresolved source.
    """
    rows = {}
    for original in baseline:
        if not isinstance(original, Mapping):
            raise ValueError("baseline row must be a mapping")
        reference = original.get("reference")
        if not isinstance(reference, str) or not reference.strip():
            raise ValueError("baseline reference must be a nonempty string")
        if reference in rows:
            raise ValueError(f"{reference}: duplicate baseline reference")
        _validate_mpn(reference, original.get("mpn"))
        _validate_quantity(reference, original.get("quantity"))
        rows[reference] = deepcopy(dict(original))

    if not isinstance(replacements, Mapping):
        raise ValueError("replacements must be a mapping keyed by reference")
    for reference, patch in replacements.items():
        if reference not in rows:
            raise ValueError(f"{reference}: unknown replacement reference")
        _apply_replacement(reference, rows[reference], patch)

    _validate_parents(rows)
    return list(rows.values())
