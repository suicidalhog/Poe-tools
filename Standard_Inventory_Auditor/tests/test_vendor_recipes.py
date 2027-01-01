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


if __name__ == "__main__":
    unittest.main()
