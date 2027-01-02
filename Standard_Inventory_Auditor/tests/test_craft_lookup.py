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
    # Currency entries -- not real "bases" for crafting purposes, only
    # used here so Crafting Bench cost currency names (keyed by these
    # same internal metadata paths in real RePoE data) can be resolved.
    "Metadata/Items/Currency/CurrencyRerollMagic": {"name": "Orb of Alteration"},
    "Metadata/Items/Currency/CurrencyRerollSocketNumbers": {"name": "Jeweller's Orb"},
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
        "implicit_tags": ["flask"],
        "stats": [{"id": "flask_life_recovery_rate_+%", "min": 5, "max": 10}],
    },
    "IncreasedLife1": {
        "domain": "item", "generation_type": "suffix", "name": "of the Whale",
        "required_level": 10, "is_essence_only": False, "groups": ["IncreasedLife"],
        "spawn_weights": [{"tag": "default", "weight": 500}],
        "implicit_tags": ["resource", "life"],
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

# Empty by default: suggest_crafts's translation step must degrade
# gracefully (every stat falls back to raw id+range) when no matching
# translation entry exists, exactly as if this dataset were unavailable.
STAT_TRANSLATIONS: list = []

# Shapes below mirror real RePoE essences.min.json / fossils.min.json /
# crafting_bench_options.min.json entries (fetched live while building
# this feature), trimmed to what the matching logic needs, and reusing
# mod_ids already defined in MODS above.
ESSENCES = {
    "Metadata/Items/Currency/CurrencyEssenceAnger1": {
        "name": "Muttering Essence of Anger", "item_level_restriction": 45,
        "type": {"tier": 2, "is_corruption_only": False},
        "mods": {"Belt": "BeltFlaskLifeRecoveryRate1", "Amulet": "IncreasedLife1"},
    },
    "Metadata/Items/Currency/CurrencyCorruptMonolith": {
        # A real quirk: "Remnant of Corruption" ships in this dataset
        # with no "mods" at all -- it isn't a real mod-granting essence
        # and must be skipped, not shown with a blank guarantee.
        "name": "Remnant of Corruption", "item_level_restriction": None,
        "type": {"tier": 0, "is_corruption_only": False},
        "mods": {},
    },
    "Metadata/Items/Currency/CurrencyEssenceHysteria": {
        "name": "Essence of Hysteria", "item_level_restriction": 83,
        "type": {"tier": 7, "is_corruption_only": True},
        "mods": {"Belt": "IncreasedLife1"},
    },
    "Metadata/Items/Currency/CurrencyEssenceOtherSlot": {
        # Has real mods, just none for Belt/Amulet -- must not appear
        # when looking up a Leather Belt.
        "name": "Essence of Some Other Slot", "item_level_restriction": 20,
        "type": {"tier": 1, "is_corruption_only": False},
        "mods": {"Two Hand Sword": "BeltFlaskLifeRecoveryRate1"},
    },
}

FOSSILS = {
    "Metadata/Items/Currency/CurrencyDelveCraftingAbyss": {
        "name": "Hollow Fossil",
        "allowed_tags": ["weapon", "helmet", "boots", "gloves", "body_armour"],
        "forbidden_tags": [], "forced_mods": ["IncreasedLife1"],
        "positive_mod_weights": [], "negative_mod_weights": [],
    },
    "Metadata/Items/Currency/CurrencyDelveCraftingLife": {
        "name": "Dense Fossil", "allowed_tags": [], "forbidden_tags": [],
        "forced_mods": [],
        "positive_mod_weights": [{"tag": "resource", "weight": 1000}],
        "negative_mod_weights": [{"tag": "flask", "weight": 15}],
    },
    "Metadata/Items/Currency/CurrencyDelveCraftingGhost": {
        # forced_mods names a mod_id that doesn't resolve in MODS --
        # must be skipped safely rather than raising or inventing a name.
        "name": "Fossil With Unknown Forced Mod", "allowed_tags": [], "forbidden_tags": [],
        "forced_mods": ["NoSuchModId"],
        "positive_mod_weights": [], "negative_mod_weights": [],
    },
}

BENCH_OPTIONS = [
    {
        "actions": {"add_explicit_mod": "IncreasedLife1"}, "bench_tier": 1,
        "master": "Crafting Bench", "item_classes": ["Belt", "Amulet"],
        "cost": {"Metadata/Items/Currency/CurrencyRerollMagic": 1},
    },
    {
        "actions": {"add_explicit_mod": "BeltFlaskLifeRecoveryRate1"}, "bench_tier": 2,
        "master": "Crafting Bench", "item_classes": ["Belt"],
        "cost": {"Metadata/Items/Currency/CurrencyRerollSocketNumbers": 5},
    },
    {
        # mod_id doesn't resolve in MODS -- must be skipped.
        "actions": {"add_explicit_mod": "UnknownModIdNotInMods"}, "bench_tier": 1,
        "master": "Crafting Bench", "item_classes": ["Belt"], "cost": {},
    },
    {
        # Real mod, but wrong item class for a belt lookup -- must be skipped.
        "actions": {"add_explicit_mod": "IncreasedLife1"}, "bench_tier": 0,
        "master": "Crafting Bench", "item_classes": ["Two Hand Sword"],
        "cost": {"Metadata/Items/Currency/CurrencyRerollMagic": 1},
    },
    {
        # Not an add_explicit_mod action at all -- out of scope, must be skipped.
        "actions": {"change_socket_count": 2}, "bench_tier": 0,
        "master": "Crafting Bench", "item_classes": ["Belt"], "cost": {},
    },
]

# Real RePoE stat_translations.min.json entries (fetched live while
# building this feature, not invented) -- used by the dedicated
# translation tests below.
REAL_FIRE_DAMAGE_TRANSLATION = {
    "ids": ["local_minimum_added_fire_damage", "local_maximum_added_fire_damage"],
    "English": [
        {
            "condition": [{}, {}],
            "format": ["#", "#"],
            "index_handlers": [[], []],
            "string": "Adds {0} to {1} Fire Damage",
        },
    ],
}
REAL_ROGUE_MARKERS_TRANSLATION = {
    "ids": ["heist_coins_from_monsters_+%"],
    "English": [
        {
            "condition": [{"min": 1}],
            "format": ["#"],
            "index_handlers": [[]],
            "string": "{0}% increased Rogue's Markers dropped by monsters",
        },
        {
            "condition": [{"max": -1}],
            "format": ["#"],
            "index_handlers": [["negate"]],
            "string": "{0}% reduced Rogue's Markers dropped by monsters",
        },
    ],
}
REAL_SINGLE_FIXED_TEXT_TRANSLATION = {
    "ids": ["+1_max_charged_attack_stages"],
    "English": [
        {
            "condition": [{}],
            "format": ["ignore"],
            "index_handlers": [[]],
            "string": "+1 to maximum Blade Flurry stages",
        },
    ],
}


def _fetch_factory(calls: list):
    def fetch(url: str) -> dict:
        calls.append(url)
        if "item_classes" in url:
            return ITEM_CLASSES
        if "base_items" in url:
            return BASE_ITEMS
        if "stat_translations" in url:
            return STAT_TRANSLATIONS
        if "essences" in url:
            return ESSENCES
        if "fossils" in url:
            return FOSSILS
        if "crafting_bench_options" in url:
            return BENCH_OPTIONS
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
            # All three datasets (mods, base_items, stat_translations)
            # fetched once each, reused across both lookups.
            self.assertEqual(len(calls), 3)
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
            self.assertEqual(len(calls), 3)  # base_items + mods + stat_translations, first fetch
            cl.suggest_crafts(conn, base_name="Leather Belt", fetch_fn=fetch, force_refresh=True)
            self.assertEqual(len(calls), 6)  # all three datasets re-fetched
            conn.close()


class BuildStatTranslationIndexTests(unittest.TestCase):
    def test_indexes_by_exact_id_tuple(self):
        index = cl.build_stat_translation_index([REAL_FIRE_DAMAGE_TRANSLATION, REAL_ROGUE_MARKERS_TRANSLATION])
        self.assertIn(("local_minimum_added_fire_damage", "local_maximum_added_fire_damage"), index)
        self.assertIn(("heist_coins_from_monsters_+%",), index)

    def test_first_entry_wins_on_duplicate_id_tuple(self):
        other = {"ids": ["+1_max_charged_attack_stages"], "English": [{"condition": [{}], "format": ["ignore"], "index_handlers": [[]], "string": "SHOULD NOT WIN"}]}
        index = cl.build_stat_translation_index([REAL_SINGLE_FIXED_TEXT_TRANSLATION, other])
        self.assertEqual(index[("+1_max_charged_attack_stages",)]["English"][0]["string"], "+1 to maximum Blade Flurry stages")


class TranslateStatGroupTests(unittest.TestCase):
    """Uses real RePoE stat_translations.min.json entries (fetched live
    while building this feature -- see the fixtures above), not invented
    ones, since getting this format wrong is exactly the risk this
    feature's conservative fallback-to-None design exists to avoid."""

    def setUp(self):
        self.index = cl.build_stat_translation_index([
            REAL_FIRE_DAMAGE_TRANSLATION, REAL_ROGUE_MARKERS_TRANSLATION, REAL_SINGLE_FIXED_TEXT_TRANSLATION,
        ])

    def test_two_id_damage_range_combines_into_one_line(self):
        text = cl.translate_stat_group(
            self.index,
            ("local_minimum_added_fire_damage", "local_maximum_added_fire_damage"),
            [(1, 10), (20, 50)],
        )
        self.assertEqual(text, "Adds 1-10 to 20-50 Fire Damage")

    def test_exact_roll_shows_single_number_not_a_range(self):
        text = cl.translate_stat_group(
            self.index,
            ("local_minimum_added_fire_damage", "local_maximum_added_fire_damage"),
            [(5, 5), (5, 5)],
        )
        self.assertEqual(text, "Adds 5 to 5 Fire Damage")

    def test_positive_condition_picks_increased_wording(self):
        text = cl.translate_stat_group(self.index, ("heist_coins_from_monsters_+%",), [(10, 20)])
        self.assertEqual(text, "10-20% increased Rogue's Markers dropped by monsters")

    def test_negative_condition_picks_reduced_wording_and_negates_value(self):
        text = cl.translate_stat_group(self.index, ("heist_coins_from_monsters_+%",), [(-20, -10)])
        # raw values are negative (matches the "max": -1 condition); the
        # "negate" handler flips them positive for display, and sorts
        # correctly afterwards (negating swaps which bound is larger).
        self.assertEqual(text, "10-20% reduced Rogue's Markers dropped by monsters")

    def test_ignore_format_value_is_not_substituted(self):
        text = cl.translate_stat_group(self.index, ("+1_max_charged_attack_stages",), [(1, 1)])
        self.assertEqual(text, "+1 to maximum Blade Flurry stages")

    def test_unknown_id_tuple_returns_none(self):
        text = cl.translate_stat_group(self.index, ("totally_made_up_stat",), [(1, 2)])
        self.assertIsNone(text)

    def test_unsupported_index_handler_returns_none_not_a_guess(self):
        entry = {
            "ids": ["some_stat"],
            "English": [{"condition": [{}], "format": ["#"], "index_handlers": [["some_future_handler"]], "string": "{0}"}],
        }
        index = cl.build_stat_translation_index([entry])
        text = cl.translate_stat_group(index, ("some_stat",), [(1, 2)])
        self.assertIsNone(text)


class TranslateModStatsTests(unittest.TestCase):
    def setUp(self):
        self.index = cl.build_stat_translation_index([
            REAL_FIRE_DAMAGE_TRANSLATION, REAL_ROGUE_MARKERS_TRANSLATION,
        ])

    def test_consecutive_stats_grouped_into_one_translated_line(self):
        stats = [
            {"stat_id": "local_minimum_added_fire_damage", "min": 1, "max": 10},
            {"stat_id": "local_maximum_added_fire_damage", "min": 20, "max": 50},
        ]
        lines = cl.translate_mod_stats(self.index, stats)
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0]["text"], "Adds 1-10 to 20-50 Fire Damage")
        self.assertEqual(lines[0]["stat_ids"], ["local_minimum_added_fire_damage", "local_maximum_added_fire_damage"])

    def test_untranslatable_stat_falls_back_to_none_per_line(self):
        stats = [{"stat_id": "totally_unknown_stat", "min": 1, "max": 2}]
        lines = cl.translate_mod_stats(self.index, stats)
        self.assertEqual(lines, [{"stat_ids": ["totally_unknown_stat"], "text": None}])

    def test_mixed_translatable_and_untranslatable_stats(self):
        stats = [
            {"stat_id": "heist_coins_from_monsters_+%", "min": 10, "max": 20},
            {"stat_id": "totally_unknown_stat", "min": 1, "max": 2},
        ]
        lines = cl.translate_mod_stats(self.index, stats)
        self.assertEqual(len(lines), 2)
        self.assertEqual(lines[0]["text"], "10-20% increased Rogue's Markers dropped by monsters")
        self.assertIsNone(lines[1]["text"])

    def test_empty_stats_returns_empty_lines(self):
        self.assertEqual(cl.translate_mod_stats(self.index, []), [])


