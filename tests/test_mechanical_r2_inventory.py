import hashlib
import json
from pathlib import Path
import unittest

from experiments.mechanical_r2_inventory import load_baseline, load_selection, reconcile


ROOT = Path(__file__).resolve().parents[1]
PACK_MPN = "GEA352S60X6GT"


def component(reference, mpn="part", quantity=1, **fields):
    return {"reference": reference, "mpn": mpn, "quantity": quantity, **fields}


class InventoryTests(unittest.TestCase):
    def test_replaces_exactly_one_pack_without_removing_other_references(self):
        baseline = [component("BT1", "old"), component("U1", "chip")]
        revised = reconcile(baseline, {"BT1": {"mpn": "larger", "quantity": 1}})
        self.assertEqual(
            revised, [component("BT1", "larger"), component("U1", "chip")]
        )

    def test_rejects_deleting_a_reference_with_null_replacement(self):
        with self.assertRaisesRegex(ValueError, "BT1.*replacement"):
            reconcile([component("BT1")], {"BT1": None})

    def test_rejects_deleting_a_part_number(self):
        with self.assertRaisesRegex(ValueError, "BT1.*mpn"):
            reconcile([component("BT1")], {"BT1": {"mpn": None}})

    def test_rejects_unknown_replacement_reference(self):
        with self.assertRaisesRegex(ValueError, "BT2.*unknown"):
            reconcile([component("BT1")], {"BT2": {"mpn": "larger"}})

    def test_rejects_duplicate_baseline_reference(self):
        with self.assertRaisesRegex(ValueError, "BT1.*duplicate"):
            reconcile([component("BT1"), component("BT1")], {})

    def test_rejects_edits_to_reference_quantity_units_and_included_parent(self):
        baseline = [
            component("BT1"),
            component("J1", quantity_unit="piece", included_in="BT1"),
        ]
        for field, value in (
            ("reference", "J2"),
            ("quantity", 2),
            ("quantity_unit", "mm"),
            ("included_in", None),
        ):
            with self.subTest(field=field):
                with self.assertRaisesRegex(ValueError, f"J1.*{field}"):
                    reconcile(baseline, {"J1": {field: value}})

    def test_rejects_missing_malformed_nonfinite_and_negative_quantities(self):
        for value in ("1", None, True, float("nan"), float("inf"), float("-inf"), -1):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "BT1.*quantity"):
                    reconcile([component("BT1", quantity=value)], {})
                with self.assertRaisesRegex(ValueError, "BT1.*quantity"):
                    reconcile([component("BT1")], {"BT1": {"quantity": value}})
        with self.assertRaisesRegex(ValueError, "BT1.*quantity"):
            reconcile([{"reference": "BT1", "mpn": "pack"}], {})

    def test_rejects_missing_included_parent(self):
        with self.assertRaisesRegex(ValueError, "J1.*BT1"):
            reconcile([component("J1", included_in="BT1")], {})

    def test_rejects_a_cycle_of_included_children(self):
        for baseline in (
            [component("J1", included_in="J1")],
            [component("J1", included_in="J2"), component("J2", included_in="J1")],
        ):
            with self.subTest(baseline=baseline):
                with self.assertRaisesRegex(ValueError, "cycle"):
                    reconcile(baseline, {})

    def test_retains_included_child_and_parent_mass_boundary(self):
        child = component("J1", included_in="BT1", mass=None, cost=None)
        baseline = [component("BT1"), child]
        revised = reconcile(baseline, {"BT1": {"mpn": "larger"}})
        self.assertEqual(revised[1], child)
        with self.assertRaisesRegex(ValueError, "J1.*included.*mass"):
            reconcile(baseline, {"J1": {"mass": {"nominal": 3}}})

    def test_copies_unmodified_fields_and_replacement_fields_deeply(self):
        baseline = [component("BT1", drawing={"dimensions": [1]})]
        replacements = {"BT1": {"new_drawing": {"dimensions": [2]}}}
        revised = reconcile(baseline, replacements)
        revised[0]["drawing"]["dimensions"].append(3)
        revised[0]["new_drawing"]["dimensions"].append(4)
        self.assertEqual(baseline[0]["drawing"]["dimensions"], [1])
        self.assertEqual(replacements["BT1"]["new_drawing"]["dimensions"], [2])

    def test_rejects_unreplaced_mass_price_and_price_provenance_on_mpn_change(self):
        baseline = [component("BT1", "old", mass={"mpn": "old", "nominal": 107},
                              price=22.39, price_basis={"source": "old-source"})]
        updated = {"mpn": "larger", "mass": {"mpn": "larger", "nominal": 171},
                   "price": 31.49, "price_basis": {"source": "new-source"}}
        for field in ("mass", "price", "price_basis"):
            with self.subTest(field=field):
                incomplete = updated.copy()
                del incomplete[field]
                with self.assertRaisesRegex(ValueError, f"BT1.*{field}"):
                    reconcile(baseline, {"BT1": incomplete})
        stale = {**updated, "mass": baseline[0]["mass"]}
        with self.assertRaisesRegex(ValueError, "BT1.*mass"):
            reconcile(baseline, {"BT1": stale})
        stale = {**updated, "price_basis": baseline[0]["price_basis"]}
        with self.assertRaisesRegex(ValueError, "BT1.*price_basis"):
            reconcile(baseline, {"BT1": stale})
        self.assertEqual(reconcile(baseline, {"BT1": updated})[0]["price"], 31.49)

    def test_reports_explicitly_cleared_mass_and_cost_when_mpn_changes(self):
        baseline = [component("BT1", "old", mass={"nominal": 107}, cost=22.39)]
        revised = reconcile(baseline, {"BT1": {"mpn": "larger", "mass": None, "cost": None}})
        self.assertIsNone(revised[0]["mass"])
        self.assertIsNone(revised[0]["cost"])
        self.assertEqual(set(revised[0]["unresolved_sources"]), {"mass", "cost"})

    def test_rejects_copying_old_sourced_mass_without_an_embedded_mpn(self):
        old_mass = {"nominal": 107, "provenance": {"source": "old-product"}}
        baseline = [component("BT1", "old", mass=old_mass)]
        with self.assertRaisesRegex(ValueError, "BT1.*mass"):
            reconcile(baseline, {"BT1": {"mpn": "larger", "mass": old_mass}})

    def test_replaces_an_unresolved_source_when_evidence_is_supplied_later(self):
        baseline = [component("BT1", "old", mass=107, price=22.39)]
        revised = reconcile(
            baseline, {"BT1": {"mpn": "larger", "mass": None, "price": None}}
        )
        completed = reconcile(revised, {"BT1": {"mass": 171}})
        self.assertEqual(completed[0]["mass"], 171)
        self.assertEqual(set(completed[0]["unresolved_sources"]), {"price"})
        completed = reconcile(completed, {"BT1": {"price": 31.49}})
        self.assertFalse(completed[0].get("unresolved_sources"))

    def test_source_populations_reconcile_to_one_pack_with_every_reference(self):
        selection = load_selection()
        for variant, expected_count in (("harness", 520), ("carrier", 509)):
            with self.subTest(variant=variant):
                baseline = load_baseline(selection, variant)
                revised = reconcile(baseline, selection["replacements"])
                self.assertEqual(len(revised), expected_count)
                self.assertEqual(
                    [(r["reference"], r["quantity"], r["quantity_unit"], r["included_in"]) for r in baseline],
                    [(r["reference"], r["quantity"], r["quantity_unit"], r["included_in"]) for r in revised],
                )
                before = {r["reference"]: r for r in baseline}
                after = {r["reference"]: r for r in revised}
                self.assertEqual(set(before), set(after))
                self.assertEqual(set(selection["replacements"]), {"BT1", "J1103"})
                for reference in set(before) - set(selection["replacements"]):
                    self.assertEqual(before[reference], after[reference])
                self.assertEqual(before["BT1"]["mpn"], "GEA222S60X76GT")
                self.assertEqual(after["BT1"]["mpn"], PACK_MPN)
                self.assertEqual(after["BT1"]["mass"]["installed_mass_g"],
                                 {"low": 151, "nominal": 171, "high": 191})
                self.assertEqual(after["BT1"]["cost"]["nominal"], 31.49)
                self.assertEqual(after["J1103"]["included_in"], "BT1")
                self.assertIsNone(after["J1103"]["factory_connector"]["manufacturer_part_number"])
                self.assertIsNone(after["J1103"]["factory_connector"]["gender"])
                self.assertFalse(after["J1103"]["factory_connector"]["mating_verified"])
                self.assertEqual(after["J1103"]["factory_connector"]["previous_release_mpn"], "XT60-F")
                self.assertNotEqual(after["J1103"]["mpn"], "XT60-F")
                self.assertIsNone(after["J1103"]["mass"])
                self.assertEqual(sum(row["mpn"] == PACK_MPN for row in revised), 1)
                self.assertFalse({"GEA222S60X76GT", "RER31100"} & {r["mpn"] for r in revised})
                self.assertEqual(after["MAT046"]["quantity_unit"], "nominal solder deposit equivalent")
                if variant == "carrier":
                    self.assertEqual(after["W1601"]["quantity_unit"], "mm of wire stock")
                    self.assertEqual(after["FIX046A"]["quantity_unit"], "piece")

    def test_refuses_wrong_baseline_digest(self):
        selection = load_selection()
        selection["baseline"]["populations"]["harness"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "baseline-harness-bom.json.*SHA-256"):
            load_baseline(selection, "harness")

    def test_selection_carries_exact_manufacturer_evidence_and_charge_boundary(self):
        selection = load_selection()
        battery = selection["battery"]
        source = ROOT / battery["options_path"]
        evidence = json.loads(source.read_bytes())
        self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), battery["options_sha256"])
        decision = (ROOT / battery["decision_path"]).read_bytes()
        self.assertEqual(hashlib.sha256(decision).hexdigest(), battery["decision_sha256"])
        baseline = selection["baseline"]
        manifest_record = baseline["manifest"]
        manifest_data = (ROOT / manifest_record["path"]).read_bytes()
        self.assertEqual(hashlib.sha256(manifest_data).hexdigest(), manifest_record["sha256"])
        self.assertEqual(json.loads(manifest_data)["baseline_commit"], baseline["source_commit"])
        register_record = selection["mechanical_source_register"]
        register_data = (ROOT / register_record["path"]).read_bytes()
        self.assertEqual(hashlib.sha256(register_data).hexdigest(), register_record["sha256"])
        selected = next(row for row in evidence["candidates"] if row["mpn"] == PACK_MPN)
        for field in (
            "mpn", "manufacturer_part_number", "manufacturer_product_url", "vendor_url",
            "manual_url", "product_guide_url", "observed_date", "manufacturer_specification",
            "vendor_observation", "calculated",
        ):
            with self.subTest(field=field):
                self.assertEqual(battery[field], selected[field])
        capture = battery["additional_evidence"]
        self.assertEqual(hashlib.sha256((ROOT / capture["path"]).read_bytes()).hexdigest(),
                         capture["sha256"])
        self.assertEqual(battery["installed_count_per_vehicle"], 1)
        self.assertFalse(selection["battery_comparison"]["installed"])
        self.assertEqual(selection["excluded_spares"][0]["source_parent"], "MECH1")
        self.assertFalse(selection["excluded_spares"][0]["installed"])
        self.assertEqual(selection["charging_boundary"]["research_pack_charge_default"], "inhibited")
        self.assertFalse(selection["charging_boundary"]["unattended_installed_solar_charging_admissible"])
        self.assertTrue(selection["charging_boundary"]["supervised_off_model_charge_only"])


if __name__ == "__main__":
    unittest.main()
