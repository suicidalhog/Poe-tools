import tempfile
import unittest
from pathlib import Path

from core import connect_database
import craft_lookup as cl

# Fixture shapes below mirror fields actually observed in RePoE's real
# base_items.min.json / mods.min.json (checked live while building this
# module), trimmed to what the matching logic needs.

BASE_ITEMS = {
    "Metadata/Items/Belts/Belt3": {
        "domain": "item", "item_class": "Belt", "name": "Leather Belt",
        "release_state": "released", "tags": ["belt", "default"],
    },
    "Metadata/Items/Belts/BeltRoyale1": {
        # A real RePoE quirk: a second entry shares the display name
        # "Leather Belt" but is an unplayable league-only variant.
        "domain": "item", "item_class": "Belt", "name": "Leather Belt",
        "release_state": "released", "tags": ["not_for_sale", "belt", "default"],
    },
    "Metadata/Items/_NoName": {
        # RePoE also carries internal placeholder rows with an empty name.
        "domain": "item", "item_class": "Belt", "name": "", "release_state": "released",
        "tags": ["belt", "default"],
    },
    "Metadata/Items/Talismans/TalismanA": {
        # Simulates RePoE's genuinely ambiguous case: several *distinct*,
        # both-released, non-not_for_sale bases sharing one display name.
        "domain": "item", "item_class": "Amulet", "name": "Fox Talisman",
        "release_state": "released", "tags": ["talisman", "amulet", "default"],
    },
    "Metadata/Items/Talismans/TalismanB": {
        "domain": "item", "item_class": "Amulet", "name": "Fox Talisman",
        "release_state": "released", "tags": ["talisman", "amulet", "default", "talisman_tier_2"],
    },
}

MODS = {
    # A real example verified against RePoE: a str-armour-only suffix
    # that still lists "belt" in spawn_weights, at weight 0 -- must NOT
    # be treated as eligible on a belt.
    "AdditionalPhysicalDamageReduction1": {
        "domain": "item", "generation_type": "suffix", "name": "of the Watchman",
        "required_level": 45, "is_essence_only": False, "groups": ["PhysDamageReduction"],
        "spawn_weights": [
            {"tag": "belt", "weight": 0}, {"tag": "str_armour", "weight": 1000},
            {"tag": "default", "weight": 0},
        ],
        "stats": [{"id": "base_additional_physical_damage_reduction_%", "min": 4, "max": 4}],
    },
    "BeltFlaskLifeRecoveryRate1": {
        "domain": "item", "generation_type": "prefix", "name": "Restoring",
        "required_level": 5, "is_essence_only": False, "groups": ["FlaskLifeRecoveryRate"],
        "spawn_weights": [{"tag": "belt", "weight": 1000}, {"tag": "default", "weight": 0}],
        "stats": [{"id": "flask_life_recovery_rate_+%", "min": 5, "max": 10}],
    },
    "IncreasedLife1": {
        "domain": "item", "generation_type": "suffix", "name": "of the Whale",
        "required_level": 10, "is_essence_only": False, "groups": ["IncreasedLife"],
        "spawn_weights": [{"tag": "default", "weight": 500}],
        "stats": [{"id": "additional_maximum_life", "min": 10, "max": 20}],
    },
    "MonsterModNotForItems": {
        # Should be excluded: wrong domain entirely.
        "domain": "monster", "generation_type": "suffix", "name": "Enrage",
        "required_level": 1, "is_essence_only": False, "groups": [],
        "spawn_weights": [{"tag": "default", "weight": 1000}], "stats": [],
    },
    "UniqueOnlyMod": {
        # Should be excluded: not a prefix/suffix generation type.
        "domain": "item", "generation_type": "unique", "name": "",
        "required_level": 1, "is_essence_only": False, "groups": [],
        "spawn_weights": [{"tag": "default", "weight": 1000}], "stats": [],
    },
    "EssenceOnlyLife": {
        # Should be excluded: essence-only, not open-crafting.
        "domain": "item", "generation_type": "suffix", "name": "of the Essence",
        "required_level": 1, "is_essence_only": True, "groups": ["IncreasedLife"],
        "spawn_weights": [{"tag": "default", "weight": 1000}],
        "stats": [{"id": "additional_maximum_life", "min": 100, "max": 120}],
    },
}


ITEM_CLASSES = {
    "Belt": {"name": "Belts"},
    "Amulet": {"name": "Amulets"},
}


def _fetch_factory(calls: list):
    def fetch(url: str) -> dict:
        calls.append(url)
        if "item_classes" in url:
            return ITEM_CLASSES
        if "base_items" in url:
            return BASE_ITEMS
        if "mods" in url:
            return MODS
        raise AssertionError(f"unexpected URL: {url}")
    return fetch


