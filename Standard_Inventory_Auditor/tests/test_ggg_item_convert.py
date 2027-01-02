import tempfile
import unittest
from pathlib import Path

import core
import ggg_item_convert as conv
from core import connect_database

BASE_ITEMS = {
    "Metadata/Items/Belts/Belt3": {
        "domain": "item", "item_class": "Belt", "name": "Heavy Belt",
        "release_state": "released", "tags": ["belt", "default"],
    },
}
ITEM_CLASSES = {"Belt": {"name": "Belts"}}


def _fetch_factory():
    def fetch(url: str) -> dict:
        if "item_classes" in url:
            return ITEM_CLASSES
        if "base_items" in url:
            return BASE_ITEMS
        raise AssertionError(f"unexpected URL: {url}")
    return fetch


class ResolveRarityTests(unittest.TestCase):
    def test_prefers_documented_rarity_string(self):
        self.assertEqual(conv.resolve_rarity({"rarity": "Rare", "frameType": 0}), "Rare")

    def test_falls_back_to_frame_type_for_currency(self):
        self.assertEqual(conv.resolve_rarity({"frameType": 5}), "Currency")

    def test_falls_back_to_frame_type_for_gem(self):
        self.assertEqual(conv.resolve_rarity({"frameType": 4}), "Gem")

    def test_falls_back_to_frame_type_for_divination_card(self):
        self.assertEqual(conv.resolve_rarity({"frameType": 6}), "Divination Card")

    def test_unmapped_frame_type_is_none_not_guessed(self):
        self.assertIsNone(conv.resolve_rarity({"frameType": 11}))  # Necropolis

    def test_no_rarity_and_no_frame_type_is_none(self):
        self.assertIsNone(conv.resolve_rarity({}))


class ModTextsTests(unittest.TestCase):
    def test_handles_plain_string_list(self):
        self.assertEqual(conv._mod_texts(["Cannot be Damaged"]), ["Cannot be Damaged"])

    def test_handles_itemmod_object_list(self):
        self.assertEqual(
            conv._mod_texts([{"description": "+23 to maximum Life", "flags": {}}]),
            ["+23 to maximum Life"],
        )

    def test_non_list_returns_empty(self):
        self.assertEqual(conv._mod_texts(None), [])
        self.assertEqual(conv._mod_texts("not a list"), [])


class ExtractQualityPercentTests(unittest.TestCase):
    def test_finds_plain_quality_property(self):
        item = {"properties": [{"name": "Quality", "values": [["+20%", 1]], "displayMode": 0}]}
        self.assertEqual(conv.extract_quality_percent(item), 20)

    def test_finds_split_quality_property(self):
        # Some rings/amulets split quality across named buckets (e.g.
        # "Quality (Attack Modifiers)") -- same shape, longer name.
        item = {"properties": [{"name": "Quality (Attack Modifiers)", "values": [["+20%", 1]]}]}
        self.assertEqual(conv.extract_quality_percent(item), 20)

    def test_negative_quality_is_kept_as_is(self):
        item = {"properties": [{"name": "Quality", "values": [["-5%", 1]]}]}
        self.assertEqual(conv.extract_quality_percent(item), -5)

    def test_no_quality_property_is_none_not_zero(self):
        item = {"properties": [{"name": "Armour", "values": [["120", 0]]}]}
        self.assertIsNone(conv.extract_quality_percent(item))

    def test_missing_properties_is_none(self):
        self.assertIsNone(conv.extract_quality_percent({}))

    def test_malformed_properties_entries_are_skipped_not_fatal(self):
        item = {"properties": [
            "not a dict", {"name": "Quality"}, {"name": "Quality", "values": []},
            {"name": "Quality", "values": [[]]}, {"name": "Quality", "values": [["+18%", 1]]},
        ]}
        self.assertEqual(conv.extract_quality_percent(item), 18)


