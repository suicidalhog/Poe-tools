import tempfile
import unittest
from pathlib import Path

from core import connect_database, ingest_api_item
import vendor_recipes as vr


def _rare(conn, item_class, ilvl, *, corrupted=None, digest=None):
    """Insert a minimal Rare record with the given item_class/item_level."""
    text = f"Item Class: {item_class}\nRarity: Rare\nTest Name\nTest Base\n--------\nItem Level: {ilvl}"
    digest = digest or f"{item_class}-{ilvl}-{id(text)}"
    return ingest_api_item(
        conn, item_text=text, record_path=f"ggg-api://Standard/test/{digest}",
        digest=digest, corrupted=corrupted,
    )


_NO_SEPARATE_BASE_LINE = {"normal", "magic", "gem", "currency", "divination card", "quest item"}


def _quality_item(conn, item_class, *, quality=None, rarity="Rare", base_name="Test Base", corrupted=None, digest=None):
    """Insert a minimal record with the given item_class/rarity/quality/base_name.

    Matches the exact clipboard layout ``parse_item_text`` expects for
    each rarity (see its docstring): Rare/Unique get a separate title
    + base line, Normal's single line *is* the base name, and Magic
    (also single-line) can never carry an exact base name through --
    this falls back to ``item_class`` regardless of what's passed, the
    same pre-existing limitation real Magic clipboard text has.
    """
    lines = [f"Item Class: {item_class}", f"Rarity: {rarity}"]
    if rarity.lower() in _NO_SEPARATE_BASE_LINE:
        lines.append(base_name)
    else:
        lines += ["Test Name", base_name]
    if quality is not None:
        sign = "+" if quality >= 0 else ""
        lines += ["--------", f"Quality: {sign}{quality}%"]
    text = "\n".join(lines)
    digest = digest or f"{item_class}-{rarity}-{quality}-{base_name}-{id(text)}"
    return ingest_api_item(
        conn, item_text=text, record_path=f"ggg-api://Standard/test/{digest}",
        digest=digest, corrupted=corrupted,
    )


class ClassifySlotTests(unittest.TestCase):
    def test_simple_slots(self):
        self.assertEqual(vr._classify_slot("Helmets"), "helmet")
        self.assertEqual(vr._classify_slot("Body Armours"), "body_armour")
        self.assertEqual(vr._classify_slot("Rings"), "ring")

    def test_weapon_and_shield_slots(self):
        self.assertEqual(vr._classify_slot("Bows"), "two_hand_weapon")
        self.assertEqual(vr._classify_slot("Wands"), "one_hand_weapon")
        self.assertEqual(vr._classify_slot("Shields"), "shield")

    def test_quiver_is_not_a_recipe_slot(self):
        """Quivers are explicitly excluded from the full-set recipe requirement."""
        self.assertIsNone(vr._classify_slot("Quivers"))

    def test_unknown_or_none_class_is_none(self):
        self.assertIsNone(vr._classify_slot("Jewels"))
        self.assertIsNone(vr._classify_slot(None))


class EstimateWeaponSetsTests(unittest.TestCase):
    def test_two_hand_weapons_count_directly(self):
        self.assertEqual(vr._estimate_weapon_sets(one_hand=0, two_hand=3, shield=0), 3)

    def test_one_hand_plus_shield_pairs(self):
        self.assertEqual(vr._estimate_weapon_sets(one_hand=2, two_hand=0, shield=2), 2)

    def test_dual_wielded_one_handers(self):
        self.assertEqual(vr._estimate_weapon_sets(one_hand=4, two_hand=0, shield=0), 2)

    def test_shields_preferred_before_dual_wield(self):
        # 3 one-handers, 1 shield: 1 pairs with the shield, 2 remain -> 1 dual-wield pair = 2 total
        self.assertEqual(vr._estimate_weapon_sets(one_hand=3, two_hand=0, shield=1), 2)

    def test_mixed_sources_combine(self):
        self.assertEqual(vr._estimate_weapon_sets(one_hand=2, two_hand=1, shield=1), 2)

    def test_all_zero(self):
        self.assertEqual(vr._estimate_weapon_sets(one_hand=0, two_hand=0, shield=0), 0)