class FindBaseEntriesTests(unittest.TestCase):
    def test_resolves_duplicate_via_not_for_sale_and_release_state(self):
        found = cl.find_base_entries(BASE_ITEMS, "Leather Belt")
        self.assertFalse(found["ambiguous"])
        self.assertEqual(len(found["candidates"]), 1)
        self.assertNotIn("not_for_sale", found["candidates"][0]["tags"])

    def test_empty_name_placeholder_rows_are_never_matched(self):
        found = cl.find_base_entries(BASE_ITEMS, "")
        self.assertEqual(found["candidates"], [])

    def test_genuinely_ambiguous_names_are_flagged_not_guessed(self):
        found = cl.find_base_entries(BASE_ITEMS, "Fox Talisman")
        self.assertTrue(found["ambiguous"])
        self.assertEqual(len(found["candidates"]), 2)

    def test_no_match(self):
        found = cl.find_base_entries(BASE_ITEMS, "Completely Made Up Base")
        self.assertEqual(found["candidates"], [])
        self.assertFalse(found["ambiguous"])

    def test_case_insensitive(self):
        found = cl.find_base_entries(BASE_ITEMS, "leather belt")
        self.assertEqual(len(found["candidates"]), 1)


class ResolveItemClassNameTests(unittest.TestCase):
    """base_type name -> the exact "Item Class:" string, for sources (the
    official GGG API) that give a base type but no item-class text."""

    def test_resolves_known_base_to_its_display_item_class(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "auditor.sqlite3")
            calls: list[str] = []
            result = cl.resolve_item_class_name(conn, "Leather Belt", fetch_fn=_fetch_factory(calls))
            self.assertEqual(result, "Belts")
            conn.close()

    def test_unknown_base_returns_none_not_a_guess(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "auditor.sqlite3")
            result = cl.resolve_item_class_name(conn, "Not A Real Base", fetch_fn=_fetch_factory([]))
            self.assertIsNone(result)
            conn.close()

    def test_base_with_unmapped_item_class_key_returns_none(self):
        base_items = {
            "X": {"domain": "item", "item_class": "NoSuchKey", "name": "Mystery Base",
                  "release_state": "released", "tags": ["default"]},
        }

        def fetch(url: str) -> dict:
            if "item_classes" in url:
                return ITEM_CLASSES
            if "base_items" in url:
                return base_items
            raise AssertionError(f"unexpected URL: {url}")

        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "auditor.sqlite3")
            result = cl.resolve_item_class_name(conn, "Mystery Base", fetch_fn=fetch)
            self.assertIsNone(result)
            conn.close()


class EligibleModsTests(unittest.TestCase):
    def test_zero_weight_tag_match_is_not_eligible(self):
        # "belt" appears in AdditionalPhysicalDamageReduction1's
        # spawn_weights but at weight 0 -- must be excluded for a belt.
        results = cl.eligible_mods(MODS, {"belt", "default"})
        ids = {m["mod_id"] for m in results}
        self.assertNotIn("AdditionalPhysicalDamageReduction1", ids)

    def test_positive_weight_tag_match_is_eligible(self):
        results = cl.eligible_mods(MODS, {"belt", "default"})
        ids = {m["mod_id"] for m in results}
        self.assertIn("BeltFlaskLifeRecoveryRate1", ids)
        self.assertIn("IncreasedLife1", ids)  # via the "default" tag

    def test_wrong_domain_excluded(self):
        results = cl.eligible_mods(MODS, {"belt", "default"})
        ids = {m["mod_id"] for m in results}
        self.assertNotIn("MonsterModNotForItems", ids)

    def test_non_affix_generation_type_excluded(self):
        results = cl.eligible_mods(MODS, {"belt", "default"})
        ids = {m["mod_id"] for m in results}
        self.assertNotIn("UniqueOnlyMod", ids)

    def test_essence_only_excluded(self):
        results = cl.eligible_mods(MODS, {"belt", "default"})
        ids = {m["mod_id"] for m in results}
        self.assertNotIn("EssenceOnlyLife", ids)

    def test_result_shape_has_raw_stat_ids_not_translated_text(self):
        results = cl.eligible_mods(MODS, {"belt", "default"})
        by_id = {m["mod_id"]: m for m in results}
        stat = by_id["BeltFlaskLifeRecoveryRate1"]["stats"][0]
        self.assertEqual(stat["stat_id"], "flask_life_recovery_rate_+%")
        self.assertEqual((stat["min"], stat["max"]), (5, 10))

    def test_item_level_none_does_not_filter(self):
        # BeltFlaskLifeRecoveryRate1 (required_level 5) and IncreasedLife1
        # (required_level 10) are both eligible on a belt; with no item
        # level known, neither should be excluded.
        results = cl.eligible_mods(MODS, {"belt", "default"})
        ids = {m["mod_id"] for m in results}
        self.assertIn("BeltFlaskLifeRecoveryRate1", ids)
        self.assertIn("IncreasedLife1", ids)

    def test_item_level_excludes_mods_whose_required_level_is_higher(self):
        # An item level of 7 is enough for BeltFlaskLifeRecoveryRate1
        # (required_level 5) but not for IncreasedLife1 (required_level 10).
        results = cl.eligible_mods(MODS, {"belt", "default"}, item_level=7)
        ids = {m["mod_id"] for m in results}
        self.assertIn("BeltFlaskLifeRecoveryRate1", ids)
        self.assertNotIn("IncreasedLife1", ids)

    def test_item_level_exactly_at_required_level_is_eligible(self):
        # The gate is "item level >= required_level", not a strict "<".
        results = cl.eligible_mods(MODS, {"belt", "default"}, item_level=10)
        ids = {m["mod_id"] for m in results}
        self.assertIn("IncreasedLife1", ids)