class SuggestCraftsTranslationIntegrationTests(unittest.TestCase):
    def test_mods_get_translated_lines_field(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = cl.suggest_crafts(conn, base_name="Leather Belt", fetch_fn=_fetch_factory([]))
            self.assertEqual(result["status"], "ok")
            for mod in result["prefixes"] + result["suffixes"]:
                self.assertIn("translated_lines", mod)
                # STAT_TRANSLATIONS fixture is empty -- every line falls
                # back to "no translation", never a guess.
                self.assertTrue(all(line["text"] is None for line in mod["translated_lines"]))
            conn.close()


class SuggestEssenceOptionsTests(unittest.TestCase):
    def test_no_base_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = cl.suggest_essence_options(conn, base_name=None)
            self.assertEqual(result["status"], "sem_base")
            conn.close()

    def test_base_not_found(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = cl.suggest_essence_options(
                conn, base_name="Not A Real Base", fetch_fn=_fetch_factory([]),
            )
            self.assertEqual(result["status"], "base_nao_encontrada")
            conn.close()

    def test_guaranteed_mod_for_this_base(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = cl.suggest_essence_options(conn, base_name="Leather Belt", fetch_fn=_fetch_factory([]))
            self.assertEqual(result["status"], "ok")
            names = {o["essence_name"] for o in result["options"]}
            self.assertIn("Muttering Essence of Anger", names)
            matching = next(o for o in result["options"] if o["essence_name"] == "Muttering Essence of Anger")
            self.assertEqual(matching["forced_mod"]["mod_id"], "BeltFlaskLifeRecoveryRate1")
            self.assertEqual(matching["tier"], 2)
            conn.close()

    def test_corruption_only_essence_is_flagged_not_excluded(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = cl.suggest_essence_options(conn, base_name="Leather Belt", fetch_fn=_fetch_factory([]))
            matching = next(o for o in result["options"] if o["essence_name"] == "Essence of Hysteria")
            self.assertTrue(matching["is_corruption_only"])
            self.assertEqual(matching["forced_mod"]["mod_id"], "IncreasedLife1")
            conn.close()

    def test_essence_with_no_mods_for_this_item_class_is_excluded(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = cl.suggest_essence_options(conn, base_name="Leather Belt", fetch_fn=_fetch_factory([]))
            names = {o["essence_name"] for o in result["options"]}
            self.assertNotIn("Essence of Some Other Slot", names)
            conn.close()

    def test_remnant_of_corruption_never_appears(self):
        # The one real essences.min.json entry with an empty "mods" dict.
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = cl.suggest_essence_options(conn, base_name="Leather Belt", fetch_fn=_fetch_factory([]))
            names = {o["essence_name"] for o in result["options"]}
            self.assertNotIn("Remnant of Corruption", names)
            conn.close()

    def test_item_level_restriction_reported_but_not_filtered(self):
        # See module docstring: min-vs-max semantics couldn't be
        # confirmed, so this is never used to exclude an option.
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = cl.suggest_essence_options(conn, base_name="Leather Belt", fetch_fn=_fetch_factory([]))
            matching = next(o for o in result["options"] if o["essence_name"] == "Muttering Essence of Anger")
            self.assertEqual(matching["item_level_restriction"], 45)
            conn.close()


class SuggestBenchCraftsTests(unittest.TestCase):
    def test_no_base_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = cl.suggest_bench_crafts(conn, base_name=None)
            self.assertEqual(result["status"], "sem_base")
            conn.close()

    def test_base_not_found(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = cl.suggest_bench_crafts(
                conn, base_name="Not A Real Base", fetch_fn=_fetch_factory([]),
            )
            self.assertEqual(result["status"], "base_nao_encontrada")
            conn.close()

    def test_matching_item_class_options_included_with_resolved_cost(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = cl.suggest_bench_crafts(conn, base_name="Leather Belt", fetch_fn=_fetch_factory([]))
            self.assertEqual(result["status"], "ok")
            mod_ids = {o["mod"]["mod_id"] for o in result["options"]}
            self.assertEqual(mod_ids, {"IncreasedLife1", "BeltFlaskLifeRecoveryRate1"})
            life_option = next(o for o in result["options"] if o["mod"]["mod_id"] == "IncreasedLife1")
            self.assertEqual(life_option["cost"], [{"name": "Orb of Alteration", "amount": 1}])
            conn.close()

    def test_wrong_item_class_excluded(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = cl.suggest_bench_crafts(conn, base_name="Leather Belt", fetch_fn=_fetch_factory([]))
            # The Two-Hand-Sword-only IncreasedLife1 bench option must not
            # be double counted/confused with the Belt/Amulet one sharing
            # the same mod_id.
            life_options = [o for o in result["options"] if o["mod"]["mod_id"] == "IncreasedLife1"]
            self.assertEqual(len(life_options), 1)
            self.assertEqual(life_options[0]["bench_tier"], 1)
            conn.close()

    def test_unresolvable_mod_id_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = cl.suggest_bench_crafts(conn, base_name="Leather Belt", fetch_fn=_fetch_factory([]))
            mod_ids = {o["mod"]["mod_id"] for o in result["options"]}
            self.assertNotIn("UnknownModIdNotInMods", mod_ids)
            conn.close()

    def test_non_mod_bench_actions_never_appear(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = cl.suggest_bench_crafts(conn, base_name="Leather Belt", fetch_fn=_fetch_factory([]))
            # Every option must carry a resolved "mod" -- the
            # change_socket_count-only entry must never surface here.
            self.assertTrue(all(o.get("mod") for o in result["options"]))
            conn.close()


class SuggestFossilEffectsTests(unittest.TestCase):
    def test_no_base_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = cl.suggest_fossil_effects(conn, base_name=None, fossil_name="Hollow Fossil")
            self.assertEqual(result["status"], "sem_base")
            conn.close()

    def test_no_fossil_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = cl.suggest_fossil_effects(conn, base_name="Leather Belt", fossil_name=None)
            self.assertEqual(result["status"], "sem_fossil")
            conn.close()

    def test_base_not_found(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = cl.suggest_fossil_effects(
                conn, base_name="Not A Real Base", fossil_name="Hollow Fossil", fetch_fn=_fetch_factory([]),
            )
            self.assertEqual(result["status"], "base_nao_encontrada")
            conn.close()

    def test_fossil_not_found(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = cl.suggest_fossil_effects(
                conn, base_name="Leather Belt", fossil_name="Not A Real Fossil", fetch_fn=_fetch_factory([]),
            )
            self.assertEqual(result["status"], "fossil_nao_encontrado")
            conn.close()

    def test_allowed_tags_restriction_marks_base_unusable(self):
        # Hollow Fossil's allowed_tags (weapon/helmet/boots/gloves/
        # body_armour) don't intersect a belt's tags at all.
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = cl.suggest_fossil_effects(
                conn, base_name="Leather Belt", fossil_name="Hollow Fossil", fetch_fn=_fetch_factory([]),
            )
            self.assertEqual(result["status"], "ok")
            self.assertFalse(result["usable_on_this_base"])
            conn.close()

    def test_forced_mods_resolved_with_full_details(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = cl.suggest_fossil_effects(
                conn, base_name="Leather Belt", fossil_name="Hollow Fossil", fetch_fn=_fetch_factory([]),
            )
            self.assertEqual(len(result["forced_mods"]), 1)
            self.assertEqual(result["forced_mods"][0]["mod_id"], "IncreasedLife1")
            conn.close()

    def test_fossil_with_no_allowed_tags_restriction_is_usable(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = cl.suggest_fossil_effects(
                conn, base_name="Leather Belt", fossil_name="Dense Fossil", fetch_fn=_fetch_factory([]),
            )
            self.assertEqual(result["status"], "ok")
            self.assertTrue(result["usable_on_this_base"])
            conn.close()

    def test_mods_tagged_boosted_suppressed_or_unaffected(self):
        # Dense Fossil boosts "resource" (IncreasedLife1's implicit_tags
        # include it) and suppresses "flask" (BeltFlaskLifeRecoveryRate1).
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = cl.suggest_fossil_effects(
                conn, base_name="Leather Belt", fossil_name="Dense Fossil", fetch_fn=_fetch_factory([]),
            )
            by_id = {m["mod_id"]: m for m in result["prefixes"] + result["suffixes"]}
            self.assertEqual(by_id["IncreasedLife1"]["fossil_effect"], "boosted")
            self.assertEqual(by_id["BeltFlaskLifeRecoveryRate1"]["fossil_effect"], "suppressed")
            conn.close()

    def test_boosted_and_suppressed_tags_reported_raw(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = cl.suggest_fossil_effects(
                conn, base_name="Leather Belt", fossil_name="Dense Fossil", fetch_fn=_fetch_factory([]),
            )
            self.assertEqual(result["boosted_tags"], ["resource"])
            self.assertEqual(result["suppressed_tags"], ["flask"])
            conn.close()

    def test_unresolvable_forced_mod_skipped_not_invented(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = cl.suggest_fossil_effects(
                conn, base_name="Leather Belt", fossil_name="Fossil With Unknown Forced Mod",
                fetch_fn=_fetch_factory([]),
            )
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["forced_mods"], [])
            conn.close()

    def test_item_level_filter_still_applies_to_the_underlying_pool(self):
        # Same hard gate as suggest_crafts: an item_level of 7 excludes
        # IncreasedLife1 (required_level 10) from prefixes/suffixes.
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = cl.suggest_fossil_effects(
                conn, base_name="Leather Belt", fossil_name="Dense Fossil", item_level=7,
                fetch_fn=_fetch_factory([]),
            )
            ids = {m["mod_id"] for m in result["prefixes"] + result["suffixes"]}
            self.assertNotIn("IncreasedLife1", ids)
            self.assertIn("BeltFlaskLifeRecoveryRate1", ids)
            conn.close()


if __name__ == "__main__":
    unittest.main()