class SynthesizeItemTextTests(unittest.TestCase):
    def test_unique_gets_two_line_title_and_base(self):
        text = conv.synthesize_item_text(
            {"name": "Widowhail", "baseType": "Reinforced Leather Belt", "ilvl": 84},
            item_class_name="Belts", rarity="Unique",
        )
        lines = text.splitlines()
        self.assertIn("Rarity: Unique", lines)
        self.assertIn("Widowhail", lines)
        self.assertIn("Reinforced Leather Belt", lines)
        self.assertIn("Item Level: 84", lines)

    def test_magic_gets_single_line_full_type_line(self):
        text = conv.synthesize_item_text(
            {"name": "", "typeLine": "Heavy Belt of the Fox", "baseType": "Heavy Belt"},
            item_class_name="Belts", rarity="Magic",
        )
        self.assertIn("Heavy Belt of the Fox", text.splitlines())

    def test_unidentified_flag_is_included(self):
        text = conv.synthesize_item_text(
            {"name": "", "typeLine": "Iron Ring", "identified": False},
            item_class_name="Rings", rarity="Normal",
        )
        self.assertIn("Unidentified", text.splitlines())

    def test_identified_true_has_no_unidentified_line(self):
        text = conv.synthesize_item_text(
            {"name": "", "typeLine": "Iron Ring", "identified": True},
            item_class_name="Rings", rarity="Normal",
        )
        self.assertNotIn("Unidentified", text.splitlines())

    def test_explicit_mods_are_included(self):
        text = conv.synthesize_item_text(
            {"name": "Agony's Edge", "baseType": "Siege Axe",
             "explicitMods": [{"description": "Adds 10 to 20 Physical Damage"}]},
            item_class_name="Two Hand Axes", rarity="Rare",
        )
        self.assertIn("Adds 10 to 20 Physical Damage", text.splitlines())

    def test_corrupted_flag_is_included(self):
        text = conv.synthesize_item_text(
            {"name": "", "typeLine": "Chaos Orb", "corrupted": True},
            item_class_name="Stackable Currency", rarity="Currency",
        )
        self.assertIn("Corrupted", text.splitlines())

    def test_quality_property_is_synthesized_as_a_text_line(self):
        text = conv.synthesize_item_text(
            {
                "name": "", "typeLine": "Samite Gloves", "baseType": "Samite Gloves",
                "properties": [{"name": "Quality", "values": [["+20%", 1]]}],
            },
            item_class_name="Gloves", rarity="Rare",
        )
        self.assertIn("Quality: +20% (augmented)", text.splitlines())
        # And it must parse back out correctly through the shared parser,
        # the same one real clipboard-text imports go through.
        self.assertEqual(core.parse_item_text(text)["quality"], 20)

    def test_no_quality_property_means_no_quality_line(self):
        text = conv.synthesize_item_text(
            {"name": "", "typeLine": "Samite Gloves", "baseType": "Samite Gloves"},
            item_class_name="Gloves", rarity="Rare",
        )
        self.assertFalse(any(line.lower().startswith("quality") for line in text.splitlines()))


class ConvertItemTests(unittest.TestCase):
    def test_full_round_trip_through_parse_item_text(self):
        """The whole point: synthesized text must parse the same way a real paste would."""
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "auditor.sqlite3")
            item = {
                "id": "a" * 64,
                "name": "", "typeLine": "Heavy Belt", "baseType": "Heavy Belt",
                "rarity": "Normal", "ilvl": 45, "identified": True,
            }
            result = conv.convert_item(conn, item, fetch_fn=_fetch_factory())
            self.assertEqual(result["ggg_item_id"], "a" * 64)
            self.assertTrue(result["identified"])
            self.assertIsNone(result["corrupted"])

            parsed = core.parse_item_text(result["item_text"])
            self.assertEqual(parsed["rarity"], "Normal")
            self.assertEqual(parsed["item_name"], "Heavy Belt")
            self.assertEqual(parsed["item_class"], "Belts")
            self.assertEqual(parsed["item_level"], 45)
            conn.close()

    def test_stack_size_and_corrupted_are_carried_through(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "auditor.sqlite3")
            item = {"id": "b" * 64, "typeLine": "Chaos Orb", "baseType": "",
                    "frameType": 5, "stackSize": 12, "corrupted": False}
            result = conv.convert_item(conn, item, fetch_fn=_fetch_factory())
            self.assertEqual(result["stack_size"], 12)
            self.assertFalse(result["corrupted"])
            conn.close()


if __name__ == "__main__":
    unittest.main()