class FindFullRareSetProgressTests(unittest.TestCase):
    def test_complete_set_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            _rare(conn, "Helmets", 65, digest="a1")
            _rare(conn, "Body Armours", 65, digest="a2")
            _rare(conn, "Gloves", 65, digest="a3")
            _rare(conn, "Boots", 65, digest="a4")
            _rare(conn, "Belts", 65, digest="a5")
            _rare(conn, "Amulets", 65, digest="a6")
            _rare(conn, "Rings", 65, digest="a7")
            _rare(conn, "Rings", 65, digest="a8")
            _rare(conn, "Bows", 65, digest="a9")
            result = vr.find_full_rare_set_progress(conn, ilvl_min=60, ilvl_max=74)
            self.assertEqual(result["complete_sets_assemblable"], 1)
            conn.close()

    def test_missing_one_slot_blocks_the_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            _rare(conn, "Helmets", 65, digest="b1")
            _rare(conn, "Body Armours", 65, digest="b2")
            # no gloves at all
            result = vr.find_full_rare_set_progress(conn, ilvl_min=60, ilvl_max=74)
            self.assertEqual(result["complete_sets_assemblable"], 0)
            self.assertIn("gloves", result["bottleneck_slots"])
            conn.close()

    def test_out_of_range_item_level_is_excluded(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            _rare(conn, "Helmets", 80, digest="c1")  # regal range, not chaos range
            result = vr.find_full_rare_set_progress(conn, ilvl_min=60, ilvl_max=74)
            self.assertEqual(result["raw_counts"]["helmet"], 0)
            conn.close()

    def test_corrupted_items_are_excluded(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            _rare(conn, "Helmets", 65, corrupted=True, digest="d1")
            result = vr.find_full_rare_set_progress(conn, ilvl_min=60, ilvl_max=74)
            self.assertEqual(result["raw_counts"]["helmet"], 0)
            conn.close()

    def test_non_rare_items_are_excluded(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            text = "Item Class: Helmets\nRarity: Magic\nIron Hat\n--------\nItem Level: 65"
            ingest_api_item(conn, item_text=text, record_path="ggg-api://x/1", digest="e1")
            result = vr.find_full_rare_set_progress(conn, ilvl_min=60, ilvl_max=74)
            self.assertEqual(result["raw_counts"]["helmet"], 0)
            conn.close()

    def test_two_complete_sets_when_doubled(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            for i in range(2):
                _rare(conn, "Helmets", 65, digest=f"h{i}")
                _rare(conn, "Body Armours", 65, digest=f"b{i}")
                _rare(conn, "Gloves", 65, digest=f"g{i}")
                _rare(conn, "Boots", 65, digest=f"boot{i}")
                _rare(conn, "Belts", 65, digest=f"belt{i}")
                _rare(conn, "Amulets", 65, digest=f"amu{i}")
                _rare(conn, "Bows", 65, digest=f"bow{i}")
            for i in range(4):
                _rare(conn, "Rings", 65, digest=f"ring{i}")
            result = vr.find_full_rare_set_progress(conn, ilvl_min=60, ilvl_max=74)
            self.assertEqual(result["complete_sets_assemblable"], 2)
            conn.close()


class FlagLowValueItemsTests(unittest.TestCase):
    def _insert_priced(self, conn, *, rarity, price_status, price_chaos, league=None, digest="x"):
        text = f"Rarity: {rarity}\nTest Currency"
        result = ingest_api_item(
            conn, item_text=text, record_path=f"ggg-api://x/{digest}", digest=digest, league=league,
        )
        conn.execute(
            "UPDATE records SET price_status=?, price_chaos=? WHERE id=?",
            (price_status, price_chaos, result["id"]),
        )
        conn.commit()
        return result["id"]

    def test_below_threshold_is_flagged(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            self._insert_priced(conn, rarity="Currency", price_status="ok", price_chaos=0.2, digest="p1")
            flagged = vr.flag_low_value_items(conn, threshold_chaos=1.0)
            self.assertEqual(len(flagged), 1)
            conn.close()

    def test_above_threshold_is_not_flagged(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            self._insert_priced(conn, rarity="Currency", price_status="ok", price_chaos=50.0, digest="p2")
            flagged = vr.flag_low_value_items(conn, threshold_chaos=1.0)
            self.assertEqual(flagged, [])
            conn.close()

    def test_unpriced_records_are_never_flagged(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            ingest_api_item(conn, item_text="Rarity: Currency\nChaos Orb", record_path="ggg-api://x/p3", digest="p3")
            flagged = vr.flag_low_value_items(conn, threshold_chaos=1.0)
            self.assertEqual(flagged, [])
            conn.close()

    def test_rares_are_never_flagged_even_if_somehow_priced(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            self._insert_priced(conn, rarity="Rare", price_status="ok", price_chaos=0.1, digest="p4")
            flagged = vr.flag_low_value_items(conn, threshold_chaos=1.0)
            self.assertEqual(flagged, [])
            conn.close()

    def test_league_filter_still_includes_records_with_no_league(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            self._insert_priced(conn, rarity="Currency", price_status="ok", price_chaos=0.1, league=None, digest="p5")
            self._insert_priced(conn, rarity="Currency", price_status="ok", price_chaos=0.1, league="Hardcore", digest="p6")
            flagged = vr.flag_low_value_items(conn, threshold_chaos=1.0, league="Standard")
            self.assertEqual(len(flagged), 1)  # only the no-league one, Hardcore excluded
            conn.close()


class FindQualityCurrencyCandidatesTests(unittest.TestCase):
    def test_single_item_at_threshold_is_individually_eligible(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            _quality_item(conn, "Gloves", quality=20, digest="q1")
            result = vr.find_quality_currency_candidates(conn)
            self.assertEqual(len(result["armour"]["individually_eligible"]), 1)
            self.assertEqual(result["armour"]["currency"], "Armourer's Scrap")
            conn.close()

    def test_item_below_threshold_goes_to_the_combinable_pool(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            _quality_item(conn, "One Hand Swords", quality=15, digest="q2")
            result = vr.find_quality_currency_candidates(conn)
            self.assertEqual(result["weapon"]["individually_eligible"], [])
            self.assertEqual(result["weapon"]["combinable_pool_size"], 1)
            self.assertEqual(result["weapon"]["combinable_batches"], [])  # 15% alone never reaches 40%
            conn.close()

    def test_combined_quality_crossing_forty_forms_a_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            _quality_item(conn, "Life Flasks", quality=15, digest="q3")
            _quality_item(conn, "Life Flasks", quality=15, digest="q4")
            _quality_item(conn, "Life Flasks", quality=12, digest="q5")
            result = vr.find_quality_currency_candidates(conn)
            self.assertEqual(result["flask"]["currency"], "Glassblower's Bauble")
            self.assertEqual(len(result["flask"]["combinable_batches"]), 1)
            self.assertEqual(len(result["flask"]["combinable_batches"][0]), 3)
            conn.close()

    def test_tinctures_share_the_flask_bucket(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            _quality_item(conn, "Tinctures", quality=20, digest="q6")
            result = vr.find_quality_currency_candidates(conn)
            self.assertEqual(len(result["flask"]["individually_eligible"]), 1)
            conn.close()

    def test_gems_map_to_gemcutters_prism(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            _quality_item(conn, "Active Skill Gems", quality=23, digest="q7")
            result = vr.find_quality_currency_candidates(conn)
            self.assertEqual(result["gem"]["currency"], "Gemcutter's Prism")
            self.assertEqual(len(result["gem"]["individually_eligible"]), 1)
            conn.close()

    def test_corrupted_items_are_excluded(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            _quality_item(conn, "Gloves", quality=20, corrupted=True, digest="q8")
            result = vr.find_quality_currency_candidates(conn)
            self.assertEqual(result["armour"]["individually_eligible"], [])
            self.assertEqual(result["armour"]["combinable_pool_size"], 0)
            conn.close()

    def test_items_without_quality_are_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            _quality_item(conn, "Gloves", quality=None, digest="q9")
            result = vr.find_quality_currency_candidates(conn)
            self.assertEqual(result["armour"]["individually_eligible"], [])
            self.assertEqual(result["armour"]["combinable_pool_size"], 0)
            conn.close()

    def test_unrelated_item_classes_are_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            _quality_item(conn, "Amulets", quality=20, digest="q10")
            result = vr.find_quality_currency_candidates(conn)
            for category_result in result.values():
                self.assertEqual(category_result["individually_eligible"], [])
            conn.close()


class GreedyQualityBatchesTests(unittest.TestCase):
    def test_empty_pool_makes_no_batches(self):
        self.assertEqual(vr._greedy_quality_batches([], threshold=40), [])

    def test_largest_first_minimizes_leftovers(self):
        items = [{"quality": q} for q in (30, 25, 20, 15, 10)]
        batches = vr._greedy_quality_batches(items, threshold=40)
        # 30+25=55 (batch 1), 20+15=35 (not enough alone)+10=45 (batch 2)
        self.assertEqual(len(batches), 2)
        self.assertEqual(sum(item["quality"] for item in batches[0]), 55)
        self.assertEqual(sum(item["quality"] for item in batches[1]), 45)


class FindFlaskTierUpgradesTests(unittest.TestCase):
    def test_three_of_the_same_base_gives_one_upgrade(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            for i in range(3):
                _quality_item(conn, "Life Flasks", base_name="Small Life Flask", digest=f"f{i}")
            results = vr.find_flask_tier_upgrades(conn)
            entry = next(r for r in results if r["base_name"] == "Small Life Flask")
            self.assertEqual(entry["count"], 3)
            self.assertEqual(entry["upgrades_possible"], 1)
            self.assertEqual(entry["next_tier"], "Medium Life Flask")
            conn.close()

    def test_mixed_rarity_still_counts_towards_the_same_upgrade(self):
        # A guide specifically flags this as commonly misunderstood: the
        # recipe doesn't require matching rarity across the 3 inputs.
        # (Magic isn't exercised here: an affixed Magic flask's exact tier
        # name is lost to the item_class fallback in parse_item_text,
        # same pre-existing limitation as any other Magic item -- this
        # project can't recover it from clipboard text alone in that
        # case, so it's a known gap, not something to paper over with a
        # test that doesn't reflect it.)
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            _quality_item(conn, "Life Flasks", base_name="Small Life Flask", rarity="Normal", digest="m1")
            _quality_item(conn, "Life Flasks", base_name="Small Life Flask", rarity="Rare", digest="m2")
            _quality_item(conn, "Life Flasks", base_name="Small Life Flask", rarity="Unique", digest="m3")
            results = vr.find_flask_tier_upgrades(conn)
            entry = next(r for r in results if r["base_name"] == "Small Life Flask")
            self.assertEqual(entry["count"], 3)
            conn.close()

    def test_fewer_than_three_shows_partial_progress(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            _quality_item(conn, "Mana Flasks", base_name="Small Mana Flask", digest="p1")
            _quality_item(conn, "Mana Flasks", base_name="Small Mana Flask", digest="p2")
            results = vr.find_flask_tier_upgrades(conn)
            entry = next(r for r in results if r["base_name"] == "Small Mana Flask")
            self.assertEqual(entry["count"], 2)
            self.assertEqual(entry["upgrades_possible"], 0)
            conn.close()

    def test_corrupted_flasks_are_excluded(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            for i in range(3):
                _quality_item(
                    conn, "Life Flasks", base_name="Small Life Flask", corrupted=True, digest=f"c{i}",
                )
            results = vr.find_flask_tier_upgrades(conn)
            self.assertFalse(any(r["base_name"] == "Small Life Flask" for r in results))
            conn.close()

    def test_the_top_tier_has_no_next_tier_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            for i in range(3):
                _quality_item(
                    conn, "Hybrid Flasks", base_name="Hallowed Hybrid Flask", digest=f"top{i}",
                )
            results = vr.find_flask_tier_upgrades(conn)
            # The top of the Hybrid chain has no "next tier" -- never reported.
            self.assertFalse(any(r["base_name"] == "Hallowed Hybrid Flask" for r in results))
            conn.close()

    def test_sanctified_life_flask_is_the_last_reachable_life_tier(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            for i in range(3):
                _quality_item(
                    conn, "Life Flasks", base_name="Hallowed Life Flask", digest=f"hal{i}",
                )
                _quality_item(
                    conn, "Life Flasks", base_name="Sanctified Life Flask", digest=f"san{i}",
                )
            results = vr.find_flask_tier_upgrades(conn)
            hallowed = next(r for r in results if r["base_name"] == "Hallowed Life Flask")
            self.assertEqual(hallowed["next_tier"], "Sanctified Life Flask")
            # Sanctified itself never has a next tier: Divine/Eternal are
            # documented as unreachable via this recipe.
            self.assertFalse(any(r["base_name"] == "Sanctified Life Flask" for r in results))
            conn.close()

    def test_non_flask_base_names_are_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            for i in range(3):
                _quality_item(conn, "Belts", base_name="Leather Belt", digest=f"belt{i}")
            results = vr.find_flask_tier_upgrades(conn)
            self.assertEqual(results, [])
            conn.close()


if __name__ == "__main__":
    unittest.main()