class SuggestCraftsTests(unittest.TestCase):
    def test_no_base_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = cl.suggest_crafts(conn, base_name=None)
            self.assertEqual(result["status"], "sem_base")
            conn.close()

    def test_base_not_found(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            calls: list[str] = []
            result = cl.suggest_crafts(conn, base_name="Not A Real Base", fetch_fn=_fetch_factory(calls))
            self.assertEqual(result["status"], "base_nao_encontrada")
            conn.close()

    def test_ok_result_splits_prefixes_and_suffixes(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            calls: list[str] = []
            result = cl.suggest_crafts(conn, base_name="Leather Belt", fetch_fn=_fetch_factory(calls))
            self.assertEqual(result["status"], "ok")
            self.assertFalse(result["ambiguous"])
            prefix_ids = {m["mod_id"] for m in result["prefixes"]}
            suffix_ids = {m["mod_id"] for m in result["suffixes"]}
            self.assertIn("BeltFlaskLifeRecoveryRate1", prefix_ids)
            self.assertIn("IncreasedLife1", suffix_ids)
            self.assertNotIn("AdditionalPhysicalDamageReduction1", suffix_ids)
            self.assertIsNone(result["item_level"])
            self.assertFalse(result["item_level_filter_applied"])
            conn.close()

    def test_item_level_narrows_results_when_given(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            calls: list[str] = []
            result = cl.suggest_crafts(
                conn, base_name="Leather Belt", item_level=7, fetch_fn=_fetch_factory(calls),
            )
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["item_level"], 7)
            self.assertTrue(result["item_level_filter_applied"])
            prefix_ids = {m["mod_id"] for m in result["prefixes"]}
            suffix_ids = {m["mod_id"] for m in result["suffixes"]}
            self.assertIn("BeltFlaskLifeRecoveryRate1", prefix_ids)  # required_level 5
            self.assertNotIn("IncreasedLife1", suffix_ids)  # required_level 10, too high
            conn.close()

    def test_ambiguous_base_unions_tags_and_flags_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            calls: list[str] = []
            result = cl.suggest_crafts(conn, base_name="Fox Talisman", fetch_fn=_fetch_factory(calls))
            self.assertEqual(result["status"], "ok")
            self.assertTrue(result["ambiguous"])
            self.assertEqual(result["candidate_count"], 2)
            conn.close()

    def test_second_lookup_hits_cache_not_a_second_fetch(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            calls: list[str] = []
            fetch = _fetch_factory(calls)
            cl.suggest_crafts(conn, base_name="Leather Belt", fetch_fn=fetch)
            cl.suggest_crafts(conn, base_name="Fox Talisman", fetch_fn=fetch)
            # Both datasets (mods, base_items) fetched once each, reused
            # across both lookups.
            self.assertEqual(len(calls), 2)
            conn.close()

    def test_force_refresh_bypasses_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            calls: list[str] = []
            fetch = _fetch_factory(calls)
            cl.get_dataset(conn, "base_items", fetch_fn=fetch)
            cl.get_dataset(conn, "base_items", fetch_fn=fetch, force_refresh=True)
            self.assertEqual(len(calls), 2)
            conn.close()

    def test_suggest_crafts_force_refresh_bypasses_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            calls: list[str] = []
            fetch = _fetch_factory(calls)
            cl.suggest_crafts(conn, base_name="Leather Belt", fetch_fn=fetch)
            self.assertEqual(len(calls), 2)  # base_items + mods, first fetch
            cl.suggest_crafts(conn, base_name="Leather Belt", fetch_fn=fetch, force_refresh=True)
            self.assertEqual(len(calls), 4)  # both datasets re-fetched
            conn.close()


if __name__ == "__main__":
    unittest.main()
